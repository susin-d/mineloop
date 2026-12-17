//! Local only: no serial ports, radios or SMS. Port of `test_center.py`.

use std::collections::BTreeMap;
use std::net::SocketAddr;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use axum::body::{Body, to_bytes};
use axum::extract::ConnectInfo;
use axum::http::{HeaderMap, Request, StatusCode};
use serde_json::{Value, json};
use tower::ServiceExt;

use crate::center::{Center, mono};
use crate::firmware::{Builds, Compiler};
use crate::health::inspect;
use crate::usb::{Listener, Monitor, PortInfo, Reader, receive};
use crate::web::{App, PAGES, sign};
use crate::{Hub, router};

const PASSWORD: &str = "correct horse battery";
const KEY: &str = "0123456789abcdef0123456789abcdef0123456789abcdef";

fn code_dir() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("..")
}

fn stub_compiler() -> Arc<Compiler> {
    Arc::new(|cmd: &mut std::process::Command| {
        let args: Vec<String> = cmd
            .get_args()
            .map(|a| a.to_string_lossy().into_owned())
            .collect();
        assert_eq!(args[0], "compile");
        assert!(!args.iter().any(|a| a == "upload"));
        let out = PathBuf::from(&args[args.iter().position(|a| a == "--output-dir").unwrap() + 1]);
        std::fs::create_dir_all(&out)?;
        std::fs::write(out.join("mega_station1.ino.hex"), b"fixture")?;
        Ok(std::process::Output {
            status: std::process::ExitStatus::default(),
            stdout: vec![],
            stderr: vec![],
        })
    })
}

struct Fixture {
    app: Arc<App>,
    _dir: tempfile::TempDir,
}

fn fixture_with(center: impl FnOnce(PathBuf) -> Center, monitor: bool) -> Fixture {
    let dir = tempfile::tempdir().unwrap();
    let c = center(dir.path().to_path_buf());
    let app = Arc::new(App {
        hub: Mutex::new(Hub {
            center: c,
            monitor: monitor.then(|| Monitor::new(BTreeMap::new())),
        }),
        builds: Builds::new(Some(code_dir()), dir.path().join("builds"), stub_compiler()),
        password: PASSWORD.as_bytes().to_vec(),
        key: KEY.as_bytes().to_vec(),
        lan: None,
        templates: crate::web::templates(),
        sessions: Mutex::default(),
        failures: Mutex::default(),
    });
    Fixture { app, _dir: dir }
}

/// Practice center with synthetic limits (1, 2), as in the Python fixture.
fn practice() -> Fixture {
    fixture_with(
        |root| Center::new(root, true, (Some(1.0), Some(2.0)), 120.0, false, false),
        false,
    )
}

fn disconnected() -> Fixture {
    fixture_with(
        |root| Center::new(root, false, (None, None), 120.0, false, true),
        true,
    )
}

struct Reply {
    status: StatusCode,
    headers: HeaderMap,
    body: Vec<u8>,
}

impl Reply {
    fn json(&self) -> Value {
        serde_json::from_slice(&self.body).unwrap()
    }
    fn cookie(&self) -> Option<String> {
        let v = self.headers.get("set-cookie")?.to_str().ok()?;
        Some(v.split(';').next()?.to_string())
    }
}

#[derive(Default)]
struct Req<'a> {
    host: Option<&'a str>,
    remote: Option<&'a str>,
    control: bool,
    origin: Option<&'a str>,
    cookie: Option<&'a str>,
}

async fn call(f: &Fixture, method: &str, path: &str, body: Option<Value>, r: Req<'_>) -> Reply {
    let mut req = Request::builder()
        .method(method)
        .uri(path)
        .header("host", r.host.unwrap_or("localhost"));
    if r.control {
        req = req.header("x-control", "local");
    }
    if let Some(o) = r.origin {
        req = req.header("origin", o);
    }
    if let Some(c) = r.cookie {
        req = req.header("cookie", c);
    }
    let body = match body {
        Some(v) => {
            req = req.header("content-type", "application/json");
            Body::from(v.to_string())
        }
        None => Body::empty(),
    };
    let mut req = req.body(body).unwrap();
    let remote: SocketAddr = format!("{}:50000", r.remote.unwrap_or("127.0.0.1"))
        .parse()
        .unwrap();
    req.extensions_mut().insert(ConnectInfo(remote));
    let resp = router(f.app.clone(), false).oneshot(req).await.unwrap();
    let status = resp.status();
    let headers = resp.headers().clone();
    let body = to_bytes(resp.into_body(), usize::MAX)
        .await
        .unwrap()
        .to_vec();
    Reply {
        status,
        headers,
        body,
    }
}

