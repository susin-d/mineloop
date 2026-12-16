"""Hub time: ISO timestamps with offset, NTP sync flag and uptime (System Design 9)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from datetime import datetime
from typing import List, Optional

_cache = {"at": 0.0, "value": False}


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def uptime_s() -> int:
    try:
        with open("/proc/uptime", encoding="ascii") as f:
            return int(float(f.read().split()[0]))
    except OSError:
        return int(time.monotonic())


def _run(cmd: List[str]) -> str:
    """Output of a short system command, or "" if it is missing or fails."""
    exe = shutil.which(cmd[0])
    if not exe:
        return ""
    try:
        out = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, errors="replace",
                             timeout=3, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return out.stdout if out.returncode == 0 else ""


def _systemd_synced() -> bool:
    return _run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"]).strip().lower() == "yes"


def _windows_synced() -> bool:
    # "Leap Indicator: 3(not synchronized)" until the Windows Time service has a source.
    # 0 alone is not enough: a PC that only follows its own clock also reports 0.
    text = _run(["w32tm", "/query", "/status"])
    leap = re.search(r"^Leap Indicator:\s*(\d)", text, re.M)
    source = re.search(r"^Source:\s*(.+?)\s*$", text, re.M)
    if not leap or leap.group(1) == "3" or not source:
        return False
    return not re.search(r"local cmos clock|free-running", source.group(1), re.I)


def clock_synced(assume: Optional[bool] = None) -> bool:
    """True only when the system says NTP has synchronised the clock.

    Linux: systemd's timedatectl. Windows: the Windows Time service (w32tm). Anything
    unclear counts as not synchronised: events are then flagged, and the CRM can
    correct them later using uptime_s.
    """
    if assume is not None:
        return assume
    if time.monotonic() - _cache["at"] < 60:
        return bool(_cache["value"])
    value = _windows_synced() if os.name == "nt" else _systemd_synced()
    _cache.update(at=time.monotonic(), value=value)
    return value
