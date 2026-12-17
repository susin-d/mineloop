"""CRM SMS jobs -> the hub's GSM modem (D-27, D-34, System Design 10.5).

Safety and privacy rules:
- Dry run is the default (MINELOOP_SMS_LIVE=false): jobs are only looked at, never
  taken, and nothing is sent. Live sending needs the user's explicit go-ahead
  (AGENTS.md) and MINELOOP_SMS_LIVE=true in hub.env.
- A job ID the ledger already knows is never sent twice; its stored result is
  reported again instead. A send whose outcome is uncertain (modem timed out after
  the text went out) is not retried; it is reported as failed with that reason.
- Phone numbers are not written to disk or to the log: `mineloop-sms` (code/gsm)
  masks them, its output is captured, and only a masked summary is logged.
- One modem user at a time, via a lock file shared with other hub programs
  (`mineloop-sms` takes it itself).
"""

from __future__ import annotations

import contextlib
import importlib.util
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .config import REPO_ROOT, AgentConfig
from .crm_client import CrmClient
from .outbox import Outbox

SMS_EXE = "mineloop-sms.exe" if os.name == "nt" else "mineloop-sms"
MODEM_LOCK = Path(os.environ.get("MINELOOP_MODEM_LOCK")
                  or Path(tempfile.gettempdir()) / "mineloop-modem.lock")

# sender(to, text) -> ("sent" | "failed" | "uncertain", detail)
Sender = Callable[[str, str], Tuple[str, str]]


def mask(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return ("+" if phone.startswith("+") else "") + "*" * max(len(digits) - 4, 0) + digits[-4:]


if os.name == "nt":
    import msvcrt

    def _try_lock(fh) -> None:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)

    def _unlock(fh) -> None:
        fh.seek(0)
        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _try_lock(fh) -> None:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(fh) -> None:
        fcntl.flock(fh, fcntl.LOCK_UN)


@contextlib.contextmanager
def modem_lock(timeout_s: float = 120.0):
    MODEM_LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEM_LOCK, "w") as fh:
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                _try_lock(fh)
                break
            except (BlockingIOError, PermissionError) as exc:  # PermissionError: Windows
                if time.monotonic() > deadline:
                    raise TimeoutError("modem busy (another program holds the modem lock)") from exc
                time.sleep(0.5)
        try:
            yield
        finally:
            _unlock(fh)


def sms_binary() -> Optional[Path]:
    """The Rust `mineloop-sms` tool (code/gsm): MINELOOP_SMS_BIN, else a cargo build."""
    given = os.environ.get("MINELOOP_SMS_BIN")
    if given:
        return Path(given)
    for profile in ("release", "debug"):
        path = REPO_ROOT / "code" / "target" / profile / SMS_EXE
        if path.is_file():
            return path
    return None


def _last_error(output: str) -> str:
    """The tool's final ERROR line, without its timestamp."""
    lines = [ln for ln in output.splitlines() if "ERROR:" in ln]
    return lines[-1].split("ERROR:", 1)[1].strip() if lines else output.strip()[-300:]


def modem_sender(cfg: AgentConfig) -> Sender:
    """Send with `mineloop-sms send` (pre-flight AT checks, GSM 03.38). The tool takes
    the shared modem lock itself and masks numbers in its own log."""
    binary = sms_binary()
    if binary is None:
        raise RuntimeError("mineloop-sms not built: run `cargo build --release -p mineloop-gsm` in code/")

    def send(to: str, text: str) -> Tuple[str, str]:
        cmd = [str(binary), "--port", cfg.sms_port, "--baud", str(cfg.sms_baud),
               "send", "--to", to, "--message", text, "--timeout", str(cfg.sms_timeout_s)]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, check=False,
                                 timeout=cfg.sms_timeout_s + 180)
        except subprocess.TimeoutExpired:
            return "uncertain", "mineloop-sms did not finish; outcome uncertain - check the modem"
        except OSError as exc:
            return "failed", f"cannot run mineloop-sms: {exc}"
        detail = _last_error(res.stdout + res.stderr).replace(to, mask(to))
        if res.returncode == 0:
            return "sent", "modem accepted (+CMGS OK)"
        if res.returncode == 3:  # not GSM 03.38, too long, bad number
            return "failed", f"message rejected before sending: {detail}"
        if res.returncode == 4:
            return "uncertain", detail
        if res.returncode == 5:
            return "failed", "modem busy (another program holds the modem lock)"
        return "failed", detail

    return send


def process_jobs(cfg: AgentConfig, outbox: Outbox, client: CrmClient,
                 sender: Optional[Sender] = None, log: Callable[[str], None] = print
                 ) -> Dict[str, Any]:
    """One pass over the CRM's SMS job list. Raises crm_client.Offline/Refused."""
    if not cfg.sms_live:
        jobs = client.sms_jobs(claim=False, limit=3)
        for j in jobs:
            log(f"[sms dry-run] would send job {j['id']} to {mask(j['to'])}: "
                f"{len(j['text'])} chars ({j['category']}). Not sent: MINELOOP_SMS_LIVE=false.")
        return {"mode": "dry-run", "seen": len(jobs), "sent": 0}

    jobs: List[Dict[str, Any]] = client.sms_jobs(claim=True, limit=3)
    sent = failed = repeated = 0
    send = sender or modem_sender(cfg)
    for j in jobs:
        known = outbox.sms_ledger(j["id"])
        if known is not None:
            # Already handled (our sms.status may still be waiting in the outbox).
            detail = known["detail"] or ""
            if known["status"] == "uncertain":
                detail = "outcome uncertain on an earlier try; not resent - check the modem log"
            outbox.record_sms(j["id"], known["status"], detail)
            repeated += 1
            continue
        status, detail = send(j["to"], j["text"])
        outbox.record_sms(j["id"], status, detail)
        log(f"[sms] job {j['id']} to {mask(j['to'])}: {status} ({detail})")
        if status == "sent":
            sent += 1
        else:
            failed += 1
    return {"mode": "live", "seen": len(jobs), "sent": sent, "failed": failed, "repeated": repeated}


def python_has_pyserial() -> bool:
    return importlib.util.find_spec("serial") is not None


def modem_port_present(port: str) -> bool:
    """COM ports are not files on Windows, so ask pyserial there."""
    if os.path.exists(port):
        return True
    if not python_has_pyserial():
        return False
    from serial.tools import list_ports

    return port.upper() in {p.device.upper() for p in list_ports.comports()}

