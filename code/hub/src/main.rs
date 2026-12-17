//! MineLoop bench hub for the laptop and the Raspberry Pi.
//!
//! * `--port none`: USB monitor with optional operator-confirmed GSM queries.
//! * otherwise: authenticated bench mode with heartbeats to the Uno and Mega.
//!
//! See `code/hub/README.md`.

mod center;
mod firmware;
mod health;
mod history;
mod manual;
mod usb;
mod web;

use std::collections::BTreeMap;
use std::io::{Read, Write};
use std::net::{Ipv4Addr, SocketAddr};
use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::sync::{Arc, Mutex};
use std::time::Duration;

use axum::Router;
use clap::Parser;

use center::{Center, mono};
use firmware::Builds;
use usb::Monitor;
use web::{App, Secure};

/// Everything the threads share, behind one lock.
pub struct Hub {
    pub center: Center,
    /// `None` only in the automated-test simulator.
    pub monitor: Option<Monitor>,
}

/// The private LAN interface the hub serves, e.g. `192.168.1.20/24`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Lan {
    pub ip: Ipv4Addr,
    pub prefix: u8,
}

impl Lan {
    pub fn parse(text: &str) -> Result<Lan, String> {
        let (ip, prefix) = text.split_once('/').unwrap_or((text, "32"));
        let ip: Ipv4Addr = ip
            .trim()
            .parse()
            .map_err(|_| "HUB_LAN is not an IPv4 address")?;
        let prefix: u8 = prefix
            .trim()
            .parse()
            .ok()
            .filter(|p| *p <= 32)
            .ok_or("HUB_LAN prefix is invalid")?;
        let lan = Lan { ip, prefix };
        let private = [("192.168.0.0", 16), ("172.16.0.0", 12), ("10.0.0.0", 8)]
            .iter()
            .any(|(net, bits)| {
                let net = Lan {
                    ip: net.parse().expect("literal"),
                    prefix: *bits,
                };
                prefix >= *bits && net.contains(ip)
            });
        if !private {
            return Err("HUB_LAN must be a private IPv4 interface with prefix".into());
        }
        Ok(lan)
    }
}

#[derive(Parser, Debug)]
#[command(version, about = "MineLoop bench hub (laptop and Raspberry Pi)")]
struct Cli {
    /// Uno serial port; `none` starts the USB monitor
    #[arg(long, env = "UNO_PORT")]
    port: Option<String>,
    /// Leave this port unopened at USB monitor startup (repeatable)
    #[arg(long)]
    ignore_usb: Vec<String>,
    /// Mega serial port
    #[arg(long, env = "MEGA_PORT")]
    mega: Option<String>,
    /// Uno backup pit board on USB (`uno_pit`), in place of the NodeMCU (D-65)
    #[arg(long, env = "PIT_UNO_PORT")]
    pit_uno: Option<String>,
    /// Run without the Uno
    #[arg(long)]
    no_uno: bool,
    /// Dashboard port on 127.0.0.1 (and the LAN address in bench mode)
    #[arg(long, default_value_t = 5000)]
    web_port: u16,
    /// Longest pump run in seconds before FILL TIMEOUT
    #[arg(long, default_value_t = 120)]
    pump_max_run: u64,
    /// Folder for logs, history, modem.json and sync.json
    #[arg(long, env = "MINELOOP_HUB_DATA")]
    data_dir: Option<PathBuf>,
    /// The repository's `code/` folder (sketches for firmware checks)
    #[arg(long, env = "MINELOOP_CODE_DIR")]
    code_dir: Option<PathBuf>,
    /// Compile-check firmware (`mega`, `uno`, `nodemcu`, `unopit` or `all`) and exit
    #[arg(long, value_name = "TARGET")]
    check_firmware: Option<String>,
    /// Simulated boards for automated tests only (requires --port none)
    #[arg(long, hide = true)]
    test_simulator: bool,
    /// `demo` runs simulated boards with practice data (needs --port none); `prod` uses real boards
    #[arg(long, env = "MINELOOP_HUB_MODE", default_value = "prod", value_parser = ["demo", "prod"])]
    mode: String,
}

