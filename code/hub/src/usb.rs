//! USB inventory and receive-only telemetry. Only explicitly assigned GSM adapters receive status queries.
//! Port of the former `code/bench/hub/usb_monitor.py`.

use std::collections::{BTreeMap, HashMap};
use std::io;
use std::sync::{LazyLock, Mutex};
use std::time::Duration;

use regex::Regex;
use serde_json::{Value, json};

use crate::Hub;
use crate::center::{Center, epoch, mono};

const UNO_IDS: [(u16, u16); 4] = [
    (0x2341, 0x0001),
    (0x2341, 0x0043),
    (0x2341, 0x0243),
    (0x2A03, 0x0043),
];
const MEGA_IDS: [(u16, u16); 5] = [
    (0x2341, 0x0010),
    (0x2341, 0x0042),
    (0x2341, 0x0242),
    (0x2A03, 0x0010),
    (0x2A03, 0x0042),
];

pub fn baud(station: &str) -> u32 {
    if station == "Uno" { 9600 } else { 115_200 }
}

static NODEMCU: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?i)\bNodeMCU\b").unwrap());
static MEGA_FRAME: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^(\d{1,10}),(-?\d{1,8}),([01]),([01])$").unwrap());
static UNO_FRAME: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^(?:LINK (\d{1,10})|OUTLET) ([ABC])$").unwrap());
static ADC_FRAME: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^(\d{1,4})\s{2,}([0-5]\.\d{2})$").unwrap());
static IR_FRAME: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"^S1: (clear|cloudy)(?: \| S2: (clear|cloudy))? \| grade ([ABC])$").unwrap()
});
static PIT_FRAME: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^LEVEL (full|ok)  PUMP (on|off)(?:  WIFI .*)?$").unwrap());

/// One USB serial device as the operating system lists it.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PortInfo {
    pub device: String,
    pub vid: u16,
    pub pid: u16,
    pub serial: Option<String>,
    pub description: String,
}

/// USB ID and serial number: a different device on the same port name drops its assignment.
type Identity = (u16, u16, Option<String>);

impl PortInfo {
    fn identity(&self) -> Identity {
        (self.vid, self.pid, self.serial.clone())
    }
}

/// USB serial ports only (Bluetooth and built-in ports have no USB ID).
pub fn list_ports() -> Result<Vec<PortInfo>, String> {
    let ports = serialport::available_ports().map_err(|e| e.to_string())?;
    Ok(ports
        .into_iter()
        .filter_map(|p| match p.port_type {
            serialport::SerialPortType::UsbPort(u) => {
                let mut description = u.product.clone().unwrap_or_else(|| "USB serial".into());
                if !description.contains(&p.port_name) && cfg!(windows) {
                    description = format!("{description} ({})", p.port_name);
                }
                Some(PortInfo {
                    device: p.port_name,
                    vid: u.vid,
                    pid: u.pid,
                    serial: u.serial_number,
                    description,
                })
            }
            _ => None,
        })
        .collect())
}

pub fn identify(p: &PortInfo) -> &'static str {
    let pair = (p.vid, p.pid);
    if UNO_IDS.contains(&pair) {
        "Uno"
    } else if MEGA_IDS.contains(&pair) {
        "Mega"
    } else if NODEMCU.is_match(&p.description) {
        "Pit"
    } else {
        ""
    }
}

