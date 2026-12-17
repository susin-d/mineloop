//! Bench interlocks. All transitions run under the hub's single state lock.
//! Port of the former `code/bench/hub/control.py`.

use std::collections::{BTreeMap, VecDeque};
use std::fs::OpenOptions;
use std::io::Write;
use std::path::PathBuf;
use std::sync::LazyLock;
use std::time::Instant;

use serde::Serialize;
use serde_json::{Map, Value, json};

use crate::health::Metrics;
use crate::history::{History, csv_line};

static START: LazyLock<Instant> = LazyLock::new(Instant::now);

/// Monotonic seconds. Offset so that "never" (0) is always long ago, as with
/// Python's `time.monotonic()` on a running system.
pub fn mono() -> f64 {
    1_000_000.0 + START.elapsed().as_secs_f64()
}

pub fn epoch() -> f64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}

fn now_date_time() -> (String, String) {
    let now = chrono::Local::now();
    (
        now.format("%Y-%m-%d").to_string(),
        now.format("%H:%M:%S").to_string(),
    )
}

pub const STATIONS: [&str; 3] = ["Mega", "Uno", "Pit"];
const RAW_MIN: i64 = -8_388_608;
const RAW_MAX: i64 = 8_388_607;

#[derive(Debug, Clone, Serialize)]
pub struct GradeRow {
    pub at: f64,
    pub no: u64,
    pub date: String,
    pub time: String,
    pub batch: String,
    pub entered: String,
    pub jar: String,
    pub confirmed: bool,
}

#[derive(Debug, Clone, Copy, Default, Serialize)]
pub struct Inputs {
    pub full: bool,
    pub estop: bool,
    pub raw: Option<i64>,
}

/// Why an operator command did not go through.
#[derive(Debug)]
pub enum CmdError {
    /// Refused by an interlock or invalid input (HTTP 409).
    Rejected(String),
    /// History or log could not be written (HTTP 503).
    Storage,
}

/// A malformed station frame. The serial worker treats it as a link fault.
#[derive(Debug)]
pub struct BadFrame;

pub struct Center {
    pub root: PathBuf,
    pub disconnected: bool,
    pub practice: bool,
    pub limits: (Option<f64>, Option<f64>),
    pub timeout: f64,
    pub commissioned: bool,
    pub fault: String,
    pub ack: bool,
    pub reset_until: f64,
    pub target: char,
    pub outlet: Option<char>,
    /// Row number and jar of the grade awaiting the Uno's report.
    pub pending: Option<(u64, char)>,
    pub run: bool,
    pub issued: bool,
    pub started: f64,
    pub changed: f64,
    pub graded: f64,
    pub pump: Option<&'static str>,
    pub level: Option<&'static str>,
    pub raw: Option<i64>,
    // USB-only diagnostic sketches. Never used by the control loop.
    pub scale_report: Option<Value>,
    pub optical_report: Option<Value>,
    pub reset_edge: Option<bool>,
    pub estop: Option<bool>,
    pub stop: Option<bool>,
    pub board: String,
    pub boot: Option<String>,
    pub seq: BTreeMap<String, u64>,
    pub seen: BTreeMap<String, f64>,
    pub at: BTreeMap<String, f64>,
    pub rows: VecDeque<GradeRow>,
    pub samples: VecDeque<Value>,
    pub signals: VecDeque<(f64, String, String, String)>,
    pub inputs: Inputs,
    pub events: VecDeque<(f64, String, String)>,
    pub previous: BTreeMap<String, String>,
    pub history: History,
    pub mode: &'static str,
    pub gsm: Option<Value>,
    pub metrics: Option<Metrics>,
    pub saved: f64,
    /// Set when history or a log could not be written.
    pub storage_failed: bool,
}