fn local<'a>() -> Req<'a> {
    Req {
        control: true,
        ..Default::default()
    }
}

fn with_center<T>(f: &Fixture, run: impl FnOnce(&mut Center) -> T) -> T {
    run(&mut f.app.hub.lock().unwrap().center)
}

fn cmd(c: &mut Center, action: &str, body: Value) -> Result<(), crate::center::CmdError> {
    c.command(action, body.as_object().unwrap())
}

#[tokio::test]
async fn passwordless_practice() {
    let f = practice();
    assert_eq!(
        call(&f, "GET", "/state", None, Req::default()).await.json()["canControl"],
        true
    );
    assert_eq!(
        call(&f, "GET", "/history.csv", None, Req::default())
            .await
            .status,
        200
    );
    let foreign = Req {
        host: Some("example.org"),
        ..Default::default()
    };
    assert_eq!(call(&f, "GET", "/state", None, foreign).await.status, 403);
    assert_eq!(
        call(&f, "POST", "/pit/run", Some(json!({})), Req::default())
            .await
            .status,
        403
    );
    let cross = Req {
        origin: Some("https://example.org"),
        ..local()
    };
    assert_eq!(
        call(&f, "POST", "/pit/run", Some(json!({})), cross)
            .await
            .status,
        403
    );
    let same = Req {
        origin: Some("http://localhost"),
        ..local()
    };
    assert_eq!(
        call(&f, "POST", "/pit/run", Some(json!({})), same)
            .await
            .status,
        200
    );
}

#[tokio::test]
async fn access() {
    let f = practice();
    with_center(&f, |c| c.practice = false);
    assert_eq!(
        call(&f, "GET", "/state", None, Req::default()).await.json()["canControl"],
        false
    );
    for action in [
        "grade", "pit/run", "reset", "stop", "safe", "ack", "diagnose",
    ] {
        assert_eq!(
            call(&f, "POST", &format!("/{action}"), Some(json!({})), local())
                .await
                .status,
            401
        );
    }
    assert_eq!(
        call(&f, "GET", "/history.csv", None, Req::default())
            .await
            .status,
        401
    );
    let far = Req {
        remote: Some("8.8.8.8"),
        ..Default::default()
    };
    assert_eq!(call(&f, "GET", "/state", None, far).await.status, 403);
    let wrong = call(
        &f,
        "POST",
        "/login",
        Some(json!({"password": "nope"})),
        local(),
    )
    .await;
    assert_eq!(wrong.status, 401);
    let login = call(
        &f,
        "POST",
        "/login",
        Some(json!({"password": PASSWORD})),
        local(),
    )
    .await;
    assert_eq!(login.status, 200);
    let cookie = login.cookie().unwrap();
    let signed = || Req {
        cookie: Some(&cookie),
        ..local()
    };
    assert_eq!(
        call(&f, "GET", "/state", None, signed()).await.json()["canControl"],
        true
    );
    let no_header = Req {
        cookie: Some(&cookie),
        ..Default::default()
    };
    assert_eq!(
        call(&f, "POST", "/pit/run", Some(json!({})), no_header)
            .await
            .status,
        403
    );
    let cross = Req {
        origin: Some("https://example.org"),
        ..signed()
    };
    assert_eq!(
        call(&f, "POST", "/pit/run", Some(json!({})), cross)
            .await
            .status,
        403
    );
    assert_eq!(
        call(&f, "POST", "/pit/run", Some(json!({})), signed())
            .await
            .status,
        200
    );
    assert_eq!(
        call(&f, "POST", "/pit/run", Some(json!({})), signed())
            .await
            .status,
        409
    );
    assert_eq!(
        call(&f, "POST", "/diagnose", Some(json!({})), signed())
            .await
            .status,
        200
    );
    let history = call(&f, "GET", "/history.csv", None, signed()).await;
    assert!(String::from_utf8_lossy(&history.body).contains("Operator"));
    assert_eq!(
        call(&f, "POST", "/logout", Some(json!({})), signed())
            .await
            .status,
        200
    );
    assert_eq!(
        call(&f, "GET", "/history.csv", None, signed()).await.status,
        401
    );
}

