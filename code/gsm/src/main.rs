//! `mineloop-sms`: send one SMS, or report modem status, through the Neoway M590.
//!
//! Exit codes: 0 done, 1 failed, 3 rejected before sending (bad number or
//! text), 4 outcome uncertain (do not retry), 5 modem busy (lock held).

use std::path::{Path, PathBuf};
use std::process::ExitCode;
use std::time::Duration;

use clap::{Parser, Subcommand};
use mineloop_gsm::at::log;
use mineloop_gsm::modem::{self, SendError};
use mineloop_gsm::{epoch_now, lock, open};

const DEFAULT_MESSAGE: &str = "Hello! This is a test SMS from my GSM module.";

#[derive(Parser)]
#[command(
    version,
    about = "Neoway M590 GSM modem: send one SMS or report status"
)]
struct Cli {
    /// Serial port of the modem's USB-serial adapter
    #[arg(
        long,
        global = true,
        env = "MINELOOP_SMS_PORT",
        default_value = "COM12"
    )]
    port: String,
    /// Baud rate
    #[arg(long, global = true, env = "MINELOOP_SMS_BAUD", default_value_t = 9600)]
    baud: u32,
    #[command(subcommand)]
    cmd: Cmd,
}

#[derive(Subcommand)]
enum Cmd {
    /// Pre-flight check the modem and submit one single-part SMS
    Send {
        /// Recipient, 7-15 digits with optional leading +
        #[arg(long, env = "MINELOOP_SMS_TO", hide_env_values = true)]
        to: String,
        /// GSM 03.38 text, at most 160 septets
        #[arg(long, default_value = DEFAULT_MESSAGE)]
        message: String,
        /// Seconds to wait for the modem's final SMS response
        #[arg(long, default_value_t = 60.0)]
        timeout: f64,
    },
    /// Read-only status (AT, AT+CPIN?, AT+CSQ, AT+CREG?) as JSON
    Status {
        /// Write the report here (for the hub: <hub data dir>/modem.json); default stdout
        #[arg(long)]
        out: Option<PathBuf>,
        /// Repeat every N seconds instead of once
        #[arg(long)]
        every: Option<u64>,
    },
}

/// `KEY=value` lines from `.env` in the working directory and its parents;
/// existing environment variables win, nearer files win over farther ones.
fn load_dotenv() {
    let Ok(cwd) = std::env::current_dir() else {
        return;
    };
    for dir in cwd.ancestors() {
        let Ok(text) = std::fs::read_to_string(dir.join(".env")) else {
            continue;
        };
        for line in text.lines().map(str::trim) {
            if line.is_empty() || line.starts_with('#') {
                continue;
            }
            let Some((key, value)) = line.split_once('=') else {
                continue;
            };
            let (key, mut value) = (key.trim(), value.trim());
            if value.len() >= 2
                && (value.starts_with('"') && value.ends_with('"')
                    || value.starts_with('\'') && value.ends_with('\''))
            {
                value = &value[1..value.len() - 1];
            }
            if !key.is_empty() && std::env::var_os(key).is_none() {
                // SAFETY: single-threaded, before argument parsing.
                unsafe { std::env::set_var(key, value) };
            }
        }
    }
}

fn send(port_name: &str, baud: u32, to: &str, message: &str, timeout: f64) -> ExitCode {
    // Validate before taking the lock or opening the port.
    if let Err(e) = mineloop_gsm::encode::validate_recipient(to)
        .and_then(|_| mineloop_gsm::encode::encode(message).map(drop))
    {
        log("ERROR", &e.to_string());
        return ExitCode::from(3);
    }
    let _guard = match lock::acquire(Duration::from_secs(120)) {
        Ok(g) => g,
        Err(e) => {
            log("ERROR", &e.to_string());
            return ExitCode::from(5);
        }
    };
    let mut port = match open(port_name, baud) {
        Ok(p) => p,
        Err(e) => {
            log("ERROR", &e);
            return ExitCode::from(1);
        }
    };
    log(
        "INFO",
        &format!("Opened {port_name} at {baud} baud, 8-N-1."),
    );
    let result = modem::send_sms(
        &mut port,
        to,
        message,
        Duration::from_secs_f64(timeout.max(1.0)),
    );
    drop(port);
    log("INFO", &format!("Closed {port_name}."));
    match result {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            log("ERROR", &e.to_string());
            ExitCode::from(match e {
                SendError::Rejected(_) => 3,
                SendError::Uncertain(_) => 4,
                SendError::Failed(_) => 1,
            })
        }
    }
}

fn write_atomic(path: &Path, data: &str) -> std::io::Result<()> {
    let tmp = path.with_extension("json.tmp");
    std::fs::write(&tmp, data)?;
    std::fs::rename(&tmp, path)
}

fn status_once(port_name: &str, baud: u32, out: Option<&Path>) -> ExitCode {
    let _guard = match lock::acquire(Duration::ZERO) {
        Ok(g) => g,
        Err(e) => {
            log("WARN", &format!("{e}; status skipped"));
            return ExitCode::from(5);
        }
    };
    let status = match open(port_name, baud) {
        Ok(mut port) => match modem::status(&mut port) {
            Ok(s) => s,
            Err(e) => {
                log("WARN", &format!("Serial I/O error: {e}"));
                modem::Status::default()
            }
        },
        Err(e) => {
            log("WARN", &e);
            modem::Status::default()
        }
    };
    let json = status.to_json(epoch_now()).to_string();
    match out {
        Some(path) => match write_atomic(path, &json) {
            Ok(()) => log("INFO", &format!("Wrote {}", path.display())),
            Err(e) => {
                log("ERROR", &format!("Cannot write {}: {e}", path.display()));
                return ExitCode::from(1);
            }
        },
        None => println!("{json}"),
    }
    ExitCode::SUCCESS
}

fn main() -> ExitCode {
    load_dotenv();
    let cli = Cli::parse();
    match cli.cmd {
        Cmd::Send {
            to,
            message,
            timeout,
        } => send(&cli.port, cli.baud, &to, &message, timeout),
        Cmd::Status { out, every: None } => status_once(&cli.port, cli.baud, out.as_deref()),
        Cmd::Status {
            out,
            every: Some(secs),
        } => loop {
            status_once(&cli.port, cli.baud, out.as_deref());
            std::thread::sleep(Duration::from_secs(secs.max(5)));
        },
    }
}