impl Center {
    pub fn new(
        root: PathBuf,
        practice: bool,
        limits: (Option<f64>, Option<f64>),
        timeout: f64,
        commissioned: bool,
        disconnected: bool,
    ) -> Self {
        let mode = if practice { "practice" } else { "bench" };
        let history = if disconnected {
            History::Memory(vec![])
        } else {
            History::File(root.join("history.jsonl"))
        };
        let events = history
            .latest(usize::MAX)
            .unwrap_or_default()
            .into_iter()
            .filter(|(_, m, a, _)| m == mode && a != "sample")
            .take(59)
            .map(|(at, _, a, d)| (at, a, d))
            .collect();
        let mut c = Center {
            root,
            disconnected,
            practice,
            limits,
            timeout,
            commissioned: commissioned || practice,
            fault: if practice {
                String::new()
            } else {
                "Startup lock".into()
            },
            ack: false,
            reset_until: 0.0,
            target: 'C',
            outlet: None,
            pending: None,
            run: false,
            issued: false,
            started: 0.0,
            changed: 0.0,
            graded: 0.0,
            pump: None,
            level: None,
            raw: None,
            scale_report: None,
            optical_report: None,
            reset_edge: None,
            estop: None,
            stop: None,
            board: "Pit node".into(),
            boot: None,
            seq: BTreeMap::new(),
            seen: BTreeMap::new(),
            at: BTreeMap::new(),
            rows: VecDeque::new(),
            samples: VecDeque::new(),
            signals: VecDeque::new(),
            inputs: Inputs::default(),
            events,
            previous: BTreeMap::new(),
            history,
            mode,
            gsm: None,
            metrics: None,
            saved: 0.0,
            storage_failed: false,
        };
        if disconnected {
            c.fault.clear();
            return c;
        }
        let why = if c.fault.is_empty() {
            "Demo".to_string()
        } else {
            c.fault.clone()
        };
        c.record("Startup", &why);
        if practice {
            c.simulate();
        }
        c
    }

    pub fn record(&mut self, action: &str, detail: &str) {
        let now = epoch();
        if action != "sample" {
            self.events.push_front((now, action.into(), detail.into()));
            self.events.truncate(60);
        }
        let row = (
            now,
            self.mode.to_string(),
            action.to_string(),
            detail.to_string(),
        );
        if self.history.append(row).is_err() {
            self.storage_failed = true;
        }
    }

    fn log(&mut self, name: &str, columns: &[&str], values: &[String]) {
        let path = self.root.join(format!("{name}_log.csv"));
        let result = (|| {
            let mut f = OpenOptions::new().create(true).append(true).open(&path)?;
            if f.metadata()?.len() == 0 {
                f.write_all(csv_line(columns).as_bytes())?;
            }
            f.write_all(csv_line(values).as_bytes())
        })();
        if result.is_err() {
            self.storage_failed = true;
        }
    }

    pub fn set_run(&mut self, run: bool, why: &str) {
        if run == self.run {
            return;
        }
        self.run = run;
        if !run {
            self.issued = false;
        }
        self.changed = mono();
        if run {
            self.started = self.changed;
        }
        self.record("Pump request", why);
        let (date, time) = now_date_time();
        let event = if run {
            "run".to_string()
        } else {
            format!("stop: {why}")
        };
        let level = self.level.unwrap_or("").to_string();
        let pump = self.pump.unwrap_or("").to_string();
        self.log(
            "pit",
            &["date", "time", "event", "level", "pump"],
            &[date, time, event, level, pump],
        );
    }

    pub fn trip(&mut self, why: &str) {
        if self.target != 'C' {
            self.graded = mono();
        }
        self.target = 'C';
        if let Some((_, jar)) = self.pending
            && jar != 'C'
        {
            self.pending = None;
        }
        self.reset_until = 0.0;
        let new = self.fault != why;
        self.fault = why.to_string();
        self.set_run(false, why);
        if new {
            self.ack = false;
            self.record("Fault", why);
        }
    }

    pub fn fresh(&self, name: &str) -> bool {
        self.seen.get(name).is_some_and(|&t| mono() - t < 3.0)
    }