#[tokio::test]
async fn login_rate_limit() {
    let f = practice();
    with_center(&f, |c| c.practice = false);
    for _ in 0..5 {
        call(
            &f,
            "POST",
            "/login",
            Some(json!({"password": "nope"})),
            local(),
        )
        .await;
    }
    let r = call(
        &f,
        "POST",
        "/login",
        Some(json!({"password": PASSWORD})),
        local(),
    )
    .await;
    assert_eq!(r.status, 429);
}

#[test]
fn lock_and_recovery() {
    for fault in [
        "Uno", "Mega", "Pit", "timeout", "frozen", "estop", "bridge", "expired", "button",
    ] {
        let f = practice();
        with_center(&f, |c| {
            cmd(c, "grade", json!({"ntu": "0.5"})).unwrap();
            c.simulate();
            cmd(c, "pit/run", json!({})).unwrap();
            c.simulate();
            assert!(c.run && c.outlet == Some('A'), "{fault}");
            if let Some(t) = c.seen.get_mut(fault) {
                *t -= 5.0;
            } else if fault == "timeout" {
                c.started -= c.timeout;
            } else if fault == "frozen" {
                let n = c.seq["Uno"];
                c.uno(&format!("LINK {n} A")).unwrap();
            } else if fault == "estop" {
                c.mega(10, 42, 1, 0).unwrap();
            } else if fault == "bridge" {
                c.mega(10, 8_388_607, 0, 0).unwrap();
            } else if fault == "button" {
                let (board, boot) = (c.board.clone(), c.boot.clone().unwrap());
                c.pit(&board, &boot, 10, false, true, true);
            } else {
                c.graded -= 31.0;
            }
            c.guard();
            assert!(!c.run && !c.fault.is_empty() && c.target == 'C', "{fault}");
            c.simulate();
            cmd(c, "ack", json!({})).unwrap();
            assert!(cmd(c, "pit/run", json!({})).is_err(), "{fault}");
            cmd(c, "reset", json!({})).unwrap();
            assert!(!c.run && c.fault.is_empty() && c.target == 'C', "{fault}");
        });
    }
}

#[test]
fn invalid_readings_trip() {
    for entry in ["A", "inf", "nan", "-5", ""] {
        let f = practice();
        with_center(&f, |c| {
            cmd(c, "pit/run", json!({})).unwrap();
            assert!(cmd(c, "grade", json!({"ntu": entry})).is_err());
            assert!(!c.fault.is_empty() && !c.run && c.target == 'C', "{entry}");
        });
    }
}

#[test]
fn unreadable_sample_goes_to_c() {
    let f = practice();
    with_center(&f, |c| {
        cmd(c, "grade", json!({"ntu": "x", "batch": "B1"})).unwrap();
        assert_eq!(c.rows.back().unwrap().jar, "C");
        assert!(cmd(c, "grade", json!({"ntu": "1", "batch": "=cmd"})).is_err());
    });
    let log = std::fs::read_to_string(
        f.app
            .hub
            .lock()
            .unwrap()
            .center
            .root
            .join("grading_log.csv"),
    )
    .unwrap();
    assert!(log.starts_with("no,date,time,batch,entered,jar,uno_confirmed,mode"));
    assert!(log.contains(",B1,x,C,sent,practice manual"));
}

