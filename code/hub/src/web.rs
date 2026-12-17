//! Local dashboard and API with the same routes, access rules and `/state`
//! shape as the former Flask hub, plus the signed pit-node endpoint.

use std::collections::HashMap;
use std::net::{IpAddr, Ipv4Addr, SocketAddr};
use std::sync::{Arc, LazyLock, Mutex};

use axum::Extension;
use axum::body::{Body, to_bytes};
use axum::extract::{ConnectInfo, Request, State};
use axum::http::{HeaderMap, HeaderValue, Method, StatusCode, header};
use axum::response::{IntoResponse, Response};
use hmac::{Hmac, Mac};
use regex::bytes::Regex;
use serde_json::{Map, Value, json};
use sha2::Sha256;
use subtle::ConstantTimeEq;

use crate::center::{CmdError, mono};
use crate::firmware::{Builds, TARGETS, target};
use crate::health::inspect;
use crate::history::csv_line;
use crate::{Hub, Lan};

pub const PAGES: [(&str, &str); 8] = [
    ("", "Overview"),
    ("mega", "Station 1"),
    ("uno", "Station 2"),
    ("pit", "Station 3"),
    ("signals", "Signals"),
    ("firmware", "Firmware"),
    ("health", "Health"),
    ("activity", "Activity"),
];
const COMMANDS: [&str; 10] = [
    "grade", "simulate", "safe", "pit/run", "pit/stop", "stop", "reset", "ack", "diagnose", "clear",
];
const SESSION_SECONDS: f64 = 1800.0;
const CSP: &str = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; frame-ancestors 'none'";

/// Whether a listener serves TLS.
#[derive(Clone, Copy)]
pub struct Secure(pub bool);

pub struct App {
    pub manual: Option<Mutex<crate::manual::ManualLog>>,
    pub hub: Mutex<Hub>,
    pub builds: Builds,
    pub password: Vec<u8>,
    pub key: Vec<u8>,
    pub lan: Option<Lan>,
    pub templates: minijinja::Environment<'static>,
    pub sessions: Mutex<HashMap<String, f64>>,
    pub failures: Mutex<HashMap<IpAddr, Vec<f64>>>,
}

macro_rules! embed {
    ($($name:literal),*) => { [$(($name, include_str!(concat!("../web/", $name)))),*] };
}

static PAGE_FILES: [(&str, &str); 11] = embed!(
    "pages/shell.html",
    "pages/overview.html",
    "pages/ports.html",
    "pages/station.html",
    "pages/pit.html",
    "pages/mega.html",
    "pages/uno.html",
    "pages/signals.html",
    "pages/firmware.html",
    "pages/health.html",
    "pages/activity.html"
);
#[path = "assistant.rs"]
mod assistant;

static UI_FILES: [(&str, &str); 5] = embed!(
    "ui/app.js",
    "ui/stations.js",
    "ui/tools.js",
    "ui/demo_panel.js",
    "ui/style.css"
);

pub fn templates() -> minijinja::Environment<'static> {
    let mut env = minijinja::Environment::new();
    for (path, source) in PAGE_FILES {
        let name = path.trim_start_matches("pages/");
        env.add_template(name, source).expect("valid page template");
    }
    env
}

fn status(code: StatusCode) -> Response {
    let reason = code.canonical_reason().unwrap_or("Error");
    (code, axum::Json(json!({"msg": reason}))).into_response()
}

fn json_ok(value: Value) -> Response {
    axum::Json(value).into_response()
}

fn with_headers(mut r: Response) -> Response {
    let h = r.headers_mut();
    h.insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    h.insert("X-Frame-Options", HeaderValue::from_static("DENY"));
    h.insert(
        header::CONTENT_SECURITY_POLICY,
        HeaderValue::from_static(CSP),
    );
    r
}

fn attachment(name: &str, content_type: &'static str, body: Vec<u8>) -> Response {
    let mut r = Response::new(Body::from(body));
    r.headers_mut()
        .insert(header::CONTENT_TYPE, HeaderValue::from_static(content_type));
    if let Ok(v) = HeaderValue::from_str(&format!("attachment; filename={name}")) {
        r.headers_mut().insert(header::CONTENT_DISPOSITION, v);
    }
    r
}