/// Decode one station frame in read-only mode. Never logs unrelated bytes.
pub fn receive(c: &mut Center, name: &str, line: &str, port: &str) -> bool {
    if !c.disconnected {
        return false;
    }
    let mut seq = None;
    let detail;
    match name {
        "Mega" if line.starts_with("weight = ") || line.starts_with("raw change from zero = ") => {
            let (key, number) = if let Some(v) = line
                .strip_prefix("weight = ")
                .and_then(|v| v.strip_suffix(" g"))
            {
                ("grams", v)
            } else if let Some(v) = line.strip_prefix("raw change from zero = ") {
                ("delta", v)
            } else {
                return false;
            };
            let Ok(value) = number.parse::<i32>() else {
                return false;
            };
            c.scale_report = Some(json!({(key):value}));
            c.raw = None;
            c.estop = None;
            c.reset_edge = None;
            detail = format!("{key} {value}");
        }
        "Mega" => {
            let Some(m) = MEGA_FRAME.captures(line) else {
                return false;
            };
            let n: u64 = m[1].parse().unwrap_or(0);
            let raw: i64 = m[2].parse().unwrap_or(i64::MIN);
            if n <= c.seq.get(name).copied().unwrap_or(0) {
                return false;
            }
            seq = Some(n);
            c.scale_report = None;
            c.raw = (-8_388_608 < raw && raw < 8_388_607).then_some(raw);
            c.estop = Some(&m[3] == "1");
            c.reset_edge = Some(&m[4] == "1");
            detail = format!("#{n} raw {raw}, stop {}, reset {}", &m[3], &m[4]);
        }
        "Uno" if ADC_FRAME.is_match(line) || IR_FRAME.is_match(line) => {
            let report = if let Some(m) = ADC_FRAME.captures(line) {
                let adc = m[1].parse::<u16>().unwrap_or(u16::MAX);
                let volts = m[2].parse::<f64>().unwrap_or(f64::INFINITY);
                if adc > 1023 || volts > 5.0 {
                    return false;
                }
                json!({"adc":adc,"volts":volts})
            } else if let Some(m) = IR_FRAME.captures(line) {
                json!({"s1":&m[1],"s2":m.get(2).map(|v|v.as_str()),"grade":&m[3]})
            } else {
                return false;
            };
            c.optical_report = Some(report);
            c.outlet = None;
            detail = line.to_string();
        }
        "Uno" => {
            let Some(m) = UNO_FRAME.captures(line) else {
                if line == "READY" || line == "FAULT LINK_LOST" {
                    c.signal(name, "RX", &format!("{port} · {line}"));
                }
                return false;
            };
            if let Some(s) = m.get(1) {
                let n: u64 = s.as_str().parse().unwrap_or(0);
                if n <= c.seq.get(name).copied().unwrap_or(0) {
                    return false;
                }
                seq = Some(n);
            }
            c.optical_report = None;
            c.outlet = m[2].chars().next();
            detail = line.to_string();
        }
        "Pit" => {
            let Some(m) = PIT_FRAME.captures(line) else {
                return false;
            };
            c.board = "Pit node".into();
            c.level = Some(if &m[1] == "full" { "full" } else { "ok" });
            c.pump = Some(if &m[2] == "on" { "on" } else { "off" });
            c.stop = None;
            detail = format!("level {}, relay {}", &m[1], &m[2]);
        }
        _ => return false,
    }
    if let Some(n) = seq {
        c.seq.insert(name.into(), n);
    }
    c.at.insert(name.into(), epoch());
    c.seen.insert(name.into(), mono());
    c.signal(name, "RX", &format!("{port} · {detail}"));
    true
}

#[derive(Debug, Clone)]
struct Device {
    port: String,
    station: String,
    description: String,
    assignment: String,
    gsm_capable: bool,
    identity: Identity,
    status: String,
}

/// Discovered ports, operator assignments and retry timers.
pub struct Monitor {
    /// Bench mode: station -> configured port.
    pub configured: BTreeMap<String, Option<String>>,
    devices: Vec<Device>,
    pub assignments: BTreeMap<String, String>,
    pub retry: BTreeMap<String, f64>,
    pub error: String,
    gsm_revision: u64,
}

impl Monitor {
    pub fn new(configured: BTreeMap<String, Option<String>>) -> Self {
        Monitor {
            configured,
            devices: vec![],
            gsm_revision: 0,
            assignments: BTreeMap::new(),
            retry: BTreeMap::new(),
            error: "Scanning USB ports".into(),
        }
    }

