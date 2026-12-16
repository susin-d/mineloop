"""hub.status snapshots and link faults for the CRM's read-only device registry (D-37).

Node links are taken from what the hub itself reports (GET /state on hub step 1).
A link going from ok to lost is written as a `fault` event, and back to ok as
`fault.cleared`, so the CRM shows the same history the operator saw on site.
The firmware field is a short hash of the node's source file in this repository
checkout (which version the board *should* run); boards do not report a version yet.
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

from . import __version__
from .config import REPO_ROOT, AgentConfig, SiteDevices
from .outbox import NewEvent, Outbox

# node kind -> (fault code, node label, what the node does by itself, D-15)
LINK_FAULTS = {
    "station2": ("ST2_LINK_LOST", "station2", "Uno moves outlet to C by its own watchdog"),
    "pit": ("PIT_LINK_LOST", "pit", "pit node stops the pump by its own watchdog"),
    "station1": ("ST1_LINK_LOST", "station1", "Mega alarm on by its own watchdog"),
}
HUB_DOWN = ("HUB_UNREACHABLE", "hub", "nodes go safe by their own watchdogs")


def _source_hash(rel: Optional[str]) -> Optional[str]:
    if not rel:
        return None
    p = REPO_ROOT / rel
    if not p.exists():
        return None
    return "src:" + hashlib.sha256(p.read_bytes()).hexdigest()[:10]


def node_links(devices: SiteDevices, hub_state: Optional[Dict[str, Any]]) -> Dict[str, str]:
    links: Dict[str, str] = {}
    for n in devices.nodes:
        if not n.enabled:
            links[n.node_id] = "disabled"
        elif hub_state is None:
            links[n.node_id] = "unknown"
        elif n.kind == "station1" and "mega" in hub_state:
            links[n.node_id] = "ok" if hub_state["mega"]["link"] else "lost"
        elif n.state_key == "link":
            links[n.node_id] = "ok" if hub_state.get("link") else "lost"
        elif n.state_key == "pit.link":
            links[n.node_id] = "ok" if (hub_state.get("pit") or {}).get("link") else "lost"
        else:
            links[n.node_id] = "unknown"  # not reported by this hub version
    return links


def link_fault_events(outbox: Outbox, devices: SiteDevices,
                      hub_state: Optional[Dict[str, Any]]) -> List[NewEvent]:
    """Compare with the last saved links; return fault / fault.cleared events."""
    prev: Dict[str, str] = outbox.get_json("links.last", {}) or {}
    now = node_links(devices, hub_state)
    now["__hub__"] = "lost" if hub_state is None else "ok"
    events: List[NewEvent] = []
    kinds = {n.node_id: n.kind for n in devices.nodes}
    for node_id, link in now.items():
        before = prev.get(node_id, "unknown")
        if node_id == "__hub__":
            code, label, response = HUB_DOWN
        elif kinds.get(node_id) in LINK_FAULTS:
            code, label, response = LINK_FAULTS[kinds[node_id]]
            if node_id != label:
                code = f"{node_id.upper()}_LINK_LOST"[:40]
        else:
            continue
        if link == "lost" and before != "lost":
            events.append(NewEvent("fault", {"code": code, "node": label, "response": response}))
        elif link == "ok" and before == "lost":
            events.append(NewEvent("fault.cleared", {"code": code, "operator": "auto (link back)"}))
    # "unknown" (hub not answering) says nothing new about a node: keep its last
    # known state, so a fault raised before the hub dropped out is still cleared later.
    saved = {k: (v if v != "unknown" else prev.get(k, "unknown")) for k, v in now.items()}
    outbox.set_meta(**{"links.last": saved})
    return events


def hub_status_event(cfg: AgentConfig, devices: SiteDevices, outbox: Outbox,
                     hub_state: Optional[Dict[str, Any]]) -> NewEvent:
    links = node_links(devices, hub_state)
    nodes = []
    for n in devices.nodes:
        node = {
            "node_id": n.node_id,
            "kind": n.kind,
            "link": links[n.node_id],
            "firmware": _source_hash(n.firmware),
        }
        if n.board:
            node["board"] = n.board[:40]
        if n.kind == "pit" and (hub_state or {}).get("pit", {}).get("board"):
            node["board"] = hub_state["pit"]["board"][:40]
        nodes.append(node)
    data = {
        "agent_version": __version__,
        "hub_version": _source_hash("code/bench/hub/mineloop_hub.py"),
        "mode": cfg.mode,
        "outbox_pending": outbox.stats()["pending"],
        "sms_live": cfg.sms_live,
        "nodes": nodes,
    }
    if hub_state and "components" in hub_state:
        data.update(components=hub_state["components"], practice=hub_state.get("practice", False))
    return NewEvent("hub.status", data)