fn is_loopback(ip: IpAddr) -> bool {
    match ip {
        IpAddr::V4(v4) => v4.is_loopback(),
        IpAddr::V6(v6) => v6.is_loopback() || v6.to_ipv4_mapped().is_some_and(|v| v.is_loopback()),
    }
}

/// `Some(true)` for loopback, `Some(false)` for the configured LAN, else refuse.
fn local(app: &App, ip: IpAddr) -> Option<bool> {
    if is_loopback(ip) {
        return Some(true);
    }
    let v4 = match ip {
        IpAddr::V4(v) => v,
        IpAddr::V6(v) => v.to_ipv4_mapped()?,
    };
    app.lan
        .as_ref()
        .filter(|lan| lan.contains(v4))
        .map(|_| false)
}

fn host_name(headers: &HeaderMap) -> String {
    let host = headers
        .get(header::HOST)
        .and_then(|h| h.to_str().ok())
        .unwrap_or("");
    if let Some(rest) = host.strip_prefix('[') {
        return rest.split(']').next().unwrap_or("").to_string();
    }
    host.split(':').next().unwrap_or("").to_string()
}

fn session_token(headers: &HeaderMap) -> Option<String> {
    headers
        .get_all(header::COOKIE)
        .iter()
        .filter_map(|v| v.to_str().ok())
        .flat_map(|v| v.split(';'))
        .filter_map(|kv| kv.trim().strip_prefix("session="))
        .map(str::to_string)
        .next()
}

fn signed_in(app: &App, headers: &HeaderMap) -> bool {
    let Some(token) = session_token(headers) else {
        return false;
    };
    let Ok(mut sessions) = app.sessions.lock() else {
        return false;
    };
    let now = mono();
    sessions.retain(|_, exp| *exp > now);
    sessions.contains_key(&token)
}

fn random_hex(bytes: usize) -> String {
    let mut buf = vec![0u8; bytes];
    getrandom::fill(&mut buf).expect("system random source");
    hex::encode(buf)
}

#[derive(PartialEq, Eq, Clone, Copy, Debug)]
enum Endpoint {
    Page,
    Static,
    Login,
    Logout,
    State,
    Signals,
    Firmware,
    Sketch,
    Package,
    ManualNtu,
    AssignUsb,
    Demo,
    Command,
    Grades,
    Export,
    None,
}

fn route(method: &Method, path: &str) -> Endpoint {
    use Endpoint::*;
    let get = method == Method::GET || method == Method::HEAD;
    let post = method == Method::POST;
    match path {
        "/state" if get => State,
        "/api/signals" if get => Signals,
        "/api/source" | "/api/upload" if post => Sketch,
        "/api/builds" if get || post => Firmware,
        "/login" if post => Login,
        "/logout" if post => Logout,
        "/api/manual-ntu" if post => ManualNtu,
        "/api/usb" if post => AssignUsb,
        "/api/demo" if get || post => Demo,
        "/log.csv" if get => Grades,
        "/history.csv" if get => Export,
        p if get && p.starts_with("/ui/") => Static,
        p if get && p.starts_with("/api/package/") && p.matches('/').count() == 3 => Package,
        p if get && p.matches('/').count() == 1 => Page,
        p if post && p.len() > 1 => Command,
        _ => None,
    }
}

/// Every dashboard request goes through here.
pub async fn handle(
    State(app): State<Arc<App>>,
    ConnectInfo(remote): ConnectInfo<SocketAddr>,
    Extension(Secure(secure)): Extension<Secure>,
    req: Request,
) -> Response {
    with_headers(dispatch(&app, remote.ip(), secure, req).await)
}