    pub fn assign(&mut self, disconnected: bool, port: &Value, station: &Value) -> bool {
        let (Some(port), Some(station)) = (port.as_str(), station.as_str()) else {
            return false;
        };
        if !disconnected || !self.devices.iter().any(|d| d.port == port) {
            return false;
        }
        if station == "GSM" {
            if !self.devices.iter().any(|d| d.port == port && d.gsm_capable)
                || self
                    .assignments
                    .iter()
                    .any(|(p, s)| p != port && s == "GSM")
            {
                return false;
            }
            self.gsm_revision += 1;
        }
        match station {
            "Auto" => {
                self.assignments.remove(port);
            }
            "Pit" | "Mega" | "Mega TFT" | "Uno" | "GSM" | "Ignore" => {
                self.assignments.insert(port.into(), station.into());
            }
            _ => return false,
        }
        true
    }

    pub fn scan(&mut self, disconnected: bool, mut found: Vec<PortInfo>) {
        found.sort_by(|a, b| a.device.cmp(&b.device));
        for old in &self.devices {
            let same = found
                .iter()
                .any(|p| p.device == old.port && p.identity() == old.identity);
            if !same {
                self.assignments.remove(&old.port);
                self.retry.remove(&old.port);
            }
        }
        self.devices = found
            .iter()
            .map(|p| {
                let station = if disconnected {
                    self.assignments
                        .get(&p.device)
                        .cloned()
                        .unwrap_or_else(|| identify(p).into())
                } else {
                    self.configured
                        .iter()
                        .find(|(_, v)| {
                            v.as_deref()
                                .is_some_and(|v| v.eq_ignore_ascii_case(&p.device))
                        })
                        .map(|(k, _)| k.clone())
                        .unwrap_or_default()
                };
                Device {
                    port: p.device.clone(),
                    station: if station == "Mega TFT" {
                        "Mega".into()
                    } else {
                        station
                    },
                    description: p.description.clone(),
                    assignment: self
                        .assignments
                        .get(&p.device)
                        .cloned()
                        .unwrap_or_else(|| "Auto".into()),
                    gsm_capable: identify(p).is_empty(),
                    identity: p.identity(),
                    status: String::new(),
                }
            })
            .collect();
        let mut counts: HashMap<String, usize> = HashMap::new();
        for d in &self.devices {
            *counts.entry(d.station.clone()).or_default() += 1;
        }
        for d in &mut self.devices {
            d.status = if d.station == "GSM" {
                "Status checks"
            } else if d.station == "Ignore" {
                "Ignored"
            } else if d.station.is_empty() {
                "Unassigned"
            } else if counts[&d.station] > 1 {
                "Ambiguous"
            } else if disconnected {
                "Listening"
            } else {
                "Configured"
            }
            .into();
        }
        self.error.clear();
    }

    pub fn snapshot(&self, c: &Center) -> Vec<Value> {
        self.devices
            .iter()
            .map(|d| {
                let mut status = d.status.clone();
                if status == "Listening" || status == "Configured" {
                    if c.fresh(&d.station) {
                        status = "Receiving".into();
                    } else if self.retry.contains_key(&d.port) {
                        status = "Busy or unavailable".into();
                    }
                }
                json!({
                    "port": d.port,
                    "station": d.station,
                    "description": d.description,
                    "assignment": d.assignment,
                    "gsmCapable": d.gsm_capable,
                    "status": status,
                })
            })
            .collect()
    }

    pub fn released(&self, port: &PortInfo) -> bool {
        self.assignments
            .get(&port.device)
            .is_some_and(|s| s == "Ignore")
            && self.devices.iter().any(|d| {
                d.port == port.device && d.identity == port.identity() && d.status == "Ignored"
            })
    }

    fn gsm_target(&self) -> Option<(String, Identity, u64)> {
        self.devices
            .iter()
            .find(|d| {
                d.station == "GSM" && self.assignments.get(&d.port).is_some_and(|s| s == "GSM")
            })
            .map(|d| (d.port.clone(), d.identity.clone(), self.gsm_revision))
    }