#[tokio::test]
async fn pit_auth_and_reset() {
    let f = practice();
    with_center(&f, |c| {
        c.practice = false;
        c.trip("Startup lock");
        cmd(c, "reset", json!({})).unwrap();
        assert!(!c.fault.is_empty());
        c.mega(2, 50, 0, 1).unwrap();
        assert!(c.fault.is_empty());
        c.boot = Some("ab".into());
        cmd(c, "pit/run", json!({})).unwrap();
    });
    let frame = b"NodeMCU,ab,2,0,0,0";
    let post = |sig: Option<String>| {
        let app = f.app.clone();
        async move {
            let mut req = Request::builder().method("POST").uri("/node/pit");
            if let Some(s) = sig {
                req = req.header("x-signature", s);
            }
            let mut req = req.body(Body::from(&frame[..])).unwrap();
            req.extensions_mut()
                .insert(ConnectInfo("127.0.0.1:5001".parse::<SocketAddr>().unwrap()));
            let node = axum::Router::new()
                .fallback(crate::web::pit_node)
                .with_state(app);
            let resp = node.oneshot(req).await.unwrap();
            let status = resp.status();
            (
                status,
                String::from_utf8(to_bytes(resp.into_body(), 1024).await.unwrap().to_vec())
                    .unwrap(),
            )
        }
    };
    assert_eq!(post(None).await.0, 403);
    let sig = sign(KEY.as_bytes(), frame);
    let run = [&frame[..], b",run"].concat();
    assert_eq!(post(Some(sig.clone())).await.1, sign(KEY.as_bytes(), &run));
    let stop = [&frame[..], b",stop"].concat();
    assert_eq!(post(Some(sig)).await.1, sign(KEY.as_bytes(), &stop));
    with_center(&f, |c| assert!(!c.fault.is_empty() && !c.run));
}

#[test]
fn reboot_starts_locked() {
    let f = practice();
    let root = with_center(&f, |c| {
        cmd(c, "pit/run", json!({})).unwrap();
        c.root.clone()
    });
    let fresh = Center::new(root, false, (Some(1.0), Some(2.0)), 120.0, true, false);
    assert!(!fresh.fault.is_empty() && !fresh.run && fresh.target == 'C');
    assert!(!fresh.check().is_empty());
    let rows = fresh.history.rows().unwrap();
    assert!(
        rows.iter()
            .any(|r| r.1 == "practice" && r.2 == "Pump request"),
        "history persists"
    );
    assert!(
        fresh.events.iter().all(|(_, a, _)| a == "Startup"),
        "only this mode's events reload"
    );
}

fn parts(c: &mut Center) -> BTreeMap<String, Value> {
    inspect(c, false)
        .into_iter()
        .map(|p| (p["name"].as_str().unwrap().to_string(), p))
        .collect()
}

#[test]
fn inventory() {
    let f = practice();
    with_center(&f, |c| {
        let p = parts(c);
        assert_eq!(p["Feed pump"]["status"], "Unknown");
        assert_eq!(p["Diverter servo"]["status"], "Unknown");
        assert_eq!(p["CRM sync"]["status"], "Unknown");
        let path = c.root.join("sync.json");
        let now = crate::center::epoch();
        for (stamp, error, status) in [
            (0.0, false, "Offline"),
            (now, true, "Warning"),
            (now, false, "Healthy"),
        ] {
            let sync = json!({"at": stamp, "last": "test", "pending": 0, "error": error, "live": false, "sms": {}});
            std::fs::write(&path, sync.to_string()).unwrap();
            assert_eq!(parts(c)["CRM sync"]["status"], status);
            assert!(c.fault.is_empty());
        }
    });
}

#[test]
fn modem_feedback_is_not_assumed() {
    let f = practice();
    with_center(&f, |c| {
        let path = c.root.join("modem.json");
        let now = crate::center::epoch();
        // Shape written by `mineloop-sms status`.
        let report = json!({"at": now, "connected": true, "sim_ready": true, "registered": true, "signal": 18});
        std::fs::write(&path, report.to_string()).unwrap();
        let p = parts(c);
        assert_eq!(p["GSM modem"]["status"], "Healthy");
        assert_eq!(p["Network registration"]["status"], "Healthy");
        assert_eq!(p["Signal strength"]["detail"], "CSQ 18 / 31");
        assert_eq!(p["SMS delivery"]["status"], "Unknown");
        std::fs::write(
            &path,
            json!({"at": now - 60.0, "connected": true}).to_string(),
        )
        .unwrap();
        assert_eq!(parts(c)["GSM modem"]["status"], "Offline");
        std::fs::write(
            &path,
            json!({"at": now, "connected": false, "signal": null}).to_string(),
        )
        .unwrap();
        let p = parts(c);
        assert_eq!(p["GSM modem"]["status"], "Warning");
        assert_eq!(p["Signal strength"]["status"], "Unknown");
    });
}

