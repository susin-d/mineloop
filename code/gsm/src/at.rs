//! AT command transport with the same response rules as the former `send_sms.py`.

use std::io;
use std::sync::LazyLock;
use std::time::{Duration, Instant};

use regex::bytes::Regex;

static FINAL: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"(?i-u)(?:^|\r?\n)(OK|ERROR|\+CME ERROR:[^\r\n]*|\+CMS ERROR:[^\r\n]*)\s*(?:\r?\n|$)",
    )
    .unwrap()
});
static OK_LINE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?i-u)(?:^|\r?\n)OK(?:\r?\n|$)").unwrap());

/// Byte link to the modem. Reads return `Ok(0)` when nothing arrived within a
/// short poll interval.
pub trait Transport {
    fn write_all(&mut self, data: &[u8]) -> io::Result<()>;
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize>;
    fn clear_input(&mut self) -> io::Result<()>;
}

impl Transport for Box<dyn serialport::SerialPort> {
    fn write_all(&mut self, data: &[u8]) -> io::Result<()> {
        io::Write::write_all(self, data)?;
        io::Write::flush(self)
    }

    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        match io::Read::read(self, buf) {
            Err(e) if e.kind() == io::ErrorKind::TimedOut => Ok(0),
            other => other,
        }
    }

    fn clear_input(&mut self) -> io::Result<()> {
        self.clear(serialport::ClearBuffer::Input)
            .map_err(io::Error::from)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Outcome {
    Final,
    Prompt,
    Timeout,
}

pub fn is_final(response: &[u8]) -> bool {
    FINAL.is_match(response)
}

pub fn has_ok(response: &[u8]) -> bool {
    OK_LINE.is_match(response)
}

/// Printable form of modem bytes for logs.
pub fn show(bytes: &[u8]) -> String {
    format!("b\"{}\"", bytes.escape_ascii())
}

/// Timestamped `[time] DIRECTION: message` line on stdout.
pub fn log(direction: &str, message: &str) {
    let now = chrono::Local::now().format("%Y-%m-%dT%H:%M:%S%:z");
    println!("[{now}] {direction}: {message}");
}

pub fn read_response(
    port: &mut dyn Transport,
    timeout: Duration,
    wait_for_prompt: bool,
) -> io::Result<(Vec<u8>, Outcome)> {
    let deadline = Instant::now() + timeout;
    let mut response = Vec::new();
    let mut buf = [0u8; 256];
    while Instant::now() < deadline {
        let n = port.read(&mut buf)?;
        if n == 0 {
            continue;
        }
        response.extend_from_slice(&buf[..n]);
        if wait_for_prompt && response.contains(&b'>') {
            return Ok((response, Outcome::Prompt));
        }
        if is_final(&response) {
            return Ok((response, Outcome::Final));
        }
    }
    Ok((response, Outcome::Timeout))
}

/// Send one command (ASCII + CR) and read its response.
pub fn command(
    port: &mut dyn Transport,
    text: &str,
    timeout: Duration,
    wait_for_prompt: bool,
    shown: &str,
) -> io::Result<(Vec<u8>, Outcome)> {
    let mut encoded = text.as_bytes().to_vec();
    encoded.push(b'\r');
    port.clear_input()?;
    log("TX", &show(format!("{shown}\r").as_bytes()));
    port.write_all(&encoded)?;
    let (response, outcome) = read_response(port, timeout, wait_for_prompt)?;
    log("RX", &show(&response));
    Ok((response, outcome))
}
