//! Pre-flight checks, single SMS submission and a read-only status report.

use std::fmt;
use std::io;
use std::sync::LazyLock;
use std::time::Duration;

use regex::bytes::Regex;

use crate::at::{self, Outcome, Transport, command, has_ok, log, show};
use crate::encode::{self, Rejected};

static CREG: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?-u)\+CREG:\s*\d+\s*,\s*(\d+)").unwrap());
static CSMS: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?-u)\+CSMS:\s*\d+\s*,\s*\d+\s*,\s*(\d+)").unwrap());
static CSQ: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?-u)\+CSQ:\s*(\d+)\s*,").unwrap());
static CMGS: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(?-u)\+CMGS:\s*\d+").unwrap());

const STEP: Duration = Duration::from_secs(5);
const DIAGNOSTIC: Duration = Duration::from_secs(4);

/// Why an SMS was not (or not certainly) submitted.
#[derive(Debug)]
pub enum SendError {
    /// Bad recipient or text; nothing was sent to the modem.
    Rejected(Rejected),
    /// The text went out but the modem did not answer: do not retry blindly.
    Uncertain(String),
    /// Anything else (port, SIM, network, modem refusal).
    Failed(String),
}

impl fmt::Display for SendError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            SendError::Rejected(r) => write!(f, "{r}"),
            SendError::Uncertain(m) | SendError::Failed(m) => f.write_str(m),
        }
    }
}

impl std::error::Error for SendError {}

impl From<io::Error> for SendError {
    fn from(e: io::Error) -> Self {
        SendError::Failed(format!("Serial I/O error: {e}"))
    }
}

fn require_ok(response: &[u8], outcome: Outcome, operation: &str) -> Result<(), SendError> {
    if outcome == Outcome::Final && has_ok(response) {
        Ok(())
    } else {
        Err(SendError::Failed(format!(
            "{operation} did not return OK: {}",
            show(response)
        )))
    }
}

fn diagnostic(port: &mut dyn Transport, text: &str) -> io::Result<Vec<u8>> {
    let (response, outcome) = command(port, text, DIAGNOSTIC, false, text)?;
    if outcome != Outcome::Final {
        log("WARN", &format!("No final response for {text}"));
    }
    Ok(response)
}

/// Registration status 1 (home) or 5 (roaming).
pub fn registered(response: &[u8]) -> Option<bool> {
    CREG.captures(response)
        .map(|c| matches!(&c[1], b"1" | b"5"))
}

/// RSSI 0–31, or `None` for 99 (unknown) or no answer.
pub fn signal(response: &[u8]) -> Option<u8> {
    let c = CSQ.captures(response)?;
    std::str::from_utf8(&c[1])
        .ok()?
        .parse()
        .ok()
        .filter(|v| *v <= 31)
}

