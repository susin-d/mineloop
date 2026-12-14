"""Hub time: ISO timestamps with offset, NTP sync flag and uptime (System Design 9)."""

from __future__ import annotations

import shutil
import subprocess
import time
from datetime import datetime
from typing import Optional

_cache = {"at": 0.0, "value": False}


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def uptime_s() -> int:
    try:
        with open("/proc/uptime", encoding="ascii") as f:
            return int(float(f.read().split()[0]))
    except OSError:
        return int(time.monotonic())


def clock_synced(assume: Optional[bool] = None) -> bool:
    """True only when the system says NTP has synchronised the clock.

    On the Pi this asks systemd (timedatectl). Without network time the Pi's clock
    restarts from its last saved value, so events are flagged and the CRM can
    correct them later using uptime_s.
    """
    if assume is not None:
        return assume
    if time.monotonic() - _cache["at"] < 60:
        return bool(_cache["value"])
    value = False
    exe = shutil.which("timedatectl")
    if exe:
        try:
            out = subprocess.run([exe, "show", "-p", "NTPSynchronized", "--value"],
                                 capture_output=True, text=True, timeout=3, check=False)
            value = out.stdout.strip().lower() == "yes"
        except (OSError, subprocess.SubprocessError):
            value = False
    _cache.update(at=time.monotonic(), value=value)
    return value