/// The `code/` folder: holds `Cargo.toml`, `hub/`, `uno/`, `mega/` and `pit/`.
fn find_code_dir(given: Option<PathBuf>) -> Option<PathBuf> {
    let looks_right = |p: &Path| p.join("hub/Cargo.toml").is_file() && p.join("station1").is_dir();
    if let Some(p) = given {
        return looks_right(&p).then_some(p);
    }
    let starts = [std::env::current_exe().ok(), std::env::current_dir().ok()];
    starts.into_iter().flatten().find_map(|start| {
        start.ancestors().find_map(|a| {
            if looks_right(a) {
                Some(a.to_path_buf())
            } else if looks_right(&a.join("code")) {
                Some(a.join("code"))
            } else {
                None
            }
        })
    })
}

/// Grade limits are bench working values kept out of the repository (AGENTS.md, D-16).
fn load_limits(dirs: &[PathBuf]) -> Result<(f64, f64), String> {
    let mut a = std::env::var("MINELOOP_GRADE_A_BELOW").ok();
    let mut b = std::env::var("MINELOOP_GRADE_B_UP_TO").ok();
    if a.is_none() || b.is_none() {
        for dir in dirs {
            let Ok(text) = std::fs::read_to_string(dir.join("grade_limits.json")) else {
                continue;
            };
            let cfg: serde_json::Value =
                serde_json::from_str(&text).map_err(|e| format!("grade_limits.json: {e}"))?;
            let get = |k: &str| {
                cfg.get(k)
                    .filter(|v| !v.is_null())
                    .map(|v| v.to_string().trim_matches('"').to_string())
            };
            a = a.or_else(|| get("grade_a_below"));
            b = b.or_else(|| get("grade_b_up_to"));
            break;
        }
    }
    let parse = |v: Option<String>| v.and_then(|s| s.trim().parse::<f64>().ok());
    let (Some(a), Some(b)) = (parse(a), parse(b)) else {
        return Err("Grade limits not set. Copy code/hub/grade_limits.example.json to grade_limits.json \
                    in the data folder and fill in the bench working values (see code/hub/README.md)."
            .into());
    };
    if !(0.0 < a && a < b && b.is_finite()) {
        return Err("Grade limits must satisfy 0 < grade_a_below < grade_b_up_to.".into());
    }
    Ok((a, b))
}

/// The Station 2 Uno, leaving out the port given to the Uno backup pit board.
fn pick_uno(ports: &[usb::PortInfo], pit: Option<&str>) -> Result<Option<String>, String> {
    let found: Vec<&usb::PortInfo> = ports
        .iter()
        .filter(|p| usb::identify(p) == "Uno")
        .filter(|p| pit.is_none_or(|q| !p.device.eq_ignore_ascii_case(q)))
        .collect();
    match found.len() {
        0 => Ok(None),
        1 => Ok(Some(found[0].device.clone())),
        _ => Err("Multiple Uno boards. Specify --port explicitly.".into()),
    }
}

/// Simulation (tests only), interlock guard and a health sample every 2 s.
fn watch(app: Arc<App>) {
    let mut next_sample = 0.0;
    loop {
        if let Ok(mut h) = app.hub.lock() {
            let c = &mut h.center;
            if c.practice {
                c.simulate();
            }
            c.guard();
            if mono() >= next_sample {
                health::inspect(c, true);
                next_sample = mono() + 2.0;
            }
            if c.storage_failed {
                c.storage_failed = false;
                c.trip("Local diagnostic or storage error");
            }
        }
        std::thread::sleep(Duration::from_millis(200));
    }
}