/// Run the pre-flight checks and submit one single-part SMS.
/// The recipient is validated and the text encoded before the port is touched.
pub fn send_sms(
    port: &mut dyn Transport,
    recipient: &str,
    message: &str,
    final_timeout: Duration,
) -> Result<(), SendError> {
    encode::validate_recipient(recipient).map_err(SendError::Rejected)?;
    let payload = encode::encode(message).map_err(SendError::Rejected)?;
    let shown_to = encode::mask(recipient);

    port.clear_input()?;
    let (response, outcome) = command(port, "AT", STEP, false, "AT")?;
    require_ok(&response, outcome, "AT")?;

    for text in [
        "ATI", "AT+CPIN?", "AT+CSQ", "AT+CREG?", "AT+COPS?", "AT+CSCA?", "AT+CMGF?", "AT+CSCS?",
        "AT+CSMP?", "AT+CSMS?",
    ] {
        let response = diagnostic(port, text)?;
        match text {
            "AT+CPIN?"
                if !response
                    .to_ascii_uppercase()
                    .windows(5)
                    .any(|w| w == b"READY") =>
            {
                return Err(SendError::Failed(format!(
                    "SIM is not READY: {}",
                    show(&response)
                )));
            }
            "AT+CREG?" if registered(&response) != Some(true) => {
                return Err(SendError::Failed(format!(
                    "Not registered on the network: {}",
                    show(&response)
                )));
            }
            "AT+CSMS?" => {
                let ok = CSMS.captures(&response).is_some_and(|c| &c[1] == b"1");
                if !ok {
                    return Err(SendError::Failed(format!(
                        "Modem SMS mobile-originated service is unavailable: {}",
                        show(&response)
                    )));
                }
            }
            _ => {}
        }
    }

    let (response, outcome) = command(port, "AT+CMGF=1", STEP, false, "AT+CMGF=1")?;
    require_ok(&response, outcome, "Set SMS text mode")?;
    let (response, outcome) = command(port, "AT+CSCS=\"GSM\"", STEP, false, "AT+CSCS=\"GSM\"")?;
    require_ok(&response, outcome, "Set GSM default alphabet")?;

    let (response, outcome) = command(
        port,
        &format!("AT+CMGS=\"{recipient}\""),
        Duration::from_secs(15),
        true,
        &format!("AT+CMGS=\"{shown_to}\""),
    )?;
    if outcome != Outcome::Prompt {
        return Err(SendError::Failed(format!(
            "Modem did not issue the SMS input prompt; message was not sent: {}",
            show(&response)
        )));
    }

    log(
        "TX",
        &format!(
            "GSM-03.38 message bytes ({}): {}",
            payload.len(),
            show(&payload)
        ),
    );
    port.write_all(&payload)?;
    log("TX", "Ctrl+Z raw byte: 0x1A");
    port.write_all(&[0x1A])?;

    let (response, outcome) = at::read_response(port, final_timeout, false)?;
    log("RX", &show(&response));
    if outcome == Outcome::Timeout {
        return Err(SendError::Uncertain(
            "Timed out after submitting the message; outcome is uncertain. \
             Do not retry until modem/network status is checked."
                .into(),
        ));
    }
    if !CMGS.is_match(&response) || !has_ok(&response) {
        return Err(SendError::Failed(format!(
            "SMS was not confirmed submitted: {}",
            show(&response)
        )));
    }
    log(
        "SUCCESS",
        "Modem returned +CMGS followed by OK; submission accepted, delivery not confirmed.",
    );
    Ok(())
}

/// Read-only modem state for the hub's Health page.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Status {
    pub connected: bool,
    pub sim_ready: Option<bool>,
    pub registered: Option<bool>,
    pub signal: Option<u8>,
}

/// Query `AT`, `AT+CPIN?`, `AT+CSQ`, `AT+CREG?` only. Never changes modem settings.
pub fn status(port: &mut dyn Transport) -> io::Result<Status> {
    port.clear_input()?;
    let (response, outcome) = command(port, "AT", STEP, false, "AT")?;
    if outcome != Outcome::Final || !has_ok(&response) {
        return Ok(Status::default());
    }
    let cpin = diagnostic(port, "AT+CPIN?")?;
    let csq = diagnostic(port, "AT+CSQ")?;
    let creg = diagnostic(port, "AT+CREG?")?;
    Ok(Status {
        connected: true,
        sim_ready: at::is_final(&cpin)
            .then(|| cpin.to_ascii_uppercase().windows(5).any(|w| w == b"READY")),
        registered: registered(&creg),
        signal: signal(&csq),
    })
}