async fn dispatch(app: &Arc<App>, ip: IpAddr, secure: bool, req: Request) -> Response {
    let Some(is_local) = local(app, ip) else {
        return status(StatusCode::FORBIDDEN);
    };
    let (parts, body) = req.into_parts();
    let headers = parts.headers;
    let path = parts.uri.path().to_string();
    let method = parts.method;
    let host = host_name(&headers);
    if is_local && host != "localhost" && host != "127.0.0.1" {
        return status(StatusCode::FORBIDDEN);
    }
    if !is_local && (!secure || app.lan.as_ref().map(|l| l.ip.to_string()) != Some(host.clone())) {
        return status(StatusCode::FORBIDDEN);
    }
    let mut payload = Map::new();
    if method == Method::POST {
        let control = headers.get("X-Control").and_then(|v| v.to_str().ok()) == Some("local");
        let raw_host = headers
            .get(header::HOST)
            .and_then(|h| h.to_str().ok())
            .unwrap_or("");
        let own = format!("{}://{raw_host}", if secure { "https" } else { "http" });
        if let Some(origin) = headers.get(header::ORIGIN)
            && origin.to_str().ok() != Some(own.as_str())
        {
            return status(StatusCode::FORBIDDEN);
        }
        if path == "/assistant/stt" {
            let ct_base = headers
                .get(header::CONTENT_TYPE)
                .and_then(|v| v.to_str().ok())
                .and_then(|v| v.split(';').next())
                .map(|v| v.trim().to_ascii_lowercase())
                .unwrap_or_default();
            let audio_type = ct_base.starts_with("audio/") || ct_base == "application/octet-stream";
            if !control || !audio_type || !is_local {
                return status(StatusCode::FORBIDDEN);
            }
            let open_help = app
                .hub
                .lock()
                .map(|h| h.center.disconnected || h.center.practice)
                .unwrap_or(false);
            if !open_help && !signed_in(app, &headers) {
                return status(StatusCode::UNAUTHORIZED);
            }
            let Ok(bytes) = to_bytes(body, 5 * 1024 * 1024).await else {
                return status(StatusCode::PAYLOAD_TOO_LARGE);
            };
            return assistant::stt(bytes.to_vec(), &ct_base).await;
        }
        let json_type = headers
            .get(header::CONTENT_TYPE)
            .and_then(|v| v.to_str().ok())
            .and_then(|v| v.split(';').next())
            .map(|v| {
                let v = v.trim().to_ascii_lowercase();
                v == "application/json" || (v.starts_with("application/") && v.ends_with("+json"))
            })
            .unwrap_or(false);
        if !json_type || !control {
            return status(StatusCode::FORBIDDEN);
        }
        let limit = if path == "/assistant" || path == "/assistant/tts" {
            16384
        } else {
            4096
        };
        let Ok(bytes) = to_bytes(body, limit).await else {
            return status(StatusCode::PAYLOAD_TOO_LARGE);
        };
        match serde_json::from_slice::<Value>(&bytes) {
            Ok(Value::Object(m)) => payload = m,
            _ => return status(StatusCode::BAD_REQUEST),
        }
    }

    if (path == "/assistant" || path == "/assistant/tts") && method == Method::POST {
        if !is_local {
            return status(StatusCode::FORBIDDEN);
        }
        let open_help = app
            .hub
            .lock()
            .map(|h| h.center.disconnected || h.center.practice)
            .unwrap_or(false);
        if !open_help && !signed_in(app, &headers) {
            return status(StatusCode::UNAUTHORIZED);
        }
        if path == "/assistant/tts" {
            return assistant::tts(&payload).await;
        }
        return assistant::ask(&payload).await;
    }
    let endpoint = route(&method, &path);
    let (disconnected, practice) = app
        .hub
        .lock()
        .map(|h| (h.center.disconnected, h.center.practice))
        .unwrap_or((true, false));
    let open = matches!(
        endpoint,
        Endpoint::Page | Endpoint::Static | Endpoint::Login
    ) || (is_local && matches!(endpoint, Endpoint::State | Endpoint::Signals | Endpoint::Demo));
    if !open {
        if disconnected {
            let allowed = is_local
                && matches!(
                    endpoint,
                    Endpoint::Sketch
                        | Endpoint::Firmware
                        | Endpoint::Package
                        | Endpoint::AssignUsb
                        | Endpoint::ManualNtu
                );
            if !allowed {
                return status(StatusCode::FORBIDDEN);
            }
        } else if !(signed_in(app, &headers) || (is_local && practice && path != "/logout")) {
            return status(StatusCode::UNAUTHORIZED);
        }
    }

    match endpoint {
        Endpoint::Page => page(app, practice, &path),
        Endpoint::Static => ui_file(&path),
        Endpoint::State => state(app, is_local, &headers),
        Endpoint::Signals => {
            let signals = app
                .hub
                .lock()
                .map(|h| json!(h.center.signals))
                .unwrap_or(json!([]));
            json_ok(signals)
        }
        Endpoint::Sketch if is_local && disconnected && !practice => sketch(app, &path, &payload),
        Endpoint::Sketch => status(StatusCode::FORBIDDEN),
        Endpoint::Firmware => firmware(app, is_local, disconnected || practice, &method, &payload),
        Endpoint::Package => package(app, is_local, disconnected || practice, &path),
        Endpoint::Login => login(app, ip, &payload),
        Endpoint::Logout => logout(app, &headers),
        Endpoint::ManualNtu if is_local && disconnected && !practice => save_manual(app, &payload),
        Endpoint::ManualNtu => status(StatusCode::FORBIDDEN),
        Endpoint::AssignUsb => {
            let Ok(mut h) = app.hub.lock() else {
                return status(StatusCode::SERVICE_UNAVAILABLE);
            };
            if !is_local || !h.center.disconnected {
                return status(StatusCode::FORBIDDEN);
            }
            if app.builds.uploading() {
                return status(StatusCode::CONFLICT);
            }
            let null = Value::Null;
            if payload.get("station").and_then(Value::as_str) == Some("GSM")
                && payload.get("confirmStatus").and_then(Value::as_bool) != Some(true)
            {
                return status(StatusCode::BAD_REQUEST);
            }
            let ok = h.monitor.as_mut().is_some_and(|m| {
                m.assign(
                    true,
                    payload.get("port").unwrap_or(&null),
                    payload.get("station").unwrap_or(&null),
                )
            });
            if ok {
                json_ok(json!({"ok": true}))
            } else {
                status(StatusCode::BAD_REQUEST)
            }
        }
        Endpoint::Demo => demo_api(app, is_local, &method, &payload),
        Endpoint::Command => command(app, path.trim_start_matches('/'), &payload),
        Endpoint::Grades => {
            let root = app.hub.lock().map(|h| h.center.root.clone());
            match root
                .ok()
                .and_then(|r| std::fs::read(r.join("grading_log.csv")).ok())
            {
                Some(data) => attachment("grading_log.csv", "text/csv", data),
                None => status(StatusCode::NOT_FOUND),
            }
        }
        Endpoint::Export => {
            let rows = app
                .hub
                .lock()
                .ok()
                .and_then(|h| h.center.history.latest(10_000).ok());
            let Some(rows) = rows else {
                return status(StatusCode::SERVICE_UNAVAILABLE);
            };
            let mut out = csv_line(&["unix_time", "mode", "action", "detail"]);
            for (at, mode, action, detail) in rows {
                out.push_str(&csv_line(&[at.to_string(), mode, action, detail]));
            }
            attachment("history.csv", "text/csv", out.into_bytes())
        }
        Endpoint::None => status(StatusCode::NOT_FOUND),
    }
}