    pub fn check(&self) -> String {
        for name in STATIONS {
            if !self.fresh(name) {
                return format!("{name} telemetry missing");
            }
        }
        if self.estop != Some(false) || self.stop == Some(true) {
            return "Stop input active".into();
        }
        if self.raw.is_none() {
            return "HX711 invalid".into();
        }
        if !matches!(self.level, Some("ok" | "full")) {
            return "Level invalid".into();
        }
        let now = mono();
        if self.run && now - self.started >= self.timeout {
            return "FILL TIMEOUT".into();
        }
        if self.target != 'C' && now - self.graded >= 30.0 {
            return "Manual reading expired".into();
        }
        if (self.outlet != Some(self.target) || self.pending.is_some()) && now - self.graded >= 3.0
        {
            return "Outlet acknowledgement missing".into();
        }
        if (self.pump == Some("on")) != self.run && now - self.changed >= 3.0 {
            return "Relay acknowledgement missing".into();
        }
        String::new()
    }

    pub fn guard(&mut self) {
        if self.disconnected {
            return;
        }
        let reason = self.check();
        if !reason.is_empty() {
            self.trip(&reason);
        } else if self.level == Some("full") {
            self.set_run(false, "level full");
        }
    }

    pub fn signal(&mut self, station: &str, direction: &str, detail: &str) {
        self.signals
            .push_front((epoch(), station.into(), direction.into(), detail.into()));
        self.signals.truncate(160);
    }

    fn frame(&mut self, name: &str, n: u64) -> bool {
        if self.seen.contains_key(name) && !self.fresh(name) {
            self.trip(&format!("{name} telemetry missing"));
        }
        if n <= self.seq.get(name).copied().unwrap_or(0) {
            self.seen.remove(name);
            self.seq.remove(name);
            self.trip(&format!("{name} counter reset or frozen"));
            return false;
        }
        self.seq.insert(name.into(), n);
        self.at.insert(name.into(), epoch());
        self.seen.insert(name.into(), mono());
        true
    }

    pub fn pit(&mut self, board: &str, boot: &str, n: u64, full: bool, running: bool, stop: bool) {
        if self.boot.as_deref() != Some(boot) {
            if self.boot.is_some() {
                self.trip("Pit reboot");
            }
            self.seq.remove("Pit");
            self.boot = Some(boot.into());
        }
        if !self.frame("Pit", n) {
            return;
        }
        self.board = board.into();
        self.level = Some(if full { "full" } else { "ok" });
        self.stop = Some(stop);
        if stop {
            self.trip("Pit STOP or timeout");
        }
        let pump = if running { "on" } else { "off" };
        if Some(pump) != self.pump {
            self.record("Relay report", pump);
        }
        if self.run && !running && self.issued && !full {
            self.trip("Pump permit interrupted");
        }
        let level = self.level.unwrap_or("");
        self.signal(
            "Pit",
            "RX",
            &format!("#{n} level {level}, relay {pump}, stop {}", u8::from(stop)),
        );
        self.pump = Some(pump);
        self.guard();
        self.issued = self.run;
    }