    /// Ports to listen on: port -> (station, identity).
    fn wanted(&self) -> BTreeMap<String, (String, Identity, u32)> {
        self.devices
            .iter()
            .filter(|d| d.status == "Listening")
            .map(|d| {
                let speed = if d.assignment == "Mega TFT" {
                    9600
                } else {
                    baud(&d.station)
                };
                (
                    d.port.clone(),
                    (d.station.clone(), d.identity.clone(), speed),
                )
            })
            .collect()
    }
}

/// A port opened for reading only.
pub trait Reader: Send {
    /// Bytes available now, without blocking.
    fn read_available(&mut self) -> io::Result<Vec<u8>>;
}

impl Reader for Box<dyn serialport::SerialPort> {
    fn read_available(&mut self) -> io::Result<Vec<u8>> {
        let n = self.bytes_to_read().map_err(io::Error::from)? as usize;
        if n == 0 {
            return Ok(vec![]);
        }
        let mut buf = vec![0; n.min(2048)];
        let got = io::Read::read(self, &mut buf)?;
        buf.truncate(got);
        Ok(buf)
    }
}

pub type Opener = dyn Fn(&str, u32) -> io::Result<Box<dyn Reader>> + Send + Sync;

/// Open with DTR and RTS low so most boards are not reset by the monitor.
pub fn open_serial(port: &str, baud: u32) -> io::Result<Box<dyn Reader>> {
    let mut p = serialport::new(port, baud)
        .timeout(Duration::from_millis(10))
        .dtr_on_open(false)
        .open()
        .map_err(io::Error::from)?;
    let _ = p.write_request_to_send(false);
    Ok(Box::new(p))
}

struct Opened {
    speed: u32,
    reader: Box<dyn Reader>,
    station: String,
    identity: Identity,
    buf: Vec<u8>,
}

/// The listening side; owns the open ports, outside the shared lock.
pub struct Listener {
    opened: BTreeMap<String, Opened>,
}

impl Default for Listener {
    fn default() -> Self {
        Self::new()
    }
}

impl Listener {
    pub fn new() -> Self {
        Listener {
            opened: BTreeMap::new(),
        }
    }

    pub fn any_open(&self) -> bool {
        !self.opened.is_empty()
    }

    fn close(&mut self, hub: &Mutex<Hub>, port: &str) {
        if let Some(o) = self.opened.remove(port)
            && let Ok(mut h) = hub.lock()
        {
            let c = &mut h.center;
            c.seen.remove(&o.station);
            c.seq.remove(&o.station);
            c.at.remove(&o.station);
            if o.station == "Pit" {
                c.board = "Pit node".into();
            }
        }
    }

    pub fn listen(&mut self, hub: &Mutex<Hub>, opener: &Opener) {
        let Some((wanted, retry)) = hub
            .lock()
            .ok()
            .and_then(|h| h.monitor.as_ref().map(|m| (m.wanted(), m.retry.clone())))
        else {
            return;
        };
        let stale: Vec<String> = self
            .opened
            .iter()
            .filter(|(p, o)| {
                wanted.get(*p) != Some(&(o.station.clone(), o.identity.clone(), o.speed))
            })
            .map(|(p, _)| p.clone())
            .collect();
        for port in stale {
            self.close(hub, &port);
        }
        for (port, (station, identity, speed)) in wanted {
            if mono() < retry.get(&port).copied().unwrap_or(0.0) {
                continue;
            }
            let result = (|| -> io::Result<()> {
                if !self.opened.contains_key(&port) {
                    let reader = opener(&port, speed)?;
                    self.opened.insert(
                        port.clone(),
                        Opened {
                            speed,
                            reader,
                            station: station.clone(),
                            identity: identity.clone(),
                            buf: vec![],
                        },
                    );
                    if let Ok(mut h) = hub.lock()
                        && let Some(m) = h.monitor.as_mut()
                    {
                        m.retry.remove(&port);
                    }
                }
                let o = self.opened.get_mut(&port).expect("just opened");
                let data = o.reader.read_available()?;
                o.buf.extend_from_slice(&data);
                while let Some(i) = o.buf.iter().position(|&b| b == b'\n') {
                    let line: Vec<u8> = o.buf.drain(..=i).collect();
                    let line = &line[..line.len() - 1];
                    if line.len() <= 180 && line.is_ascii() {
                        let text = String::from_utf8_lossy(line);
                        if let Ok(mut h) = hub.lock() {
                            receive(&mut h.center, &station, text.trim(), &port);
                        }
                    }
                }
                if o.buf.len() > 180 {
                    o.buf.clear();
                }
                Ok(())
            })();
            if result.is_err() {
                if self.opened.contains_key(&port) {
                    self.close(hub, &port);
                }
                if let Ok(mut h) = hub.lock()
                    && let Some(m) = h.monitor.as_mut()
                {
                    m.retry.insert(port.clone(), mono() + 5.0);
                }
            }
        }
    }
}