fn page(app: &App, practice: bool, path: &str) -> Response {
    let slug = path.trim_start_matches('/');
    // Demo mode (D-84) serves the same pages over the practice simulator.
    let _ = practice;
    if !PAGES.iter().any(|(k, _)| *k == slug) {
        return status(StatusCode::NOT_FOUND);
    }
    let pages: Vec<(String, String)> = PAGES
        .iter()
        .map(|(k, v)| (k.to_string(), v.to_string()))
        .collect();
    let pages = minijinja::Value::from_iter(pages);
    let targets = minijinja::Value::from_iter(
        TARGETS
            .iter()
            .map(|t| (t.key.to_string(), vec![t.label, t.folder, t.fqbn])),
    );
    let ctx = minijinja::context! { slug => slug, pages => pages, targets => targets };
    match app
        .templates
        .get_template("shell.html")
        .and_then(|t| t.render(ctx))
    {
        Ok(html) => {
            let mut r = Response::new(Body::from(html));
            r.headers_mut().insert(
                header::CONTENT_TYPE,
                HeaderValue::from_static("text/html; charset=utf-8"),
            );
            r
        }
        Err(e) => {
            eprintln!("Template error: {e:#}");
            status(StatusCode::INTERNAL_SERVER_ERROR)
        }
    }
}

