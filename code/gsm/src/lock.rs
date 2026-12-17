//! One modem user at a time. Shares the lock file used by
//! `crm/iot/hub_agent/sms.py` (`MINELOOP_MODEM_LOCK`, default
//! `<temp>/mineloop-modem.lock`). `File::try_lock` uses `LockFileEx` on
//! Windows and `flock` on Unix, which conflict with the agent's
//! `msvcrt.locking` and `fcntl.flock` locks.

use std::fs::{File, OpenOptions, TryLockError};
use std::io;
use std::path::PathBuf;
use std::time::{Duration, Instant};

pub fn path() -> PathBuf {
    std::env::var_os("MINELOOP_MODEM_LOCK")
        .filter(|v| !v.is_empty())
        .map(PathBuf::from)
        .unwrap_or_else(|| std::env::temp_dir().join("mineloop-modem.lock"))
}

/// Held while the modem is in use; released on drop.
pub struct ModemLock(#[allow(dead_code)] File);

/// Wait up to `timeout` for the lock. `timeout` zero tries once.
pub fn acquire(timeout: Duration) -> io::Result<ModemLock> {
    let path = path();
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)?;
    }
    let file = OpenOptions::new()
        .create(true)
        .truncate(false)
        .write(true)
        .open(&path)?;
    let deadline = Instant::now() + timeout;
    loop {
        match file.try_lock() {
            Ok(()) => return Ok(ModemLock(file)),
            Err(TryLockError::WouldBlock) if Instant::now() < deadline => {
                std::thread::sleep(Duration::from_millis(250));
            }
            Err(TryLockError::WouldBlock) => {
                return Err(io::Error::new(
                    io::ErrorKind::WouldBlock,
                    "modem busy (another program holds the modem lock)",
                ));
            }
            Err(TryLockError::Error(e)) => return Err(e),
        }
    }
}