#[test]
fn no_restart_after_missing_permit() {
    let f = practice();
    with_center(&f, |c| {
        cmd(c, "pit/run", json!({})).unwrap();
        c.simulate();
        let (board, boot) = (c.board.clone(), c.boot.clone().unwrap());
        c.pit(&board, &boot, 3, false, false, false);
        assert!(!c.fault.is_empty() && !c.run);
    });
}

#[test]
fn level_full_stops_pump() {
    let f = practice();
    with_center(&f, |c| {
        cmd(c, "pit/run", json!({})).unwrap();
        c.simulate();
        let (board, boot) = (c.board.clone(), c.boot.clone().unwrap());
        c.pit(&board, &boot, 3, true, false, false);
        assert!(!c.run);
        assert!(cmd(c, "pit/run", json!({})).is_err());
    });
}

#[tokio::test]
async fn disconnected_is_read_only() {
    let f = disconnected();
    let state = call(&f, "GET", "/state", None, Req::default()).await.json();
    assert_eq!(state["disconnected"], true);
    assert_eq!(state["practice"], false);
    for k in ["link", "canControl"] {
        assert_eq!(state[k], false, "{k}");
    }
    assert_eq!(state["mega"]["link"], false);
    assert_eq!(state["pit"]["link"], false);
    for v in [
        &state["pit"]["cmd"],
        &state["mega"]["raw"],
        &state["outlet"],
        &state["target"],
        &state["limit_a"],
        &state["limit_b"],
    ] {
        assert!(v.is_null());
    }
    for k in ["events", "rows"] {
        assert_eq!(state[k], json!([]), "{k}");
    }
    for k in ["frames", "reported"] {
        assert_eq!(state[k], json!({}), "{k}");
    }
    assert_eq!(
        call(&f, "GET", "/api/signals", None, Req::default())
            .await
            .json(),
        json!([])
    );
    assert_eq!(
        call(&f, "GET", "/api/builds", None, Req::default())
            .await
            .status,
        200
    );
    for action in ["simulate", "pit/run", "grade", "reset"] {
        assert_eq!(
            call(&f, "POST", &format!("/{action}"), Some(json!({})), local())
                .await
                .status,
            403
        );
    }
}

#[tokio::test]
async fn pages_render() {
    let f = practice();
    with_center(&f, |c| c.practice = false);
    for (slug, title) in PAGES {
        let page = call(&f, "GET", &format!("/{slug}"), None, Req::default()).await;
        assert_eq!(page.status, 200, "{slug}");
        let html = String::from_utf8(page.body).unwrap();
        assert!(
            html.contains("/ui/app.js") && html.contains("aria-current=\"page\""),
            "{slug}"
        );
        assert!(
            html.contains(&format!("<title>{title} · MineLoop</title>")),
            "{slug}"
        );
        assert!(html.contains(">01</i>Overview"), "{slug}");
    }
    let fw = call(&f, "GET", "/firmware", None, Req::default()).await;
    let fw = String::from_utf8(fw.body).unwrap();
    for key in ["mega", "uno", "nodemcu"] {
        assert!(fw.contains(&format!("data-build=\"{key}\"")));
    }
    assert_eq!(
        call(&f, "GET", "/ui/app.js", None, Req::default())
            .await
            .status,
        200
    );
    assert_eq!(
        call(&f, "GET", "/ui/missing.js", None, Req::default())
            .await
            .status,
        404
    );
    assert_eq!(
        call(&f, "GET", "/nope", None, Req::default()).await.status,
        404
    );
}

