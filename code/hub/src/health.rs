//! Read-only inspection. Never opens the modem or issues hardware commands.
//! Port of the former `code/bench/hub/health.py`; host metrics now work on
//! Windows as well as Linux.

use std::path::Path;
use std::sync::Mutex;

use serde_json::{Map, Value, json};
use sysinfo::{Components, Disks, System};

use crate::center::{Center, epoch};

#[derive(Debug, Clone, Default)]
pub struct Metrics {
    pub cpu: Option<f64>,
    pub ram: Option<f64>,
    pub storage: Option<f64>,
    pub temperature: Option<f64>,
    pub uptime: Option<u64>,
    pub measured: f64,
}

impl Metrics {
    fn as_map(&self) -> Map<String, Value> {
        let mut m = Map::new();
        let mut put = |k: &str, v: Option<Value>| {
            if let Some(v) = v {
                m.insert(k.into(), v);
            }
        };
        put("CPU", self.cpu.map(Value::from));
        put("RAM", self.ram.map(Value::from));
        put("Storage", self.storage.map(Value::from));
        put("Temperature", self.temperature.map(Value::from));
        put("Uptime", self.uptime.map(Value::from));
        m
    }
}

static SYSTEM: Mutex<Option<System>> = Mutex::new(None);

fn round1(x: f64) -> f64 {
    (x * 10.0).round() / 10.0
}

/// CPU and RAM use, storage use of the data folder's disk, temperature, uptime.
pub fn metrics(root: &Path) -> Metrics {
    let mut out = Metrics {
        measured: epoch(),
        ..Default::default()
    };
    if let Ok(mut guard) = SYSTEM.lock() {
        let first = guard.is_none();
        let sys = guard.get_or_insert_with(System::new);
        sys.refresh_cpu_usage();
        sys.refresh_memory();
        if !first {
            out.cpu = Some(round1(f64::from(sys.global_cpu_usage())));
        }
        if sys.total_memory() > 0 {
            let used = 1.0 - sys.available_memory() as f64 / sys.total_memory() as f64;
            out.ram = Some(round1(100.0 * used));
        }
    }
    out.uptime = Some(System::uptime());
    // `absolute`, not `canonicalize`: Windows verbatim paths (\\?\C:\) never match a mount point.
    let root = std::path::absolute(root).unwrap_or_else(|_| root.to_path_buf());
    let disks = Disks::new_with_refreshed_list();
    if let Some(d) = disks
        .iter()
        .filter(|d| root.starts_with(d.mount_point()))
        .max_by_key(|d| d.mount_point().as_os_str().len())
        && d.total_space() > 0
    {
        let used = d.total_space() - d.available_space();
        out.storage = Some(round1(100.0 * used as f64 / d.total_space() as f64));
    }
    out.temperature = std::fs::read_to_string("/sys/class/thermal/thermal_zone0/temp")
        .ok()
        .and_then(|t| t.trim().parse::<f64>().ok())
        .map(|t| t / 1000.0)
        .or_else(|| {
            Components::new_with_refreshed_list()
                .iter()
                .filter_map(|c| c.temperature())
                .map(f64::from)
                .reduce(f64::max)
                .map(round1)
        });
    out
}

struct Parts<'a> {
    c: &'a Center,
    now: f64,
    station: Option<&'static str>,
    list: Vec<Value>,
}

impl Parts<'_> {
    fn add(&mut self, name: &str, status: &str, detail: &str, source: Option<&str>) {
        let mut status = status.to_string();
        let mut detail: String = detail.chars().take(160).collect();
        let at = match source {
            Some(s) => self.c.at.get(s).map(|v| json!(v)).unwrap_or(Value::Null),
            None if status != "Unknown" => json!(self.now),
            None => Value::Null,
        };
        if let Some(s) = source
            && !self.c.fresh(s)
        {
            status = "Offline".into();
            detail = "No current frames".into();
        }
        self.list
            .push(json!({"station": self.station, "name": name, "status": status, "detail": detail, "at": at}));
    }

    fn unknown(&mut self, name: &str, detail: &str) {
        self.add(name, "Unknown", detail, None);
    }

    fn set_at(&mut self, at: Value) {
        if let Some(last) = self.list.last_mut() {
            last["at"] = at;
        }
    }
}