/// Bench mode: read one board's frames and send its heartbeat once a second
/// (and at once when the requested grade changes). The Uno backup pit board
/// gets no heartbeat: it gets `R` or `S` in answer to each `PIT` frame, as the
/// NodeMCU gets a signed answer to each poll. Any error drops the link.
fn serial_worker(app: Arc<App>, name: &'static str, port: String) {
    loop {
        let result = (|| -> Result<(), String> {
            let mut usb = serialport::new(&port, usb::baud(name))
                .timeout(Duration::from_millis(100))
                .open()
                .map_err(|e| e.to_string())?;
            let mut next_send = 0.0;
            let mut previous: Option<char> = None;
            let mut buf: Vec<u8> = Vec::new();
            loop {
                let mut chunk = [0u8; 128];
                match usb.read(&mut chunk) {
                    Ok(n) => buf.extend_from_slice(&chunk[..n]),
                    Err(e) if e.kind() == std::io::ErrorKind::TimedOut => {}
                    Err(e) => return Err(e.to_string()),
                }
                let mut lines = vec![];
                while let Some(i) = buf.iter().position(|&b| b == b'\n') {
                    lines.push(buf.drain(..=i).collect::<Vec<u8>>());
                }
                if buf.len() > 100 {
                    lines.push(std::mem::take(&mut buf));
                }
                let mut h = app.hub.lock().map_err(|_| "lock")?;
                let c = &mut h.center;
                for line in lines {
                    let text = std::str::from_utf8(&line)
                        .map_err(|_| "not text")?
                        .trim()
                        .to_string();
                    if text.is_empty() {
                        continue;
                    }
                    if name == "Pit" {
                        let permit = c.pit_line(&text).map_err(|_| "invalid frame")?;
                        if let Some(permit) = permit {
                            let tx = if permit == "run" { "R\n" } else { "S\n" };
                            usb.write_all(tx.as_bytes()).map_err(|e| e.to_string())?;
                        }
                        continue;
                    }
                    let frame = if name == "Uno" {
                        c.uno(&text)
                    } else {
                        c.mega_line(&text)
                    };
                    frame.map_err(|_| "invalid frame")?;
                }
                c.guard();
                if name == "Pit" {
                    continue;
                }
                let now = mono();
                if now >= next_send || previous != Some(c.target) {
                    previous = Some(c.target);
                    let tx = if name == "Uno" {
                        format!("{}H", c.target)
                    } else {
                        "H".to_string()
                    };
                    usb.write_all(tx.as_bytes()).map_err(|e| e.to_string())?;
                    c.signal(name, "TX", &tx);
                    next_send = now + 1.0;
                }
            }
        })();
        if let Err(e) = result {
            eprintln!("{name} serial: {e}");
        }
        if let Ok(mut h) = app.hub.lock() {
            h.center.seen.remove(name);
            h.center.trip(&format!("{name} serial fault"));
        }
        std::thread::sleep(Duration::from_secs(2));
    }
}

fn router(app: Arc<App>, secure: bool) -> Router {
    Router::new()
        .fallback(web::handle)
        .layer(axum::Extension(Secure(secure)))
        .with_state(app)
}

fn main() -> ExitCode {
    let cli = Cli::parse();
    let code = find_code_dir(cli.code_dir.clone());
    let data = cli.data_dir.clone().unwrap_or_else(|| {
        code.as_ref()
            .map_or_else(|| PathBuf::from("mineloop-data"), |c| c.join("hub/data"))
    });
    let builds_dir = data.join("builds");
    let builds = Builds::new(code.clone(), builds_dir, Arc::new(firmware::real_compiler));

    if let Some(which) = cli.check_firmware.as_deref() {
        let keys: Vec<&str> = if which == "all" {
            firmware::TARGETS.iter().map(|t| t.key).collect()
        } else if firmware::target(which).is_some() {
            vec![which]
        } else {
            eprintln!("Unknown target {which}: use mega, uno, nodemcu, unopit or all");
            return ExitCode::from(2);
        };
        let mut failed = false;
        for key in keys {
            let status = builds.run_now(key);
            println!("{key} {status}");
            failed |= status["status"] != "Passed";
        }
        return if failed {
            ExitCode::FAILURE
        } else {
            ExitCode::SUCCESS
        };
    }

    match run(cli, code, data, builds) {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("error: {e}");
            ExitCode::from(2)
        }
    }
}