#[tokio::test]
async fn signal_controls() {
    let f = practice();
    let change = |name: &str, value: Value| json!({"name": name, "value": value});
    assert_eq!(
        call(
            &f,
            "POST",
            "/simulate",
            Some(change("raw", json!(123))),
            local()
        )
        .await
        .status,
        200
    );
    with_center(&f, |c| assert_eq!(c.raw, Some(123)));
    assert_eq!(
        call(
            &f,
            "POST",
            "/simulate",
            Some(change("raw", json!(1 << 24))),
            local()
        )
        .await
        .status,
        409
    );
    assert_eq!(
        call(
            &f,
            "POST",
            "/simulate",
            Some(change("raw", Value::Null)),
            local()
        )
        .await
        .status,
        200
    );
    assert_eq!(
        call(
            &f,
            "POST",
            "/simulate",
            Some(change("full", json!(true))),
            local()
        )
        .await
        .status,
        200
    );
    assert_eq!(
        call(&f, "POST", "/pit/run", Some(json!({})), local())
            .await
            .status,
        409
    );
    assert_eq!(
        call(
            &f,
            "POST",
            "/simulate",
            Some(change("full", json!(false))),
            local()
        )
        .await
        .status,
        200
    );
    assert_eq!(
        call(&f, "POST", "/pit/run", Some(json!({})), local())
            .await
            .status,
        200
    );
    assert_eq!(
        call(
            &f,
            "POST",
            "/simulate",
            Some(change("estop", json!(true))),
            local()
        )
        .await
        .status,
        200
    );
    with_center(&f, |c| {
        assert!(!c.fault.is_empty() && !c.run && c.target == 'C')
    });
    assert_eq!(
        call(
            &f,
            "POST",
            "/simulate",
            Some(change("estop", json!(false))),
            local()
        )
        .await
        .status,
        200
    );
    with_center(&f, |c| assert!(!c.fault.is_empty()));
    assert_eq!(
        call(&f, "POST", "/reset", Some(json!({})), local())
            .await
            .status,
        200
    );
    with_center(&f, |c| assert!(c.fault.is_empty()));
    let signals = call(&f, "GET", "/api/signals", None, Req::default())
        .await
        .json();
    let seen: std::collections::BTreeSet<(String, String)> = signals
        .as_array()
        .unwrap()
        .iter()
        .map(|s| (s[1].as_str().unwrap().into(), s[2].as_str().unwrap().into()))
        .collect();
    let want: std::collections::BTreeSet<(String, String)> = ["Pit", "Mega", "Uno"]
        .iter()
        .flat_map(|n| ["TX", "RX"].map(|d| (n.to_string(), d.to_string())))
        .collect();
    assert_eq!(seen, want);
    with_center(&f, |c| c.practice = false);
    let login = call(
        &f,
        "POST",
        "/login",
        Some(json!({"password": PASSWORD})),
        local(),
    )
    .await;
    let cookie = login.cookie().unwrap();
    let signed = || Req {
        cookie: Some(&cookie),
        ..local()
    };
    assert_eq!(
        call(
            &f,
            "POST",
            "/simulate",
            Some(change("full", json!(true))),
            signed()
        )
        .await
        .status,
        409
    );
    assert_eq!(
        call(
            &f,
            "POST",
            "/api/builds",
            Some(json!({"target": "mega"})),
            signed()
        )
        .await
        .status,
        403
    );
    assert_eq!(
        call(&f, "GET", "/api/package/mega", None, signed())
            .await
            .status,
        403
    );
}

#[tokio::test]
async fn firmware_checks() {
    let f = disconnected();
    let bad = call(
        &f,
        "POST",
        "/api/builds",
        Some(json!({"target": "../"})),
        local(),
    )
    .await;
    assert_eq!(bad.status, 400);
    assert_eq!(
        call(&f, "GET", "/api/package/mega", None, Req::default())
            .await
            .status,
        409
    );
    let t = crate::firmware::target("mega").unwrap();
    crate::firmware::compile_target(
        &code_dir(),
        t,
        &f.app.builds.output,
        stub_compiler().as_ref(),
    )
    .unwrap();
    let jobs = call(&f, "GET", "/api/builds", None, Req::default())
        .await
        .json();
    assert_eq!(jobs["mega"]["status"], "Passed");
    assert_eq!(jobs["uno"]["status"], "Unchecked");
    let pkg = call(&f, "GET", "/api/package/mega", None, Req::default()).await;
    assert_eq!(pkg.status, 200);
    assert!(pkg.body.starts_with(b"PK"));
    // A tampered package no longer verifies.
    let path = f.app.builds.output.join("mega.zip");
    let mut z = zip::ZipWriter::new(std::fs::File::create(&path).unwrap());
    z.start_file("manifest.json", zip::write::SimpleFileOptions::default())
        .unwrap();
    std::io::Write::write_all(&mut z, b"{}").unwrap();
    z.finish().unwrap();
    assert_eq!(
        call(&f, "GET", "/api/package/mega", None, Req::default())
            .await
            .status,
        409
    );
}

