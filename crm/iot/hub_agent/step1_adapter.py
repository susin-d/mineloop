"""Feeds today's hub (code/bench/hub/mineloop_hub.py, step 1) into the outbox.

Hub step 1 keeps its own CSV logs and does not know about the CRM. This adapter
reads only what the hub already writes, so the hub's safety logic is untouched and
the agent can stop or crash without affecting the bench:

  grading_log.csv  -> water.graded   (manual grading, D-24)
  pit_log.csv      -> pump.changed, and fault / fault.cleared for FILL_TIMEOUT
  GET /state       -> outlet confirmations, and link faults (see status.py)

Each log keeps a cursor (file identity + byte offset) that is saved in the same
outbox transaction as the events it produced. When hub step 2 writes events to the
outbox itself, set MINELOOP_STEP1_ADAPTER=false.
"""

from __future__ import annotations

import csv
import json
import os
import re
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .outbox import NewEvent, Outbox

BATCH_RE = re.compile(r"^BT-[A-Z0-9]{2,12}-[0-9]{6}-[0-9]{2,3}$")
CONFIRM_WAIT_S = 5.0  # how long to wait for the Uno's OUTLET reply before giving up


def fetch_hub_state(hub_url: str, timeout_s: float = 2.0) -> Optional[Dict[str, Any]]:
    try:
        with urllib.request.urlopen(hub_url + "/state", timeout=timeout_s) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 - hub not running is a normal state here
        return None


def _local_iso(date: str, clock_time: str) -> str:
    # The hub writes the laptop's local wall-clock time without an offset.
    dt = datetime.strptime(f"{date} {clock_time}", "%Y-%m-%d %H:%M:%S")
    return dt.astimezone().isoformat(timespec="seconds")


def _age_s(iso: str) -> float:
    return time.time() - datetime.fromisoformat(iso).timestamp()


class _Tail:
    """Reads complete new lines of a CSV log from a saved position."""

    def __init__(self, path: Path, cursor: Optional[Dict[str, Any]]) -> None:
        self.path = path
        self.cursor = cursor or {}

    def lines(self) -> List[Tuple[Dict[str, Any], List[str], Dict[str, Any]]]:
        """[(row_dict, raw_row, cursor_after_this_line)]; header handled."""
        if not self.path.exists():
            return []
        st = os.stat(self.path)
        ident = f"{st.st_dev}:{st.st_ino}"
        offset = int(self.cursor.get("offset", 0))
        header = self.cursor.get("header")
        if self.cursor.get("file") != ident or st.st_size < offset:
            offset, header = 0, None  # new or replaced file: read from the start
        out = []
        with open(self.path, encoding="utf-8", newline="") as f:
            f.seek(offset)
            while True:
                line = f.readline()
                if not line or not line.endswith("\n"):
                    break  # stop at a half-written line; it is read next time
                offset = f.tell()
                raw = next(csv.reader([line]), [])
                cur = {"file": ident, "offset": offset, "header": header}
                if header is None:
                    header = raw
                    cur["header"] = header
                    out.append(({}, [], cur))  # header line: only moves the cursor
                    continue
                out.append((dict(zip(header, raw)), raw, cur))
        return out


def _grading_event(row: Dict[str, str], state_rows: List[Dict[str, Any]]
                   ) -> Tuple[Optional[NewEvent], bool]:
    """Returns (event, ready). ready=False means wait for the outlet confirmation."""
    jar = (row.get("jar") or "").strip().upper()
    if jar not in ("A", "B", "C"):
        return None, True
    when = _local_iso(row["date"], row["time"])
    entered = (row.get("entered") or "").strip()
    try:
        ntu: Optional[float] = float(entered)
        if ntu < 0:
            ntu = None
    except ValueError:
        ntu = None

    confirmed = False
    for r in reversed(state_rows):
        if (r.get("date"), r.get("time"), str(r.get("entered")), r.get("jar")) == (
                row["date"], row["time"], entered, jar):
            confirmed = bool(r.get("confirmed"))
            break
    if not confirmed and _age_s(when) < CONFIRM_WAIT_S:
        return None, False

    label = (row.get("batch") or "").strip()
    data: Dict[str, Any] = {
        "grade": jar,
        "source": "manual",
        "ntu": ntu,
        "over_range": False,
        "outlet_confirmed": confirmed,
        "entered": entered[:20],
        "mode_label": (row.get("mode") or "")[:60],
    }
    if label and not BATCH_RE.match(label):
        data["batch_label"] = label[:40]  # free text typed on the dashboard
    return NewEvent("water.graded", data, label if BATCH_RE.match(label) else None, when), True


_STOP_REASONS = (
    ("level probe", "level_full"),
    ("operator", "operator"),
    ("fill timeout", "fill_timeout"),
)


def _pit_events(row: Dict[str, str], open_faults: Dict[str, bool]) -> List[NewEvent]:
    when = _local_iso(row["date"], row["time"])
    event = (row.get("event") or "").strip()
    out: List[NewEvent] = []
    if event == "run":
        if open_faults.pop("FILL_TIMEOUT", False):
            out.append(NewEvent("fault.cleared",
                                {"code": "FILL_TIMEOUT", "operator": "operator (pump restarted)"},
                                None, when))
        out.append(NewEvent("pump.changed", {"state": "run", "reason": "operator"}, None, when))
    elif event.startswith("stop"):
        text = event.partition(":")[2].strip().lower()
        reason = next((r for key, r in _STOP_REASONS if key in text), text[:80] or "unknown")
        out.append(NewEvent("pump.changed", {"state": "stop", "reason": reason}, None, when))
        if reason == "fill_timeout":
            open_faults["FILL_TIMEOUT"] = True
            out.append(NewEvent("fault", {"code": "FILL_TIMEOUT", "node": "pit",
                                          "response": "pump stopped by hub; operator restart"},
                                None, when))
    return out


def poll(outbox: Outbox, log_dir: Path, hub_state: Optional[Dict[str, Any]]) -> Dict[str, int]:
    """Read new log lines once. Returns counts of events appended."""
    counts = {"water.graded": 0, "pit": 0}
    state_rows = (hub_state or {}).get("rows", []) or []

    tail = _Tail(log_dir / "grading_log.csv", outbox.get_json("cursor.grading_log"))
    for row, _raw, cur in tail.lines():
        if not row:
            outbox.set_meta(**{"cursor.grading_log": cur})
            continue
        try:
            ev, ready = _grading_event(row, state_rows)
        except (KeyError, ValueError):
            ev, ready = None, True  # malformed line: skip it, keep going
        if not ready:
            break
        outbox.append_many([ev] if ev else [], meta={"cursor.grading_log": cur})
        counts["water.graded"] += 1 if ev else 0

    open_faults = outbox.get_json("pit.open_faults", {}) or {}
    tail = _Tail(log_dir / "pit_log.csv", outbox.get_json("cursor.pit_log"))
    for row, _raw, cur in tail.lines():
        if not row:
            outbox.set_meta(**{"cursor.pit_log": cur})
            continue
        try:
            evs = _pit_events(row, open_faults)
        except (KeyError, ValueError):
            evs = []
        outbox.append_many(evs, meta={"cursor.pit_log": cur, "pit.open_faults": open_faults})
        counts["pit"] += len(evs)
    return counts