fn ui_file(path: &str) -> Response {
    if path == "/ui/assistant.js" {
        return ([(header::CONTENT_TYPE, "text/javascript; charset=utf-8")],
            include_str!("../../../crm/frontend/src/lib/assistant.js")).into_response();
    }
    let name = path.trim_start_matches("/ui/");
    let Some((file, body)) = UI_FILES
        .iter()
        .find(|(f, _)| f.trim_start_matches("ui/") == name)
    else {
        return status(StatusCode::NOT_FOUND);
    };
    let kind = if file.ends_with(".css") {
        "text/css; charset=utf-8"
    } else {
        "text/javascript; charset=utf-8"
    };
    let mut r = Response::new(Body::from(*body));
    r.headers_mut()
        .insert(header::CONTENT_TYPE, HeaderValue::from_static(kind));
    r
}

fn save_manual(app: &App, body: &Map<String, Value>) -> Response {
    let error = |code, msg: &str| (code, axum::Json(json!({"msg":msg}))).into_response();
    // `at` names an existing sample: edit it, or delete it with "delete": true.
    let at = match body.get("at") {
        None => None,
        Some(v) => match v.as_f64().filter(|t| t.is_finite() && *t > 0.0) {
            Some(t) => Some(t),
            None => return error(StatusCode::BAD_REQUEST, "Invalid sample time."),
        },
    };
    let delete = body.get("delete").and_then(Value::as_bool) == Some(true);
    if delete {
        let Some(at) = at else {
            return error(StatusCode::BAD_REQUEST, "Choose a sample to delete.");
        };
        let Some(mut log) = app.manual.as_ref().and_then(|m| m.lock().ok()) else {
            return error(StatusCode::SERVICE_UNAVAILABLE, "Manual NTU storage unavailable.");
        };
        return match log.rewrite(at, None) {
            Ok(true) => json_ok(json!({"manualNtu": log.recent})),
            Ok(false) => error(StatusCode::NOT_FOUND, "Sample not found. Refresh and retry."),
            Err(_) => error(StatusCode::INTERNAL_SERVER_ERROR, "Could not delete reading. Check local storage."),
        };
    }
    let Some(ntu) = body
        .get("ntu")
        .and_then(Value::as_f64)
        .filter(|v| v.is_finite() && *v >= 0.0)
    else {
        return error(StatusCode::BAD_REQUEST, "Enter a non-negative NTU reading.");
    };
    let batch = match body.get("batch") {
        None => "",
        Some(Value::String(s))
            if s.chars().count() <= 40
                && !s.chars().any(char::is_control)
                && !s.trim().starts_with(['=', '+', '-', '@']) =>
        {
            s.trim()
        }
        _ => {
            return error(
                StatusCode::BAD_REQUEST,
                "Invalid batch ID. Use up to 40 characters.",
            );
        }
    };
    let Some(mut log) = app.manual.as_ref().and_then(|m| m.lock().ok()) else {
        return error(
            StatusCode::SERVICE_UNAVAILABLE,
            "Manual NTU storage unavailable.",
        );
    };
    if let Some(at) = at {
        return match log.rewrite(at, Some((ntu, batch))) {
            Ok(true) => json_ok(json!({"manualNtu": log.recent})),
            Ok(false) => error(StatusCode::NOT_FOUND, "Sample not found. Refresh and retry."),
            Err(_) => error(StatusCode::INTERNAL_SERVER_ERROR, "Could not update reading. Check local storage."),
        };
    }
    if log.save(ntu, batch).is_err() {
        return error(
            StatusCode::INTERNAL_SERVER_ERROR,
            "Could not save reading. Check local storage.",
        );
    }
    json_ok(json!({"manualNtu": log.recent}))
}

