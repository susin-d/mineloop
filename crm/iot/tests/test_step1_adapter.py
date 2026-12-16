from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path

from hub_agent import status, step1_adapter
from hub_agent.config import CONFIG_DIR, SiteDevices
from hub_agent.outbox import Outbox

GRADING_HEAD = "no,date,time,batch,entered,jar,uno_confirmed,mode\n"
PIT_HEAD = "date,time,event,level,pump\n"


def _ts(minutes_ago: float) -> tuple[str, str]:
    t = datetime.now() - timedelta(minutes=minutes_ago)
    return t.strftime("%Y-%m-%d"), t.strftime("%H:%M:%S")


def _types(ob: Outbox) -> list[str]:
    return [e.type for e in ob.unsent(1000)]


def test_grading_log_becomes_water_graded(outbox: Outbox, tmp_path: Path) -> None:
    d, t = _ts(10)
    log = tmp_path / "grading_log.csv"
    log.write_text(GRADING_HEAD
                   + f"1,{d},{t},BT-TN01-261211-01,3.5,A,sent,manual (lab nephelometer)\n"
                   + f"2,{d},{t},jar test 2,x,C,sent,manual (lab nephelometer)\n"
                   + f"3,{d},{t},,C (safe button),C,sent,manual (lab nephelometer)\n")
    state = {"rows": [{"date": d, "time": t, "entered": "3.5", "jar": "A", "confirmed": True}]}
    step1_adapter.poll(outbox, tmp_path, state)
    evs = outbox.unsent()
    assert [e.type for e in evs] == ["water.graded"] * 3
    a, x, safe = (e.data for e in evs)
    assert evs[0].batch_id == "BT-TN01-261211-01" and a["ntu"] == 3.5
    assert a["outlet_confirmed"] is True and a["source"] == "manual"
    assert evs[1].batch_id is None and x["batch_label"] == "jar test 2" and x["ntu"] is None
    assert safe["grade"] == "C" and safe["outlet_confirmed"] is False

    # Polling again adds nothing; new lines are picked up; a half line waits.
    step1_adapter.poll(outbox, tmp_path, state)
    assert outbox.max_seq() == 3
    with log.open("a") as f:
        f.write(f"4,{d},{t},,7,B,sent,manual\n5,{d},{t},,9")
    step1_adapter.poll(outbox, tmp_path, state)
    assert outbox.max_seq() == 4
    with log.open("a") as f:
        f.write(",C,sent,manual\n")
    step1_adapter.poll(outbox, tmp_path, state)
    assert outbox.max_seq() == 5


def test_fresh_unconfirmed_row_waits_for_the_uno(outbox: Outbox, tmp_path: Path) -> None:
    d, t = _ts(0)
    (tmp_path / "grading_log.csv").write_text(GRADING_HEAD + f"1,{d},{t},,2,A,sent,manual\n")
    step1_adapter.poll(outbox, tmp_path, {"rows": []})
    assert outbox.max_seq() == 0  # waiting up to a few seconds for OUTLET A
    step1_adapter.poll(outbox, tmp_path, {"rows": [
        {"date": d, "time": t, "entered": "2", "jar": "A", "confirmed": True}]})
    assert outbox.unsent()[0].data["outlet_confirmed"] is True


def test_replaced_log_file_is_read_from_the_start(outbox: Outbox, tmp_path: Path) -> None:
    d, t = _ts(5)
    log = tmp_path / "grading_log.csv"
    log.write_text(GRADING_HEAD + f"1,{d},{t},,1,A,sent,m\n2,{d},{t},,1,A,sent,m\n")
    step1_adapter.poll(outbox, tmp_path, None)
    log.unlink()
    log.write_text(GRADING_HEAD + f"1,{d},{t},,8,B,sent,m\n")
    step1_adapter.poll(outbox, tmp_path, None)
    assert [e.data["grade"] for e in outbox.unsent()] == ["A", "A", "B"]


def test_pit_log_pump_and_fill_timeout(outbox: Outbox, tmp_path: Path) -> None:
    rows = []
    for i, ev in enumerate(["run", "stop: level probe reached the line.", "run",
                            "stop: FILL TIMEOUT - level not reached in 180 s. Check for a blockage.",
                            "run", "stop: operator pressed Stop."]):
        d, t = _ts(30 - i)
        rows.append(f"{d},{t},{ev},ok,off\n")
    (tmp_path / "pit_log.csv").write_text(PIT_HEAD + "".join(rows))
    step1_adapter.poll(outbox, tmp_path, None)
    evs = outbox.unsent()
    assert [(e.type, e.data.get("reason") or e.data.get("code")) for e in evs] == [
        ("pump.changed", "operator"),
        ("pump.changed", "level_full"),
        ("pump.changed", "operator"),
        ("pump.changed", "fill_timeout"),
        ("fault", "FILL_TIMEOUT"),
        ("fault.cleared", "FILL_TIMEOUT"),
        ("pump.changed", "operator"),
        ("pump.changed", "operator"),
    ]


def test_link_faults_follow_hub_state(outbox: Outbox) -> None:
    devices = SiteDevices.load(CONFIG_DIR / "site_devices.example.json")
    ok = {"link": True, "pit": {"link": True}}
    assert status.link_fault_events(outbox, devices, ok) == []
    lost = status.link_fault_events(outbox, devices, {"link": False, "pit": {"link": True}})
    assert [(e.type, e.data["code"]) for e in lost] == [("fault", "ST2_LINK_LOST")]
    assert status.link_fault_events(outbox, devices, {"link": False, "pit": {"link": True}}) == []
    down = status.link_fault_events(outbox, devices, None)
    assert [(e.type, e.data["code"]) for e in down] == [("fault", "HUB_UNREACHABLE")]
    back = status.link_fault_events(outbox, devices, ok)
    assert sorted((e.type, e.data["code"]) for e in back) == [
        ("fault.cleared", "HUB_UNREACHABLE"), ("fault.cleared", "ST2_LINK_LOST")]


def test_hub_status_event_matches_contract(outbox: Outbox, cfg) -> None:
    devices = SiteDevices.load(CONFIG_DIR / "site_devices.example.json")
    ev = status.hub_status_event(cfg, devices, outbox, {"link": True, "pit": {"link": False}})
    outbox.append_many([ev])  # raises if it breaks the contract
    nodes = {n["node_id"]: n for n in ev.data["nodes"]}
    assert nodes["st2"]["link"] == "ok" and nodes["pit"]["link"] == "lost"
    assert nodes["st1"]["link"] == "unknown"
    assert status.node_links(devices, {"mega": {"link": True}})["st1"] == "ok"
    assert nodes["pit"]["firmware"].startswith("src:")