struct FakePort {
    data: Arc<Mutex<BTreeMap<String, Vec<u8>>>>,
    name: String,
}

impl Reader for FakePort {
    fn read_available(&mut self) -> std::io::Result<Vec<u8>> {
        let mut d = self.data.lock().unwrap();
        Ok(d.get_mut(&self.name)
            .map(std::mem::take)
            .unwrap_or_default())
    }
}

fn port(n: u32, vid: u16, pid: u16) -> PortInfo {
    PortInfo {
        device: format!("COM{n}"),
        vid,
        pid,
        serial: Some("private".into()),
        description: "USB adapter".into(),
    }
}

#[tokio::test]
async fn usb_hotplug_and_frames() {
    let f = disconnected();
    let feed: Arc<Mutex<BTreeMap<String, Vec<u8>>>> = Arc::default();
    let opens: Arc<Mutex<Vec<(String, u32)>>> = Arc::default();
    let (feed2, opens2) = (feed.clone(), opens.clone());
    let opener = move |name: &str, baud: u32| -> std::io::Result<Box<dyn Reader>> {
        if name == "COM9" {
            return Err(std::io::Error::other("busy"));
        }
        opens2.lock().unwrap().push((name.into(), baud));
        Ok(Box::new(FakePort {
            data: feed2.clone(),
            name: name.into(),
        }))
    };
    let hub = &f.app.hub;
    let scan = |ports: Vec<PortInfo>| {
        let mut h = hub.lock().unwrap();
        h.monitor.as_mut().unwrap().scan(true, ports);
    };
    let put = |p: &str, d: &[u8]| {
        feed.lock().unwrap().insert(p.into(), d.to_vec());
    };
    let mut l = Listener::new();
    let devices = vec![
        port(2, 0x2341, 0x0042),
        port(3, 0x2341, 0x0043),
        port(4, 0x1a86, 0x7523),
    ];
    scan(devices.clone());
    l.listen(hub, &opener);
    assert!(l.is_open("COM2") && l.is_open("COM3") && !l.is_open("COM4"));
    let bauds: BTreeMap<String, u32> = opens.lock().unwrap().iter().cloned().collect();
    assert_eq!(bauds["COM3"], 9600);
    assert_eq!(bauds["COM2"], 115_200);
    {
        let h = hub.lock().unwrap();
        let snap = h.monitor.as_ref().unwrap().snapshot(&h.center);
        assert_eq!(snap.len(), 3);
        assert!(!json!(snap).to_string().contains("private"));
    }
    let r = call(
        &f,
        "POST",
        "/api/usb",
        Some(json!({"port": "COM4", "station": "Pit"})),
        local(),
    )
    .await;
    assert_eq!(r.status, 200);
    let r = call(
        &f,
        "POST",
        "/api/usb",
        Some(json!({"port": "COM1", "station": "Pit"})),
        local(),
    )
    .await;
    assert_eq!(r.status, 400);
    scan(devices.clone());
    l.listen(hub, &opener);
    put("COM2", b"1,42,");
    put("COM3", b"OUTLET B\r\n");
    put("COM4", b"LEVEL full  PUMP off  WIFI private  HUB ok\n");
    l.listen(hub, &opener);
    with_center(&f, |c| assert_eq!(c.raw, None));
    put("COM2", b"0,0\n");
    l.listen(hub, &opener);
    let state = call(&f, "GET", "/state", None, Req::default()).await.json();
    assert_eq!(state["mega"]["raw"], 42);
    assert_eq!(state["outlet"], "B");
    assert_eq!(state["pit"]["level"], "full");
    assert!(
        state["ports"]
            .as_array()
            .unwrap()
            .iter()
            .all(|p| p["status"] == "Receiving")
    );
    assert!(!state.to_string().contains("private"));
    with_center(&f, |c| {
        assert!(c.signals.iter().all(|s| s.2 == "RX"));
        *c.seen.get_mut("Mega").unwrap() -= 10.0;
    });
    put("COM2", b"1,43,0,0\n");
    l.listen(hub, &opener);
    assert!(call(&f, "GET", "/state", None, Req::default()).await.json()["mega"]["raw"].is_null());
    // A second Mega makes the station ambiguous: stop listening to both.
    let mut more = devices.clone();
    more.push(port(5, 0x2341, 0x0042));
    scan(more.clone());
    l.listen(hub, &opener);
    assert!(!l.is_open("COM2") && !l.is_open("COM5"));
    let ok = hub.lock().unwrap().monitor.as_mut().unwrap().assign(
        true,
        &json!("COM5"),
        &json!("Ignore"),
    );
    assert!(ok);
    scan(more);
    l.listen(hub, &opener);
    assert!(l.is_open("COM2"));
    scan(vec![]);
    l.listen(hub, &opener);
    assert!(!l.any_open());
    {
        let h = hub.lock().unwrap();
        assert!(h.monitor.as_ref().unwrap().assignments.is_empty());
        assert!(h.center.seen.is_empty() && h.center.at.is_empty());
    }
    scan(vec![port(9, 0x2341, 0x0042)]);
    l.listen(hub, &opener);
    {
        let h = hub.lock().unwrap();
        assert_eq!(
            h.monitor.as_ref().unwrap().snapshot(&h.center)[0]["status"],
            "Busy or unavailable"
        );
    }
    scan(vec![port(7, 0x2341, 0x0042)]);
    l.listen(hub, &opener);
    put("COM7", b"1,-99,1,0\n");
    l.listen(hub, &opener);
    with_center(&f, |c| assert!(c.raw == Some(-99) && c.estop == Some(true)));
}

