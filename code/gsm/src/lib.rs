//! MineLoop GSM modem support (Neoway M590 over a USB-serial adapter).
//!
//! * [`modem::send_sms`]: pre-flight checks and one single-part GSM 03.38 SMS.
//! * [`modem::status`]: read-only `AT`/`AT+CPIN?`/`AT+CSQ`/`AT+CREG?` report.
//! * [`lock`]: the modem lock shared with the CRM agent.

pub mod at;
pub mod encode;
pub mod lock;
pub mod modem;

use std::time::Duration;

/// Open the modem's serial port, 8-N-1, no flow control.
pub fn open(port: &str, baud: u32) -> Result<Box<dyn serialport::SerialPort>, String> {
    serialport::new(port, baud)
        .timeout(Duration::from_millis(200))
        .flow_control(serialport::FlowControl::None)
        .open()
        .map_err(|e| {
            format!(
                "Cannot open {port} at {baud} baud: {e}. Check the USB-serial adapter, \
                 driver/device state, and that no serial monitor owns the port."
            )
        })
}

/// Seconds since the Unix epoch, as the hub's JSON files use.
pub fn epoch_now() -> f64 {
    std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_secs_f64())
        .unwrap_or(0.0)
}