// Run outside the hub lock and station reader. The SMS sender has priority.
fn query_gsm(port: &str, identity: &Identity) -> Value {
    use mineloop_gsm::{lock, modem, open};
    let unavailable = |reason: &str| json!({"port": port, "reason": reason});
    let Ok(_guard) = lock::acquire(Duration::ZERO) else {
        return unavailable("Modem lock unavailable");
    };
    if !list_ports().is_ok_and(|ports| {
        ports
            .iter()
            .any(|p| p.device == port && p.identity() == *identity && identify(p).is_empty())
    }) {
        return unavailable("Adapter unavailable");
    }
    let baud = std::env::var("MINELOOP_SMS_BAUD")
        .ok()
        .and_then(|s| s.parse().ok())
        .unwrap_or(9600);
    let Ok(mut serial) = open(port, baud) else {
        return unavailable("Port busy or unavailable");
    };
    let Ok(status) = modem::status(&mut serial) else {
        return unavailable("Modem I/O error");
    };
    let mut report = status.to_json(epoch());
    report["port"] = json!(port);
    report
}

/// Scan every 2 s; in read-only mode also listen. Runs forever.
pub fn run(hub: &Mutex<Hub>, opener: &Opener) {
    let mut listener = Listener::new();
    let mut next_scan = 0.0;
    let mut next_check = 0.0;
    let mut selected = None;
    let mut check: Option<std::thread::JoinHandle<Value>> = None;
    loop {
        if mono() >= next_scan {
            let found = list_ports();
            if let Ok(mut h) = hub.lock() {
                let disconnected = h.center.disconnected;
                if let Some(m) = h.monitor.as_mut() {
                    match found {
                        Ok(ports) => m.scan(disconnected, ports),
                        Err(_) => {
                            m.scan(disconnected, vec![]);
                            m.error = "USB scan unavailable".into();
                        }
                    }
                }
            }
            next_scan = mono() + 2.0;
        }
        let disconnected = hub.lock().map(|h| h.center.disconnected).unwrap_or(false);
        if disconnected {
            listener.listen(hub, opener);
            if let Ok(mut h) = hub.lock() {
                let target = h.monitor.as_ref().and_then(Monitor::gsm_target);
                if target != selected {
                    selected = target;
                    h.center.gsm = selected
                        .as_ref()
                        .map(|(port, _, _)| json!({"port": port, "reason": "Checking modem"}));
                    next_check = 0.0;
                    // Discard results from a previous assignment.
                    check = None;
                }
                if check.as_ref().is_some_and(|task| task.is_finished())
                    && let Some(task) = check.take()
                {
                    h.center.gsm = Some(
                        task.join()
                            .unwrap_or_else(|_| json!({"reason": "Status check failed"})),
                    );
                }
                if let Some((port, identity, _)) = &selected
                    && check.is_none()
                    && mono() >= next_check
                {
                    let (port, identity) = (port.clone(), identity.clone());
                    check = Some(std::thread::spawn(move || query_gsm(&port, &identity)));
                    next_check = mono() + 15.0;
                }
            }
        }
        std::thread::sleep(Duration::from_millis(if listener.any_open() {
            50
        } else {
            250
        }));
    }
}