fn run(cli: Cli, code: Option<PathBuf>, data: PathBuf, builds: Builds) -> Result<(), String> {
    let practice = cli.test_simulator || cli.mode == "demo";
    let monitor_only = cli.port.as_deref() == Some("none");
    if practice && !monitor_only {
        return Err("Demo mode requires --port none".into());
    }
    if cli.pump_max_run == 0 {
        return Err("--pump-max-run must be positive".into());
    }
    let mut lan = None;
    let (mut password, mut key) = (Vec::new(), Vec::new());
    let mut configured: BTreeMap<String, Option<String>> = BTreeMap::new();
    let mut ports = (None, None, None);

    let mut center = if monitor_only && !practice {
        // Read-only USB monitor: ignore every live setting.
        Center::new(
            data.clone(),
            false,
            (None, None),
            cli.pump_max_run as f64,
            false,
            true,
        )
    } else {
        password = std::env::var("MINELOOP_OPERATOR_PASSWORD")
            .unwrap_or_default()
            .into_bytes();
        key = std::env::var("PIT_KEY").unwrap_or_default().into_bytes();
        if !practice && password.len() < 12 {
            return Err("Set MINELOOP_OPERATOR_PASSWORD (12+ characters)".into());
        }
        let root = if practice {
            data.join("practice")
        } else {
            data.clone()
        };
        std::fs::create_dir_all(&root)
            .map_err(|e| format!("Cannot create {}: {e}", root.display()))?;
        if !practice
            && let Ok(text) = std::env::var("HUB_LAN")
            && !text.is_empty()
        {
            lan = Some(Lan::parse(&text)?);
        }
        let mut uno = if cli.no_uno { None } else { cli.port.clone() };
        if !practice && !cli.no_uno && uno.is_none() {
            uno = pick_uno(
                &usb::list_ports().unwrap_or_default(),
                cli.pit_uno.as_deref(),
            )?;
        }
        let given: Vec<&String> = [&uno, &cli.mega, &cli.pit_uno]
            .into_iter()
            .flatten()
            .collect();
        for (i, a) in given.iter().enumerate() {
            if given[i + 1..].iter().any(|b| a.eq_ignore_ascii_case(b)) {
                return Err("Use distinct serial devices".into());
            }
        }
        // The pit answers either over USB (Uno backup) or signed over the LAN (NodeMCU).
        let pit_ready = cli.pit_uno.is_some() || (lan.is_some() && key.len() >= 32);
        let ready = pit_ready
            && uno.is_some()
            && cli.mega.is_some()
            && std::env::var("CUTOFF_VERIFIED").as_deref() == Ok("yes");
        let limits = if practice {
            println!("Using synthetic practice limits only. No site calibration loaded.");
            (1.0, 2.0)
        } else {
            let mut dirs = vec![root.clone()];
            if let Some(c) = &code {
                dirs.push(c.join("hub"));
            }
            load_limits(&dirs)?
        };
        configured.insert("Mega".into(), cli.mega.clone());
        configured.insert("Uno".into(), uno.clone());
        if cli.pit_uno.is_some() {
            configured.insert("Pit".into(), cli.pit_uno.clone());
        }
        ports = (uno, cli.mega.clone(), cli.pit_uno.clone());
        Center::new(
            root,
            practice,
            (Some(limits.0), Some(limits.1)),
            cli.pump_max_run as f64,
            ready,
            false,
        )
    };
    center.demo.can_toggle = monitor_only;
    center.demo.active = practice;
    if center.disconnected {
        std::fs::create_dir_all(&data)
            .map_err(|e| format!("Cannot create {}: {e}", data.display()))?;
    }

    let manual = if monitor_only && !practice {
        manual::ManualLog::load(&data)
            .map(Mutex::new)
            .map_err(|e| {
                eprintln!("Manual NTU storage unavailable: {e}");
            })
            .ok()
    } else {
        None
    };
    let app = Arc::new(App {
        manual,
        hub: Mutex::new(Hub {
            center,
            monitor: (!practice).then(|| {
                let mut monitor = Monitor::new(configured);
                if monitor_only {
                    for port in &cli.ignore_usb {
                        monitor.assignments.insert(port.clone(), "Ignore".into());
                    }
                }
                monitor
            }),
        }),
        builds,
        password,
        key,
        lan,
        templates: web::templates(),
        sessions: Mutex::default(),
        failures: Mutex::default(),
    });

    if !practice {
        let a = app.clone();
        std::thread::spawn(move || usb::run(&a.hub, &usb::open_serial));
    }
    if !monitor_only {
        for (name, port) in [
            ("Uno", ports.0.clone()),
            ("Mega", ports.1.clone()),
            ("Pit", ports.2.clone()),
        ] {
            if let Some(port) = port {
                let a = app.clone();
                std::thread::spawn(move || serial_worker(a, name, port));
            }
        }
    }
    {
        let a = app.clone();
        std::thread::spawn(move || watch(a));
    }

    let runtime = tokio::runtime::Runtime::new().map_err(|e| e.to_string())?;
    runtime.block_on(async move {
        let local = SocketAddr::from(([127, 0, 0, 1], cli.web_port));
        let listener = tokio::net::TcpListener::bind(local)
            .await
            .map_err(|e| format!("Cannot listen on {local}: {e}"))?;
        if let Some(lan) = lan {
            // ring keeps cross-builds for the Pi free of cmake/NASM. It lacks
            // post-quantum key exchange, acceptable on the private bench LAN.
            #[allow(deprecated)]
            let _ = rustls::crypto::ring::default_provider().install_default();
            let cert = std::env::var("HUB_CERT").map_err(|_| "Set HUB_CERT for LAN access")?;
            let tls_key =
                std::env::var("HUB_TLS_KEY").map_err(|_| "Set HUB_TLS_KEY for LAN access")?;
            let tls = axum_server::tls_rustls::RustlsConfig::from_pem_file(cert, tls_key)
                .await
                .map_err(|e| format!("TLS files: {e}"))?;
            let web_addr = SocketAddr::from((lan.ip, cli.web_port));
            let web = router(app.clone(), true).into_make_service_with_connect_info::<SocketAddr>();
            tokio::spawn(async move {
                if let Err(e) = axum_server::bind_rustls(web_addr, tls).serve(web).await {
                    eprintln!("LAN dashboard stopped: {e}");
                }
            });
            // With the Uno backup on USB, nothing answers pit polls on the LAN.
            if !practice && ports.2.is_none() {
                let node_addr = SocketAddr::from((lan.ip, 5001));
                let node = Router::new()
                    .fallback(web::pit_node)
                    .with_state(app.clone())
                    .into_make_service_with_connect_info::<SocketAddr>();
                let l = tokio::net::TcpListener::bind(node_addr)
                    .await
                    .map_err(|e| format!("Cannot listen on {node_addr}: {e}"))?;
                tokio::spawn(async move {
                    let _ = axum::serve(l, node).await;
                });
            }
        }
        let label = if monitor_only && !practice {
            "USB monitor"
        } else {
            "Local console"
        };
        println!("{label} http://127.0.0.1:{}", cli.web_port);
        let _ = std::io::stdout().flush();
        let service = router(app, false).into_make_service_with_connect_info::<SocketAddr>();
        axum::serve(listener, service)
            .with_graceful_shutdown(async {
                let _ = tokio::signal::ctrl_c().await;
            })
            .await
            .map_err(|e| e.to_string())
    })
}