pub fn state_json(app: &App, is_local: bool, signed: bool) -> Value {
    let manual = if is_local {
        app.manual
            .as_ref()
            .and_then(|m| m.lock().ok())
            .map(|log| json!(log.recent))
    } else {
        None
    };
    let Ok(mut h) = app.hub.lock() else {
        return json!({});
    };
    h.center.guard();
    let components = inspect(&mut h.center, false);
    let c = &h.center;
    let (ports, scan_error) = match &h.monitor {
        Some(m) => (json!(m.snapshot(c)), m.error.clone()),
        None => (json!([]), String::new()),
    };
    let uno = c.fresh("Uno");
    let parts = c.state_parts();
    json!({
        "at": crate::center::epoch(),
        "practice": c.practice,
        "disconnected": c.disconnected,
        "canControl": (is_local && c.practice) || signed,
        "ports": ports,
        "scanError": scan_error,
        "components": components,
        "fault": c.fault,
        "ack": c.ack,
        "resetPending": mono() < c.reset_until,
        "commissioned": c.commissioned,
        "optical": if uno { json!(c.optical_report) } else { Value::Null },
        "outlet": if uno { json!(c.outlet.map(String::from)) } else { Value::Null },
        "target": if c.disconnected { Value::Null } else { json!(c.target.to_string()) },
        "link": uno,
        "msg": c.fault,
        "rows": c.rows,
        "manualNtu": manual,
        "limit_a": c.limits.0,
        "limit_b": c.limits.1,
        "samples": c.samples,
        "events": c.events,
        "frames": c.seq,
        "reported": c.at,
        "inputs": if c.practice { json!(c.inputs) } else { Value::Null },
        "mega": parts["mega"],
        "pit": parts["pit"],
    })
}

fn state(app: &App, is_local: bool, headers: &HeaderMap) -> Response {
    let signed = signed_in(app, headers);
    json_ok(state_json(app, is_local, signed))
}

fn sketch(app: &Arc<App>, path: &str, body: &Map<String, Value>) -> Response {
    use crate::usb::{identify, list_ports};
    use sha2::Digest;
    let field = |name: &str| body.get(name).and_then(Value::as_str).unwrap_or("");
    let Some(t) = target(field("target")) else {
        return status(StatusCode::BAD_REQUEST);
    };
    let Some(mut preview) = app
        .builds
        .code
        .as_ref()
        .and_then(|code| crate::firmware::preview(code, t))
    else {
        return status(StatusCode::NOT_FOUND);
    };
    let ports = list_ports().unwrap_or_default();
    let Ok(h) = app.hub.lock() else {
        return status(StatusCode::SERVICE_UNAVAILABLE);
    };
    let Some(m) = h.monitor.as_ref() else {
        return status(StatusCode::FORBIDDEN);
    };
    let eligible = ports.into_iter().filter(|p| {
        m.released(p)
            && matches!(
                (t.key, identify(p)),
                ("mega", "Mega") | ("uno" | "unopit", "Uno") | ("nodemcu", "Pit") | (_, "")
            )
    });
    let token = |p: &crate::usb::PortInfo| {
        hex::encode(Sha256::digest(format!(
            "{}:{p:?}:{}",
            t.key, preview["revision"]
        )))
    };
    if path == "/api/source" {
        let options: Vec<_> = eligible
            .map(|p| json!({"name":p.device,"label":p.description,"id":token(&p)}))
            .collect();
        preview["ports"] = json!(options);
        return json_ok(preview);
    }
    if body.get("isolated").and_then(Value::as_bool) != Some(true)
        || field("confirmation") != format!("UPLOAD {} {}", t.key, field("port"))
    {
        return status(StatusCode::BAD_REQUEST);
    }
    let Some(port) = eligible
        .into_iter()
        .find(|p| p.device == field("port") && token(p) == field("id"))
    else {
        return (
            StatusCode::CONFLICT,
            axum::Json(json!({"msg":"Port or source changed. Reopen Upload code."})),
        )
            .into_response();
    };
    let shared = app.clone();
    let expected = port.clone();
    let recheck = move || {
        shared.hub.lock().is_ok_and(|h| {
            h.center.disconnected && h.monitor.as_ref().is_some_and(|m| m.released(&expected))
        })
    };
    match app.builds.start_upload(t, field("revision"), port, recheck) {
        Ok(()) => (StatusCode::ACCEPTED, axum::Json(json!({"ok":true}))).into_response(),
        Err(msg) => (StatusCode::CONFLICT, axum::Json(json!({"msg":msg}))).into_response(),
    }
}

