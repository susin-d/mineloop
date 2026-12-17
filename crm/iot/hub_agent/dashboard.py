"""Read-only copy of the laptop dashboard for the CRM Site hubs page (D-85).

Contract: crm/iot/contract/hub_dashboard.schema.json. Only fields the local
dashboard displays are copied, each list is capped, and grade limits, login and
control state are never included. The CRM keeps the latest copy only (D-27).
"""

from __future__ import annotations

import json
import urllib.request
from typing import Any, Dict, List, Optional

MAX_BYTES = 60_000
STATUSES = {"Healthy", "Warning", "Offline", "Fault", "Unknown"}


def _text(value: Any, limit: int) -> str:
    return "" if value is None else str(value)[:limit]


def _get(hub_url: str, path: str, timeout_s: float = 2.0) -> Any:
    req = urllib.request.Request(hub_url + path, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001 - a page the hub refuses is simply left out
        return None


def _pick(obj: Any, keys: List[str]) -> Optional[Dict[str, Any]]:
    if not isinstance(obj, dict):
        return None
    return {k: obj.get(k) for k in keys if k in obj}


def build_snapshot(state: Dict[str, Any], signals: Any = None, builds: Any = None) -> Dict[str, Any]:
    components = [
        {
            "station": _text(c.get("station"), 16) or None,
            "name": _text(c.get("name"), 48),
            "status": c.get("status") if c.get("status") in STATUSES else "Unknown",
            "detail": _text(c.get("detail"), 160),
            "at": c.get("at") if isinstance(c.get("at"), (int, float)) else None,
        }
        for c in (state.get("components") or [])[:64]
        if isinstance(c, dict)
    ]
    ports = [
        {
            "port": _text(p.get("port"), 40),
            "description": _text(p.get("description"), 80),
            "station": _text(p.get("station"), 16) or None,
            "status": _text(p.get("status"), 40),
        }
        for p in (state.get("ports") or [])[:16]
        if isinstance(p, dict)
    ]
    samples = [
        _pick(s, ["at", "raw", "scale", "CPU", "RAM", "Storage", "Uptime"])
        for s in (state.get("samples") or [])[-60:]
    ]
    rows = [
        _pick(r, ["time", "entered", "jar", "confirmed", "batch"])
        for r in (state.get("rows") or [])[-30:]
    ]
    manual = [_pick(r, ["at", "ntu", "batch"]) for r in (state.get("manualNtu") or [])[-30:]]
    snap: Dict[str, Any] = {
        "at": state.get("at") or 0,
        "disconnected": bool(state.get("disconnected")),
        "fault": _text(state.get("fault"), 160),
        "ack": bool(state.get("ack")),
        "resetPending": bool(state.get("resetPending")),
        "commissioned": bool(state.get("commissioned")),
        "scanError": _text(state.get("scanError"), 200),
        "target": state.get("target") if isinstance(state.get("target"), str) else None,
        "outlet": state.get("outlet") if isinstance(state.get("outlet"), str) else None,
        "link": bool(state.get("link")),
        "components": components,
        "ports": ports,
        "mega": _pick(state.get("mega"), ["link", "raw", "scale", "estop", "resetEdge"]) or {},
        "pit": _pick(state.get("pit"), ["board", "link", "level", "stop", "pump", "cmd"]) or {},
        "optical": _pick(state.get("optical"), ["adc", "volts", "s1", "s2", "grade"]),
        "reported": state.get("reported") if isinstance(state.get("reported"), dict) else {},
        "frames": state.get("frames") if isinstance(state.get("frames"), dict) else {},
        "samples": [s for s in samples if s],
        "rows": [r for r in rows if r],
        "manualNtu": [r for r in manual if r],
        "events": [e[:3] for e in (state.get("events") or [])[:40] if isinstance(e, list)],
        "signals": [
            [s[0], _text(s[1], 16), _text(s[2], 8), _text(s[3], 160)]
            for s in (signals or [])[:60]
            if isinstance(s, list) and len(s) >= 4
        ],
        "builds": {
            k: _pick(v, ["status", "at", "binary", "reason"])
            for k, v in (builds or {}).items()
            if isinstance(v, dict)
        } if isinstance(builds, dict) else {},
    }
    # Trim the longest histories until the body fits the CRM's limit.
    for key in ("signals", "samples", "events", "rows", "manualNtu"):
        while len(json.dumps(snap, separators=(",", ":"))) > MAX_BYTES and snap[key]:
            snap[key] = snap[key][len(snap[key]) // 2:] if key != "events" and key != "signals" \
                else snap[key][: len(snap[key]) // 2]
    return snap


def fetch_snapshot(hub_url: str, state: Dict[str, Any]) -> Dict[str, Any]:
    return build_snapshot(state, _get(hub_url, "/api/signals"), _get(hub_url, "/api/builds"))