#[test]
fn usb_frames() {
    let f = disconnected();
    with_center(&f, |c| {
        assert!(!receive(c, "Pit", "unrelated data", "COM8"));
        assert!(receive(c, "Pit", "LEVEL ok  PUMP on", "COM8"));
        assert!(c.level == Some("ok") && c.pump == Some("on") && c.board == "NodeMCU");
        assert!(!receive(c, "Uno", "LINK 1 Z", "COM8"));
        assert!(!receive(c, "Uno", "READY", "COM8"));
        assert!(c.signals.iter().any(|s| s.3.ends_with("READY")));
        assert!(receive(c, "Uno", "LINK 3 A", "COM8"));
        assert!(!receive(c, "Uno", "LINK 3 A", "COM8"), "repeated sequence");
        assert!(!receive(c, "Mega", "1,2,3,0", "COM8"));
        assert!(receive(c, "Mega", "1,8388607,0,0", "COM8"));
        assert_eq!(c.raw, None, "bridge limit");
    });
}

#[test]
fn bench_mega_line_parsing() {
    let f = practice();
    with_center(&f, |c| {
        let n = c.seq["Mega"] + 1;
        assert!(c.mega_line(&format!("{n},100,0,0")).is_ok());
        assert_eq!(c.raw, Some(100));
        assert!(c.mega_line("garbage").is_err());
        assert!(c.mega_line(&format!("{},1,2,0", n + 1)).is_err());
        assert!(c.uno("OUTLET Q").is_err());
        c.uno("READY").unwrap();
        assert_eq!(c.fault, "Uno restart or invalid frame");
    });
    assert!(mono() > 1_000_000.0);
}

#[test]
fn lan_parsing() {
    use crate::Lan;
    let lan = Lan::parse("192.168.1.20/24").unwrap();
    assert!(lan.contains("192.168.1.99".parse().unwrap()));
    assert!(!lan.contains("192.168.2.1".parse().unwrap()));
    assert!(Lan::parse("8.8.8.8/24").is_err());
    assert!(Lan::parse("10.0.0.0/7").is_err());
    assert!(Lan::parse("invalid").is_err());
}
