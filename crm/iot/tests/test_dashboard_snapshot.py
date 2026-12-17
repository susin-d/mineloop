"""D-85: the laptop dashboard copy sent to the CRM is capped and carries no limits."""

import json
from pathlib import Path

from hub_agent.dashboard import MAX_BYTES, build_snapshot

CONTRACT = Path(__file__).resolve().parents[1] / "contract" / "hub_dashboard.schema.json"


def _state():
    return {
        "at": 100.0, "practice": False, "disconnected": True, "canControl": True,
        "limit_a": 5, "limit_b": 50, "inputs": {"x": 1}, "msg": "",
        "components": [{"station": "Uno", "name": "Arduino Uno", "status": "Odd",
                        "detail": "d", "at": None}],
        "ports": [{"port": "COM17", "description": "USB", "station": "Uno",
                   "assignment": "Auto", "gsmCapable": False, "status": "Receiving"}],
        "mega": {"link": True, "raw": 12, "scale": None, "estop": False, "resetEdge": None},
        "pit": {"board": "Pit node", "link": False, "msg": "x"},
        "samples": [{"at": i, "raw": i, "CPU": 1.0} for i in range(200)],
        "manualNtu": [{"at": 1, "ntu": 3.2, "batch": ""}],
        "events": [[1, "a", "b"]] * 100,
    }


def test_snapshot_matches_contract_and_drops_private_fields():
    snap = build_snapshot(_state(), [[1, "Uno", "IN", "OUTLET A"]] * 300,
                          {"uno": {"status": "Passed", "files": {"a": "b"}}})
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    assert set(snap) <= set(contract["properties"])
    assert set(contract["required"]) <= set(snap)
    assert "limit_a" not in snap and "canControl" not in snap and "inputs" not in snap
    assert snap["components"][0]["status"] == "Unknown"
    assert "assignment" not in snap["ports"][0]
    assert len(snap["samples"]) == 60 and snap["samples"][-1]["at"] == 199
    assert len(snap["signals"]) == 60 and len(snap["events"]) == 40
    assert snap["builds"] == {"uno": {"status": "Passed"}}


def test_snapshot_trimmed_to_size():
    state = _state()
    state["components"] = [{"name": "n", "status": "Healthy", "detail": "z" * 160}] * 64
    signals = [[1, "Uno", "IN", "y" * 160]] * 60
    snap = build_snapshot(state, signals)
    assert len(json.dumps(snap, separators=(",", ":"))) <= MAX_BYTES
