from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from hub_agent import contract
from hub_agent.config import AgentConfig, SiteDevices
from hub_agent.outbox import ContractError, NewEvent, Outbox

B = "BT-TN01-261211-01"


# ------------------------------------------------------------------ contract


def test_validator_accepts_good_events() -> None:
    assert contract.validate("water.credited", {"grade": "A", "litres": 0.5}, B) == []
    assert contract.validate("fault", {"code": "PIT_LINK_LOST", "node": "pit",
                                       "response": "pump off"}, None) == []
    assert contract.validate("hub.status", {"agent_version": "1", "nodes": [
        {"node_id": "pit", "kind": "pit", "link": "ok"}]}, None) == []


@pytest.mark.parametrize("etype,data,batch,needle", [
    ("water.credited", {"grade": "D", "litres": 1}, B, "grade"),
    ("water.credited", {"grade": "A", "litres": -1}, B, "below"),
    ("water.credited", {"grade": "A", "litres": 1}, None, "needs a batch"),
    ("water.credited", {"grade": "A", "litres": True}, B, "expected number"),
    ("fault", {"code": "lower case", "node": "x", "response": "y"}, None, "does not match"),
    ("batch.started", {"operator": "op"}, "BATCH-1", "batch_id"),
    ("hub.status", {"agent_version": "1", "nodes": [{"node_id": "x", "kind": "toaster",
                                                      "link": "ok"}]}, None, "nodes[0].kind"),
    ("no.such", {}, None, "not in contract"),
])
def test_validator_rejects_bad_events(etype, data, batch, needle) -> None:
    errors = contract.validate(etype, data, batch)
    assert errors and any(needle in e for e in errors), errors


# -------------------------------------------------------------------- outbox


def test_seq_is_gap_free_across_two_writers(tmp_path: Path) -> None:
    # The hub program and the agent may both append to the same file.
    a = Outbox(tmp_path / "o.db", assume_clock_synced=True)
    b = Outbox(tmp_path / "o.db", assume_clock_synced=True)
    seqs = []
    for i in range(20):
        w = a if i % 2 else b
        seqs.append(w.append("weight.sample", {"grams": i}))
    assert seqs == list(range(1, 21))
    assert a.stream_id == b.stream_id


def test_invalid_event_is_never_appended(outbox: Outbox) -> None:
    with pytest.raises(ContractError):
        outbox.append("water.credited", {"grade": "A"}, B)
    assert outbox.max_seq() == 0


def test_events_are_append_only(outbox: Outbox) -> None:
    outbox.append("weight.sample", {"grams": 1})
    with pytest.raises(sqlite3.IntegrityError):
        outbox.conn.execute("UPDATE events SET data='{}' WHERE seq=1")
    with pytest.raises(sqlite3.IntegrityError):
        outbox.conn.execute("DELETE FROM events")


def test_set_acked_moves_both_ways(outbox: Outbox) -> None:
    for i in range(5):
        outbox.append("weight.sample", {"grams": i})
    outbox.set_acked(3)
    assert outbox.acked_seq() == 3 and [e.seq for e in outbox.unsent()] == [4, 5]
    outbox.set_acked(1)  # CRM restored from a backup: resend from 2
    assert outbox.acked_seq() == 1 and [e.seq for e in outbox.unsent()] == [2, 3, 4, 5]
    outbox.set_acked(5)
    assert outbox.unsent() == [] and outbox.acked_seq() == 5


def test_envelope_takes_names_at_send_time(outbox: Outbox) -> None:
    outbox.append("batch.started", {"operator": "op"}, B)
    env = outbox.unsent()[0].envelope(outbox.stream_id, "TN01", "laptop-bench")
    assert set(env) == set(contract.contract()["properties"])
    assert env["site_id"] == "TN01" and env["clock_synced"] is True
    assert env["time"][-6] in "+-"  # offset present


def test_meta_is_saved_with_events_atomically(outbox: Outbox) -> None:
    with pytest.raises(ContractError):
        outbox.append_many([NewEvent("weight.sample", {"grams": 1}),
                            NewEvent("weight.sample", {})], meta={"cursor.x": {"offset": 9}})
    assert outbox.max_seq() == 0 and outbox.get_json("cursor.x") is None


def test_sms_ledger_has_no_phone_numbers(outbox: Outbox, tmp_path: Path) -> None:
    job = "6f1c1d7e-2a8b-4c1e-9a55-0d1f0e8b7a11"
    outbox.record_sms(job, "sent", "modem accepted")
    assert outbox.sms_ledger(job)["status"] == "sent"
    ev = outbox.unsent()[-1]
    assert ev.type == "sms.status" and ev.data["status"] == "sent"
    outbox.close()
    raw = (tmp_path / "outbox.db").read_bytes()
    assert b"+91" not in raw


# --------------------------------------------------------------------- config


def test_config_problems_catch_common_mistakes(tmp_path: Path) -> None:
    cfg = AgentConfig.load(tmp_path / "x.env", environ={
        "MINELOOP_CRM_URL": "http://crm.example.org", "MINELOOP_EDGE_DEVICE_KEY": "abc",
        "MINELOOP_SITE_ID": "Quarry Alpha", "MINELOOP_HUB_ID": "laptop 1"})
    text = " ".join(cfg.problems())
    for needle in ("https://", "ml_edge_", "MINELOOP_SITE_ID", "MINELOOP_HUB_ID"):
        assert needle in text


def test_env_file_parsing(tmp_path: Path) -> None:
    f = tmp_path / "hub.env"
    f.write_text("# c\nMINELOOP_SITE_ID='TN01'\nMINELOOP_HUB_ID=laptop-bench\nMINELOOP_SMS_LIVE=yes\n")
    cfg = AgentConfig.load(f, environ={"MINELOOP_HUB_ID": "override"})
    assert cfg.site_id == "TN01" and cfg.hub_id == "override" and cfg.sms_live is True


def test_example_device_map_is_valid(cfg: AgentConfig) -> None:
    from hub_agent.config import CONFIG_DIR

    devices = SiteDevices.load(CONFIG_DIR / "site_devices.example.json")
    probs = devices.problems(cfg)
    # Only expected complaints: example file in use, and the gitignored local configs.
    assert all("example" in p or "local config" in p or "!=" in p for p in probs), probs
    assert {n.kind for n in devices.nodes} <= {"pit", "station1", "station2", "modem", "backup"}
