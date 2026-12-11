"""CRM SMS jobs -> the hub's GSM modem (D-27, D-34, System Design 10.5).

Safety and privacy rules:
- Dry run is the default (MINELOOP_SMS_LIVE=false): jobs are only looked at, never
  taken, and nothing is sent. Live sending needs the user's explicit go-ahead
  (AGENTS.md) and MINELOOP_SMS_LIVE=true in hub.env.
- A job ID the ledger already knows is never sent twice; its stored result is
  reported again instead. A send whose outcome is uncertain (modem timed out after
  the text went out) is not retried; it is reported as failed with that reason.
- Phone numbers are not written to disk or to the log: the modem tool's own
  printout (which shows the number) is captured and only a masked summary is logged.
- One modem user at a time, via a lock file shared with other hub programs.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .config import REPO_ROOT, AgentConfig
from .crm_client import CrmClient
from .outbox import Outbox

SEND_SMS_PATH = REPO_ROOT / "code" / "send_sms.py"
MODEM_LOCK = Path(os.environ.get("MINELOOP_MODEM_LOCK", "/tmp/mineloop-modem.lock"))

# sender(to, text) -> ("sent" | "failed" | "uncertain", detail)
Sender = Callable[[str, str], Tuple[str, str]]


def mask(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    return ("+" if phone.startswith("+") else "") + "*" * max(len(digits) - 4, 0) + digits[-4:]


@contextlib.contextmanager
def modem_lock(timeout_s: float = 120.0):
    import fcntl
    import time

    MODEM_LOCK.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEM_LOCK, "w") as fh:
        deadline = time.monotonic() + timeout_s
        while True:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError as exc:
                if time.monotonic() > deadline:
                    raise TimeoutError("modem busy (another program holds the modem lock)") from exc
                time.sleep(0.5)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def modem_sender(cfg: AgentConfig) -> Sender:
    """Send through code/send_sms.py's send_sms() (pre-flight AT checks, GSM 03.38)."""
    spec = importlib.util.spec_from_file_location("mineloop_send_sms", SEND_SMS_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {SEND_SMS_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)  # needs pyserial: sudo apt install python3-serial

    def send(to: str, text: str) -> Tuple[str, str]:
        captured = io.StringIO()
        try:
            with modem_lock(), contextlib.redirect_stdout(captured):
                module.send_sms(cfg.sms_port, cfg.sms_baud, to, text, cfg.sms_timeout_s)
            return "sent", "modem accepted (+CMGS OK)"
        except ValueError as exc:  # not GSM 03.38, too long, bad number
            return "failed", f"message rejected before sending: {exc}"
        except RuntimeError as exc:
            msg = str(exc).replace(to, mask(to))
            if "uncertain" in msg.lower():
                return "uncertain", msg
            return "failed", msg
        except TimeoutError as exc:
            return "failed", str(exc)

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