fn firmware(
    app: &App,
    is_local: bool,
    allowed: bool,
    method: &Method,
    body: &Map<String, Value>,
) -> Response {
    if !is_local || !allowed {
        return status(StatusCode::FORBIDDEN);
    }
    if method == Method::POST {
        let Some(name) = body
            .get("target")
            .and_then(Value::as_str)
            .filter(|n| target(n).is_some())
        else {
            return status(StatusCode::BAD_REQUEST);
        };
        if !app.builds.start(name) {
            return (
                StatusCode::CONFLICT,
                axum::Json(json!({"msg": "Another compile is in progress"})),
            )
                .into_response();
        }
        return (StatusCode::ACCEPTED, axum::Json(json!({"ok": true}))).into_response();
    }
    let jobs: Map<String, Value> = TARGETS
        .iter()
        .map(|t| (t.key.to_string(), app.builds.status(t.key)))
        .collect();
    json_ok(Value::Object(jobs))
}

fn package(app: &App, is_local: bool, allowed: bool, path: &str) -> Response {
    let key = path.trim_start_matches("/api/package/");
    if !is_local || !allowed || target(key).is_none() {
        return status(StatusCode::FORBIDDEN);
    }
    if app.builds.status(key)["status"] != "Passed" {
        return status(StatusCode::CONFLICT);
    }
    match std::fs::read(app.builds.output.join(format!("{key}.zip"))) {
        Ok(data) => attachment(&format!("{key}.zip"), "application/zip", data),
        Err(_) => status(StatusCode::CONFLICT),
    }
}

fn login(app: &App, ip: IpAddr, body: &Map<String, Value>) -> Response {
    let now = mono();
    let Ok(mut failures) = app.failures.lock() else {
        return status(StatusCode::SERVICE_UNAVAILABLE);
    };
    let attempts = failures.entry(ip).or_default();
    attempts.retain(|t| now - t < 60.0);
    if attempts.len() >= 5 {
        return status(StatusCode::TOO_MANY_REQUESTS);
    }
    let given = match body.get("password") {
        Some(Value::String(s)) => s.clone(),
        Some(Value::Null) | None => "None".into(),
        Some(other) => other.to_string(),
    };
    let ok = !app.password.is_empty()
        && given.len() == app.password.len()
        && bool::from(given.as_bytes().ct_eq(&app.password));
    if !ok {
        attempts.push(now);
        return status(StatusCode::UNAUTHORIZED);
    }
    failures.remove(&ip);
    drop(failures);
    let token = random_hex(24);
    if let Ok(mut s) = app.sessions.lock() {
        s.insert(token.clone(), now + SESSION_SECONDS);
    }
    if let Ok(mut h) = app.hub.lock() {
        h.center.record("Operator", "Signed in");
    }
    let secure = if app.lan.is_some() { "; Secure" } else { "" };
    let cookie = format!(
        "session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age={}{secure}",
        SESSION_SECONDS as u64
    );
    let mut r = json_ok(json!({"ok": true}));
    if let Ok(v) = HeaderValue::from_str(&cookie) {
        r.headers_mut().insert(header::SET_COOKIE, v);
    }
    r
}

fn logout(app: &App, headers: &HeaderMap) -> Response {
    if let Some(token) = session_token(headers)
        && let Ok(mut s) = app.sessions.lock()
    {
        s.remove(&token);
    }
    let mut r = json_ok(json!({"ok": true}));
    r.headers_mut().insert(
        header::SET_COOKIE,
        HeaderValue::from_static("session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"),
    );
    r
}

fn save_env_mode(code_dir: Option<&std::path::Path>, active: bool) {
    let Some(code_dir) = code_dir else {
        return;
    };
    let path = code_dir.join("hub").join(".env");
    let mode_line = format!("MINELOOP_HUB_MODE={}", if active { "demo" } else { "prod" });
    let existing = std::fs::read_to_string(&path).unwrap_or_default();
    let mut found = false;
    let mut lines: Vec<String> = existing
        .lines()
        .map(|line| {
            if line.trim_start().starts_with("MINELOOP_HUB_MODE=") {
                found = true;
                mode_line.clone()
            } else {
                line.to_string()
            }
        })
        .collect();
    if !found {
        lines.push(mode_line);
    }
    let out = format!("{}\n", lines.join("\n"));
    let _ = std::fs::write(&path, out);
}