    /// The answer a pit board gets after each frame: `run` only while the
    /// operator's run request stands and nothing has tripped.
    pub fn pit_permit(&self) -> &'static str {
        if self.run && self.fault.is_empty() {
            "run"
        } else {
            "stop"
        }
    }

    /// One line from the Uno backup pit board over USB (D-65).
    /// `PIT <boot> <seq> <full 0/1> <pump 0/1>` returns the permit to send back.
    /// Other lines (start-up banner, `LEVEL … PUMP …` status) carry no state
    /// and are ignored; a malformed `PIT` line is a link fault.
    pub fn pit_line(&mut self, line: &str) -> Result<Option<&'static str>, BadFrame> {
        let Some(rest) = line.strip_prefix("PIT ") else {
            return Ok(None);
        };
        let fields: Vec<&str> = rest.split(' ').collect();
        let [boot, n, full, running] = fields[..] else {
            return Err(BadFrame);
        };
        let hex = |s: &str| {
            (1..=16).contains(&s.len())
                && s.bytes()
                    .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
        };
        let flag = |s: &str| match s {
            "0" => Ok(false),
            "1" => Ok(true),
            _ => Err(BadFrame),
        };
        if !hex(boot) || n.is_empty() || n.len() > 10 || !n.bytes().all(|b| b.is_ascii_digit()) {
            return Err(BadFrame);
        }
        let n: u64 = n.parse().map_err(|_| BadFrame)?;
        let (full, running) = (flag(full)?, flag(running)?);
        self.pit("Uno", boot, n, full, running, false);
        let reply = self.pit_permit();
        self.signal("Pit", "TX", reply);
        Ok(Some(reply))
    }

    pub fn mega(&mut self, n: u64, raw: i64, estop: u8, reset: u8) -> Result<(), BadFrame> {
        if !self.frame("Mega", n) {
            return Ok(());
        }
        if estop > 1 || reset > 1 {
            return Err(BadFrame);
        }
        self.signal(
            "Mega",
            "RX",
            &format!("#{n} raw {raw}, stop {estop}, reset {reset}"),
        );
        self.reset_edge = Some(reset == 1);
        self.estop = Some(estop == 1);
        self.raw = (RAW_MIN < raw && raw < RAW_MAX).then_some(raw);
        if estop == 1 || self.raw.is_none() {
            self.trip(if estop == 1 {
                "Stop input active"
            } else {
                "HX711 invalid"
            });
        } else if reset == 1 && mono() < self.reset_until {
            // A blocked reset leaves the lock in place; the operator sees the fault.
            let _ = self.reset();
        }
        Ok(())
    }

    /// One `seq,raw,stop,reset` line from the Mega.
    pub fn mega_line(&mut self, line: &str) -> Result<(), BadFrame> {
        let fields: Vec<&str> = line.split(',').collect();
        let [n, raw, estop, reset] = fields[..] else {
            return Err(BadFrame);
        };
        let n = n.trim().parse().map_err(|_| BadFrame)?;
        let raw = raw.trim().parse().map_err(|_| BadFrame)?;
        let estop = estop.trim().parse().map_err(|_| BadFrame)?;
        let reset = reset.trim().parse().map_err(|_| BadFrame)?;
        self.mega(n, raw, estop, reset)
    }

    pub fn uno(&mut self, line: &str) -> Result<(), BadFrame> {
        let parts: Vec<&str> = line.split_whitespace().collect();
        let grade = if line.starts_with("LINK ") {
            let [_, seq, grade] = parts[..] else {
                return Err(BadFrame);
            };
            let seq = seq.parse().map_err(|_| BadFrame)?;
            if !self.frame("Uno", seq) {
                return Ok(());
            }
            grade
        } else if line.starts_with("OUTLET ") {
            *parts.get(1).ok_or(BadFrame)?
        } else {
            self.trip("Uno restart or invalid frame");
            return Ok(());
        };
        let grade = match grade {
            "A" => 'A',
            "B" => 'B',
            "C" => 'C',
            _ => return Err(BadFrame),
        };
        if Some(grade) != self.outlet || self.pending.is_some() {
            self.record("Uno report", &grade.to_string());
        }
        self.signal("Uno", "RX", line);
        self.outlet = Some(grade);
        if let Some((no, _)) = self.pending
            && grade == self.target
        {
            if let Some(row) = self.rows.iter_mut().find(|r| r.no == no) {
                row.confirmed = true;
            }
            self.pending = None;
        }
        Ok(())
    }

    /// Practice frames for automated tests (`--test-simulator`).
    pub fn simulate(&mut self) {
        let n = self.seq.values().copied().max().unwrap_or(0) + 1;
        let raw = self
            .inputs
            .raw
            .unwrap_or_else(|| (2400.0 + 100.0 * (n as f64 / 12.0).sin()).round() as i64);
        self.signal("Mega", "TX", "H");
        let tx = format!("{}H", self.target);
        self.signal("Uno", "TX", &tx);
        let _ = self.mega(n, raw, u8::from(self.inputs.estop), 0);
        let _ = self.uno(&format!("LINK {n} {}", self.target));
        let (full, run) = (self.inputs.full, self.run);
        self.pit("NodeMCU", "demo", n, full, run, false);
        self.signal("Pit", "TX", if self.run { "run" } else { "stop" });
        // Demo mode (D-84): fill the readings real boards would report.
        let delta = raw - 2000;
        self.scale_report = Some(serde_json::json!({"delta": delta, "grams": delta / 2}));
        let adc = (380.0 + 120.0 * (n as f64 / 9.0).sin()).round() as u16;
        self.optical_report = Some(serde_json::json!({
            "adc": adc,
            "volts": (f64::from(adc) * 5.0 / 1023.0 * 100.0).round() / 100.0,
            "s1": "clear",
            "s2": "clear",
            "grade": self.target.to_string(),
        }));
        // A demo lab sample about once a minute keeps the NTU chart and list moving.
        if (self.rows.is_empty() || n % 30 == 0) && self.pending.is_none() {
            let ntu = [12.0, 35.0, 58.0, 24.0, 81.0, 46.0][(n as usize / 30) % 6];
            let mut body = serde_json::Map::new();
            body.insert("ntu".into(), serde_json::json!(ntu.to_string()));
            body.insert("batch".into(), serde_json::json!(format!("DEMO-{}", n / 30 + 1)));
            let _ = self.command("grade", &body);
        }
    }

    pub fn reset(&mut self) -> Result<(), CmdError> {
        if !self.check().is_empty()
            || self.pump != Some("off")
            || self.outlet != Some('C')
            || !self.commissioned
        {
            return Err(CmdError::Rejected(
                "Reset blocked until safety checks pass".into(),
            ));
        }
        self.fault.clear();
        self.reset_until = 0.0;
        self.ack = false;
        self.record("Reset", "Local operator · idle");
        Ok(())
    }

    pub fn command(&mut self, action: &str, body: &Map<String, Value>) -> Result<(), CmdError> {
        let result = self.command_inner(action, body);
        if self.storage_failed {
            self.storage_failed = false;
            self.trip("Storage unavailable");
            return Err(CmdError::Storage);
        }
        result
    }

    fn command_inner(&mut self, action: &str, body: &Map<String, Value>) -> Result<(), CmdError> {
        let reject = |m: &str| Err(CmdError::Rejected(m.into()));
        if self.disconnected {
            return reject("Hardware disconnected");
        }
        self.guard();
        match action {
            "simulate" if self.practice => {
                let value = body.get("name").and_then(Value::as_str);
                let v = body.get("value").cloned().unwrap_or(Value::Null);
                match value {
                    Some("raw") => {
                        let raw = match &v {
                            Value::Null => None,
                            Value::Number(n) => match n.as_i64() {
                                Some(x) if (RAW_MIN..=RAW_MAX).contains(&x) && n.is_i64() => {
                                    Some(x)
                                }
                                _ => return reject("Enter a signed 24-bit count"),
                            },
                            _ => return reject("Enter a signed 24-bit count"),
                        };
                        self.inputs.raw = raw;
                    }
                    Some(name @ ("full" | "estop")) => {
                        let Value::Bool(b) = v else {
                            return reject("Invalid practice input");
                        };
                        if name == "full" {
                            self.inputs.full = b;
                        } else {
                            self.inputs.estop = b;
                        }
                    }
                    _ => return reject("Invalid practice input"),
                }
                self.simulate();
                let name = value.unwrap_or("");
                self.record("Practice input", &format!("{name} = {}", python_repr(&v)));
            }
            "stop" => self.trip("Operator safe stop"),
            "pit/stop" => self.set_run(false, "operator"),
            "ack" => self.ack = true,
            "reset" => {
                if self.practice {
                    self.reset()?;
                } else if self.commissioned && self.check().is_empty() {
                    self.reset_until = mono() + 15.0;
                } else {
                    return reject("Check interlocks and commissioning");
                }
            }
            "diagnose" => {
                let check = self.check();
                let detail = if check.is_empty() {
                    "Current safety frames valid".into()
                } else {
                    check
                };
                self.record("Diagnostics", &detail);
            }
            "clear" => self.rows.clear(),
            "safe" => self.grade('C', "C (safe button)", "")?,
            _ if !self.fault.is_empty() || !self.commissioned => return reject("Controls locked"),
            "pit/run" => {
                if self.level != Some("ok") || self.pump != Some("off") || self.run {
                    return reject("Check level and relay");
                }
                self.issued = false;
                self.set_run(true, "operator");
            }
            "grade" => {
                let text = |k: &str| match body.get(k) {
                    None => String::new(),
                    Some(Value::String(s)) => s.trim().to_string(),
                    Some(Value::Null) => "None".into(),
                    Some(other) => other.to_string(),
                };
                let entry = text("ntu");
                let batch = text("batch");
                if batch.chars().count() > 40
                    || batch.starts_with(['=', '+', '-', '@'])
                    || batch.chars().any(|c| c.is_control())
                {
                    return reject("Invalid batch");
                }
                let value = entry
                    .parse::<f64>()
                    .ok()
                    .filter(|v| v.is_finite() && *v >= 0.0 && entry.chars().count() <= 20);
                let Some(value) = value else {
                    self.trip("Invalid manual reading");
                    if entry.eq_ignore_ascii_case("x") {
                        return self.grade('C', "x", &batch);
                    }
                    return reject("Enter a nonnegative reading");
                };
                let (Some(a), Some(b)) = self.limits else {
                    return reject("Grade limits not set");
                };
                let jar = if value < a {
                    'A'
                } else if value <= b {
                    'B'
                } else {
                    'C'
                };
                self.grade(jar, &entry, &batch)?;
            }
            _ => return reject("Unknown action"),
        }
        self.record("Operator", action);
        Ok(())
    }

    pub fn grade(&mut self, jar: char, entry: &str, batch: &str) -> Result<(), CmdError> {
        if jar != 'C' && self.pending.is_some() {
            return Err(CmdError::Rejected(
                "Awaiting previous grade acknowledgement".into(),
            ));
        }
        self.target = jar;
        self.graded = mono();
        let (date, time) = now_date_time();
        let no = self.rows.back().map_or(1, |r| r.no + 1);
        self.rows.push_back(GradeRow {
            at: epoch(),
            no,
            date: date.clone(),
            time: time.clone(),
            batch: batch.into(),
            entered: entry.into(),
            jar: jar.to_string(),
            confirmed: false,
        });
        while self.rows.len() > 300 {
            self.rows.pop_front();
        }
        self.pending = Some((no, jar));
        let mode = format!("{} manual", self.mode);
        self.log(
            "grading",
            &[
                "no",
                "date",
                "time",
                "batch",
                "entered",
                "jar",
                "uno_confirmed",
                "mode",
            ],
            &[
                no.to_string(),
                date,
                time,
                batch.into(),
                entry.into(),
                jar.to_string(),
                "sent".into(),
                mode,
            ],
        );
        self.record("Outlet request", &jar.to_string());
        Ok(())
    }

    /// The `mega`, `pit` and station parts of `/state`.
    pub fn state_parts(&self) -> Value {
        let mega = self.fresh("Mega");
        let pit = self.fresh("Pit");
        json!({
            "mega": {
                "scale": if mega { json!(self.scale_report) } else { Value::Null },
                "resetEdge": if mega { json!(self.reset_edge) } else { Value::Null },
                "link": mega,
                "raw": if mega { json!(self.raw) } else { Value::Null },
                "estop": if mega { json!(self.estop) } else { Value::Null },
            },
            "pit": {
                "board": self.board,
                "stop": if pit { json!(self.stop) } else { Value::Null },
                "link": pit,
                "level": if pit { json!(self.level) } else { Value::Null },
                "pump": if pit { json!(self.pump) } else { Value::Null },
                "cmd": if self.disconnected { Value::Null } else { json!(if self.run { "run" } else { "stop" }) },
                "msg": self.fault,
            },
        })
    }
}

/// How Python printed practice inputs in the activity log.
fn python_repr(v: &Value) -> String {
    match v {
        Value::Null => "None".into(),
        Value::Bool(true) => "True".into(),
        Value::Bool(false) => "False".into(),
        other => other.to_string(),
    }
}