impl Status {
    /// JSON shape read by `code/hub` (`modem.json`).
    pub fn to_json(&self, at_epoch: f64) -> serde_json::Value {
        serde_json::json!({
            "at": at_epoch,
            "connected": self.connected,
            "sim_ready": self.sim_ready,
            "registered": self.registered,
            "signal": self.signal,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::VecDeque;

    /// Answers each command with a scripted reply; records what was written.
    struct Fake {
        replies: VecDeque<(&'static str, &'static [u8])>,
        pending: Vec<u8>,
        written: Vec<u8>,
    }

    impl Fake {
        fn new(replies: &[(&'static str, &'static [u8])]) -> Self {
            Fake {
                replies: replies.iter().copied().collect(),
                pending: vec![],
                written: vec![],
            }
        }
    }

    impl Transport for Fake {
        fn write_all(&mut self, data: &[u8]) -> io::Result<()> {
            self.written.extend_from_slice(data);
            let trigger = data == [0x1A] || data.ends_with(b"\r");
            if trigger && let Some((expect, reply)) = self.replies.pop_front() {
                if !expect.is_empty() {
                    let sent = String::from_utf8_lossy(data);
                    assert!(sent.starts_with(expect), "expected {expect}, got {sent}");
                }
                self.pending.extend_from_slice(reply);
            }
            Ok(())
        }
        fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
            if self.pending.is_empty() {
                std::thread::sleep(Duration::from_millis(5));
                return Ok(0);
            }
            let n = self.pending.len().min(buf.len());
            buf[..n].copy_from_slice(&self.pending[..n]);
            self.pending.drain(..n);
            Ok(n)
        }
        fn clear_input(&mut self) -> io::Result<()> {
            Ok(())
        }
    }

    const PREFLIGHT: [(&str, &[u8]); 11] = [
        ("AT\r", b"\r\nOK\r\n"),
        ("ATI", b"\r\nNeoway M590\r\nOK\r\n"),
        ("AT+CPIN?", b"\r\n+CPIN: READY\r\nOK\r\n"),
        ("AT+CSQ", b"\r\n+CSQ: 18,99\r\nOK\r\n"),
        ("AT+CREG?", b"\r\n+CREG: 0,1\r\nOK\r\n"),
        ("AT+COPS?", b"\r\nOK\r\n"),
        ("AT+CSCA?", b"\r\nOK\r\n"),
        ("AT+CMGF?", b"\r\n+CMGF: 0\r\nOK\r\n"),
        ("AT+CSCS?", b"\r\nOK\r\n"),
        ("AT+CSMP?", b"\r\nOK\r\n"),
        ("AT+CSMS?", b"\r\n+CSMS: 0,1,1,1\r\nOK\r\n"),
    ];

    fn script(tail: &[(&'static str, &'static [u8])]) -> Fake {
        let mut all = PREFLIGHT.to_vec();
        all.extend_from_slice(tail);
        Fake::new(&all)
    }

    #[test]
    fn sends_after_preflight() {
        let mut fake = script(&[
            ("AT+CMGF=1", b"\r\nOK\r\n"),
            ("AT+CSCS=\"GSM\"", b"\r\nOK\r\n"),
            ("AT+CMGS=\"+911234560001\"", b"\r\n> "),
            ("", b"\r\n+CMGS: 7\r\n\r\nOK\r\n"),
        ]);
        send_sms(
            &mut fake,
            "+911234560001",
            "Pump stopped",
            Duration::from_secs(1),
        )
        .unwrap();
        assert!(fake.written.ends_with(&[0x1A]));
    }

    #[test]
    fn rejects_before_touching_port() {
        let mut fake = Fake::new(&[]);
        let err = send_sms(&mut fake, "12", "hi", Duration::from_secs(1)).unwrap_err();
        assert!(matches!(err, SendError::Rejected(_)));
        assert!(fake.written.is_empty());
    }

    #[test]
    fn unregistered_aborts() {
        let mut replies = PREFLIGHT.to_vec();
        replies[4] = ("AT+CREG?", b"\r\n+CREG: 0,2\r\nOK\r\n");
        let mut fake = Fake::new(&replies);
        let err = send_sms(&mut fake, "+911234560001", "hi", Duration::from_secs(1)).unwrap_err();
        assert!(err.to_string().contains("Not registered"));
    }

    #[test]
    fn silent_after_ctrl_z_is_uncertain() {
        let mut fake = script(&[
            ("AT+CMGF=1", b"\r\nOK\r\n"),
            ("AT+CSCS=\"GSM\"", b"\r\nOK\r\n"),
            ("AT+CMGS", b"\r\n> "),
        ]);
        let err =
            send_sms(&mut fake, "+911234560001", "hi", Duration::from_millis(200)).unwrap_err();
        assert!(matches!(err, SendError::Uncertain(_)));
    }

    #[test]
    fn status_report() {
        let mut fake = Fake::new(&[
            ("AT\r", b"\r\nOK\r\n"),
            ("AT+CPIN?", b"\r\n+CPIN: READY\r\nOK\r\n"),
            ("AT+CSQ", b"\r\n+CSQ: 99,99\r\nOK\r\n"),
            ("AT+CREG?", b"\r\n+CREG: 0,5\r\nOK\r\n"),
        ]);
        let s = status(&mut fake).unwrap();
        assert_eq!(
            s,
            Status {
                connected: true,
                sim_ready: Some(true),
                registered: Some(true),
                signal: None
            }
        );
    }
}