fn demo_api(app: &App, is_local: bool, method: &Method, body: &Map<String, Value>) -> Response {
    if !is_local {
        return status(StatusCode::FORBIDDEN);
    }
    let Ok(mut h) = app.hub.lock() else {
        return status(StatusCode::SERVICE_UNAVAILABLE);
    };
    if method == Method::GET {
        return json_ok(json!(h.center.demo));
    }
    let prev_active = h.center.demo.active;
    match h.center.apply_demo(body) {
        Ok(cfg) => {
            let now_active = h.center.demo.active;
            drop(h);
            if now_active != prev_active || body.contains_key("active") {
                save_env_mode(app.builds.code.as_deref(), now_active);
            }
            json_ok(cfg)
        }
        Err(msg) => (
            StatusCode::CONFLICT,
            axum::Json(json!({"ok": false, "msg": msg})),
        )
            .into_response(),
    }
}

fn command(app: &App, action: &str, body: &Map<String, Value>) -> Response {
    if !COMMANDS.contains(&action) {
        return status(StatusCode::NOT_FOUND);
    }
    let Ok(mut h) = app.hub.lock() else {
        return status(StatusCode::SERVICE_UNAVAILABLE);
    };
    let c = &mut h.center;
    match c.command(action, body) {
        Ok(()) => {
            if action == "diagnose" {
                inspect(c, true);
            }
            json_ok(json!({"ok": true, "jar": c.target.to_string()}))
        }
        Err(CmdError::Storage) => status(StatusCode::SERVICE_UNAVAILABLE),
        Err(CmdError::Rejected(msg)) => {
            c.record("Rejected", &msg);
            (
                StatusCode::CONFLICT,
                axum::Json(json!({"ok": false, "msg": msg})),
            )
                .into_response()
        }
    }
}

static PIT_FRAME: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^NodeMCU,[0-9a-f]{1,16},[0-9]{1,10},[01],[01],[01]$").unwrap());

pub fn sign(key: &[u8], data: &[u8]) -> String {
    let mut mac = Hmac::<Sha256>::new_from_slice(key).expect("any key length");
    mac.update(data);
    hex::encode(mac.finalize().into_bytes())
}

/// `POST /node/pit` on port 5001: signed frame in, signed run/stop permit out.
pub async fn pit_node(
    State(app): State<Arc<App>>,
    ConnectInfo(remote): ConnectInfo<SocketAddr>,
    req: Request,
) -> Response {
    if req.method() != Method::POST || req.uri().path() != "/node/pit" {
        return status(StatusCode::NOT_FOUND);
    }
    if local(&app, remote.ip()).is_none() {
        return status(StatusCode::FORBIDDEN);
    }
    let signature = req
        .headers()
        .get("X-Signature")
        .and_then(|v| v.to_str().ok())
        .unwrap_or("")
        .to_string();
    let Ok(data) = to_bytes(req.into_body(), 256).await else {
        return status(StatusCode::PAYLOAD_TOO_LARGE);
    };
    let practice = app.hub.lock().map(|h| h.center.practice).unwrap_or(true);
    let expected = sign(&app.key, &data);
    if practice
        || app.key.len() < 32
        || !bool::from(expected.as_bytes().ct_eq(signature.as_bytes()))
    {
        return status(StatusCode::FORBIDDEN);
    }
    let Ok(mut h) = app.hub.lock() else {
        return status(StatusCode::SERVICE_UNAVAILABLE);
    };
    let c = &mut h.center;
    if !PIT_FRAME.is_match(&data) {
        c.trip("Invalid pit frame");
        return status(StatusCode::BAD_REQUEST);
    }
    let text = String::from_utf8_lossy(&data).to_string();
    let f: Vec<&str> = text.split(',').collect();
    let n = f[2].parse().unwrap_or(0);
    c.pit(f[0], f[1], n, f[3] == "1", f[4] == "1", f[5] == "1");
    let reply = c.pit_permit();
    c.signal("Pit", "TX", reply);
    let mut signed = data.to_vec();
    signed.extend_from_slice(format!(",{reply}").as_bytes());
    sign(&app.key, &signed).into_response()
}

impl Lan {
    pub fn contains(&self, ip: Ipv4Addr) -> bool {
        let mask = if self.prefix == 0 {
            0
        } else {
            u32::MAX << (32 - u32::from(self.prefix))
        };
        u32::from(ip) & mask == u32::from(self.ip) & mask
    }
}