fn read_json(path: &Path) -> Option<Value> {
    serde_json::from_str(&std::fs::read_to_string(path).ok()?).ok()
}

/// Component list for `/state`. With `sample`, refresh host metrics, keep a
/// chart sample and record status changes.
pub fn inspect(center: &mut Center, sample: bool) -> Vec<Value> {
    let now = epoch();
    if sample || center.metrics.is_none() {
        center.metrics = Some(metrics(&center.root));
    }
    let mut m = center.metrics.clone().unwrap_or_default();
    if center.practice {
        if let Some(v) = center.demo.cpu {
            m.cpu = Some(round1(v));
        }
        if let Some(v) = center.demo.ram {
            m.ram = Some(round1(v));
        }
        if let Some(v) = center.demo.storage {
            m.storage = Some(round1(v));
        }
        if let Some(v) = center.demo.temperature {
            m.temperature = Some(round1(v));
        }
        if let Some(v) = center.demo.uptime {
            m.uptime = Some(v);
        }
    }
    let c: &Center = center;
    let mut p = Parts {
        c,
        now,
        station: None,
        list: vec![],
    };

    if c.disconnected {
        p.unknown("Safety interlock", "Read-only USB monitoring");
    } else if c.fault.is_empty() {
        p.add("Safety interlock", "Healthy", "Ready", None);
    } else {
        p.add("Safety interlock", "Fault", &c.fault, None);
    }
    if c.practice {
        p.add("Hub host", "Healthy", "Demo host · host metrics below", None);
    } else {
        p.add("Hub host", "Healthy", "Hub service responding", None);
    }
    let metric = [
        ("CPU", m.cpu, "%"),
        ("RAM", m.ram, "%"),
        ("Storage", m.storage, "%"),
        ("Temperature", m.temperature, " °C"),
        ("Uptime", m.uptime.map(|u| u as f64), " s"),
    ];
    for (key, value, unit) in metric {
        match value {
            None => p.unknown(key, "Metric unavailable"),
            Some(v) => {
                let high = (unit == "%" && v >= 90.0) || (key == "Temperature" && v >= 80.0);
                let shown = if key == "Uptime" {
                    format!("{}", v as u64)
                } else {
                    format!("{v}")
                };
                p.add(
                    key,
                    if high { "Warning" } else { "Healthy" },
                    &format!("{shown}{unit}"),
                    None,
                );
                p.set_at(json!(m.measured));
            }
        }
    }
    let board = c.board.clone();
    for (key, name) in [
        ("Pit", board.as_str()),
        ("Mega", "Arduino Mega"),
        ("Uno", "Arduino Uno"),
    ] {
        p.station = Some(key);
        let detail = if c.fresh(key) {
            "Current report"
        } else {
            "No current frames"
        };
        p.add(name, "Healthy", detail, Some(key));
    }
    p.station = Some("Pit");
    p.add(
        "Level probe",
        "Warning",
        &format!(
            "{} · open wire indistinguishable from dry",
            c.level.unwrap_or("No reading")
        ),
        Some("Pit"),
    );
    match c.stop {
        Some(true) => p.add("Tactile STOP", "Fault", "Pressed", Some("Pit")),
        Some(false) => p.add("Tactile STOP", "Healthy", "Released", Some("Pit")),
        None => p.unknown("Tactile STOP", "No switch feedback"),
    }
    let relay_ok = c.disconnected || (c.pump == Some("on")) == c.run;
    p.add(
        "Relay output",
        if relay_ok { "Healthy" } else { "Warning" },
        &format!("Reported {} · contacts unverified", c.pump.unwrap_or("—")),
        Some("Pit"),
    );
    if c.disconnected {
        p.unknown("Feed pump", "No flow feedback");
    } else {
        let req = if c.run { "run" } else { "stop" };
        p.unknown("Feed pump", &format!("No flow feedback · request {req}"));
    }
    p.unknown("Check valve", "No feedback sensor");
    p.unknown("Power cutoff", "Hardwired E-stop · no isolation feedback");
    p.unknown("12 V supply", "No voltage telemetry");
    p.station = Some("Mega");
    let raw = c.raw.map_or("None".to_string(), |r| r.to_string());
    p.add(
        "HX711",
        if c.raw.is_some() || c.scale_report.is_some() {
            "Healthy"
        } else {
            "Fault"
        },
        &format!("Raw counts · {raw}"),
        Some("Mega"),
    );
    p.unknown("Load cell", "Uncalibrated · bridge integrity unverified");
    match c.estop {
        Some(true) => p.add("E-stop sense", "Fault", "Open", Some("Mega")),
        Some(false) => p.add("E-stop sense", "Healthy", "Closed", Some("Mega")),
        None => p.unknown("E-stop sense", "No contact report"),
    }
    if c.reset_edge == Some(true) && c.fresh("Mega") {
        p.add(
            "Reset button",
            "Healthy",
            "Press detected in latest frame",
            Some("Mega"),
        );
    } else {
        p.unknown("Reset button", "Momentary input · no current press event");
    }
    p.unknown("Alarm LED", "No feedback sensor");
    p.station = Some("Uno");
    let outlet = c.outlet.map_or("—".to_string(), |o| o.to_string());
    let outlet_ok = c.outlet.is_some() && (c.disconnected || c.outlet == Some(c.target));
    let detail = if c.disconnected {
        format!(
            "Board report {}",
            c.outlet.map_or("None".to_string(), |o| o.to_string())
        )
    } else {
        format!("Command {} · board {outlet}", c.target)
    };
    p.add(
        "Outlet controller",
        if c.outlet.is_none() {
            "Unknown"
        } else if outlet_ok {
            "Healthy"
        } else {
            "Warning"
        },
        &detail,
        Some("Uno"),
    );
    p.unknown("Diverter servo", "No position encoder");
    if c.fresh("Uno")
        && let Some(optical) = &c.optical_report
    {
        if optical.get("adc").is_some() {
            p.add(
                "Turbidity sensor",
                "Healthy",
                "ADC report only",
                Some("Uno"),
            );
        } else {
            p.unknown("Turbidity sensor", "No analog reading");
            p.add(
                "HW-201 IR sensors",
                "Healthy",
                "IR test report",
                Some("Uno"),
            );
        }
    } else {
        p.unknown("Turbidity sensor", "Manual grading · no inline telemetry");
    }
    p.unknown("Water recovery", "Awaiting calibrated measurements");
    if let Some(row) = c.rows.back() {
        p.add(
            "Manual reading",
            "Warning",
            &format!(
                "{} · grade {} · {} {}",
                row.entered, row.jar, row.date, row.time
            ),
            None,
        );
        p.set_at(json!(row.at));
    } else {
        p.unknown("Manual reading", "No grade requested");
    }

    p.station = None;
    // A dashboard assignment takes precedence over the external status file.
    let modem = c.gsm.clone().or_else(|| {
        read_json(&c.root.join("modem.json")).filter(|m| {
            m.get("at")
                .and_then(Value::as_f64)
                .is_some_and(|t| 0.0 < t && t <= now)
        })
    });
    let source = c
        .gsm
        .as_ref()
        .and_then(|m| m["port"].as_str())
        .map(|port| format!("{port} · "))
        .unwrap_or_default();
    let stamp = modem.as_ref().and_then(|m| m["at"].as_f64());
    for (key, name) in [
        ("connected", "GSM modem"),
        ("sim_ready", "SIM status"),
        ("registered", "Network registration"),
        ("signal", "Signal strength"),
        ("delivered", "SMS delivery"),
    ] {
        let value = modem
            .as_ref()
            .and_then(|m| m.get(key))
            .cloned()
            .unwrap_or(Value::Null);
        match (key, &value) {
            ("connected" | "registered" | "sim_ready", Value::Bool(b)) => {
                let detail = match (key, b) {
                    ("connected", true) => "Responding",
                    ("connected", false) => "No AT response",
                    ("registered", true) => "Registered",
                    ("registered", false) => "Not registered",
                    (_, true) => "Ready",
                    (_, false) => "Not ready",
                };
                p.add(
                    name,
                    if *b { "Healthy" } else { "Warning" },
                    &format!("{source}{detail}"),
                    None,
                );
            }
            ("signal", Value::Number(n)) if n.as_u64().is_some_and(|v| v <= 31) => {
                let v = n.as_u64().unwrap_or(0);
                p.add(
                    name,
                    if v == 0 { "Warning" } else { "Healthy" },
                    &format!("{source}CSQ {v} / 31"),
                    None,
                );
            }
            (k, Value::Bool(b)) if k != "signal" => {
                p.add(
                    name,
                    if *b { "Healthy" } else { "Warning" },
                    if *b { "Confirmed" } else { "Negative report" },
                    None,
                );
            }
            _ => {
                let reason = modem
                    .as_ref()
                    .and_then(|m| m["reason"].as_str())
                    .unwrap_or("No modem report");
                if key == "delivered" {
                    p.unknown(name, "No delivery report");
                } else {
                    p.unknown(name, &format!("{source}{reason}"));
                }
                continue;
            }
        }
        let stamp = stamp.unwrap_or(0.0);
        p.set_at(json!(stamp));
        if now - stamp >= 30.0
            && let Some(last) = p.list.last_mut()
        {
            last["status"] = json!("Offline");
        }
    }

    let sync = read_json(&c.root.join("sync.json")).and_then(|s| {
        Some((
            s.get("at")?.as_f64()?,
            s.get("error")?.clone(),
            s.get("last")?.clone(),
            s.get("pending")?.clone(),
            s.get("live")?.clone(),
            s.get("sms")?.clone(),
        ))
    });
    match sync {
        Some((at, error, last, pending, live, sms)) => {
            let truthy = |v: &Value| match v {
                Value::Null => false,
                Value::Bool(b) => *b,
                Value::String(s) => !s.is_empty(),
                Value::Number(n) => n.as_f64() != Some(0.0),
                Value::Array(a) => !a.is_empty(),
                Value::Object(o) => !o.is_empty(),
            };
            let stale = !(0.0 <= now - at && now - at < 30.0);
            let status = if stale {
                "Offline"
            } else if truthy(&error) || !truthy(&last) {
                "Warning"
            } else {
                "Healthy"
            };
            let last_text = match &last {
                Value::String(s) if !s.is_empty() => s.clone(),
                v if truthy(v) => v.to_string(),
                _ => "never".into(),
            };
            let pending = match &pending {
                Value::String(s) => s.clone(),
                v => v.to_string(),
            };
            let mut detail = format!("{pending} pending · last sync {last_text}");
            if truthy(&error) {
                detail.push_str(" · connection error");
            }
            p.add("CRM sync", status, &detail, None);
            p.set_at(json!(at));
            let ledger = if !truthy(&live) || !truthy(&sms) {
                "Unknown"
            } else {
                "Warning"
            };
            let prefix = if truthy(&live) {
                "Live · "
            } else {
                "Dry run · "
            };
            p.add(
                "SMS ledger",
                ledger,
                &format!("{prefix}{sms} · delivery unverified"),
                None,
            );
        }
        None => {
            p.unknown("CRM sync", "Agent report unavailable");
            p.unknown("SMS ledger", "Agent report unavailable");
        }
    }

    let practice = p.c.practice;
    let mut parts = p.list;
    if practice {
        // Demo mode (D-84): every component reports, so nothing shows as Unknown.
        for part in &mut parts {
            if part["status"] == "Unknown" {
                part["status"] = json!("Healthy");
                part["detail"] = json!("Demo");
                part["at"] = json!(now);
            }
        }
    }
    let c = center;
    if sample {
        let raw = if c.fresh("Mega") {
            json!(c.raw)
        } else {
            Value::Null
        };
        let mut point = Map::new();
        point.insert("at".into(), json!(now));
        point.insert("raw".into(), raw);
        if c.fresh("Mega")
            && let Some(report) = &c.scale_report
        {
            point.insert("scale".into(), report.clone());
        }
        point.extend(m.as_map());
        let point = Value::Object(point);
        c.samples.push_back(point.clone());
        while c.samples.len() > 120 {
            c.samples.pop_front();
        }
        if c.disconnected {
            return parts;
        }
        for part in &parts {
            let name = part["name"].as_str().unwrap_or_default().to_string();
            let status = part["status"].as_str().unwrap_or_default().to_string();
            if c.previous.get(&name) != Some(&status) {
                c.record(&name, &status);
                c.previous.insert(name, status);
            }
        }
        if c.samples.len() == 1 || now - c.saved >= 60.0 {
            let detail = json!({"metrics": point, "parts": parts}).to_string();
            c.record("sample", &detail);
            c.saved = now;
        }
    }
    parts
}
