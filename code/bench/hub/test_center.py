"""Local only. No serial ports, radios, or SMS."""

import secrets
import time

import mineloop_hub as hub
import pytest
from control import Center
from health import inspect


@pytest.fixture
def c(tmp_path, monkeypatch):
    hub.failures.clear()
    controller = Center(tmp_path, True, (1, 2))
    monkeypatch.setattr(hub, "center", controller)
    monkeypatch.setattr(hub, "password", secrets.token_bytes(16).hex().encode())
    monkeypatch.setattr(hub, "key", secrets.token_hex(32).encode())
    yield controller
    controller.db.close()


def test_passwordless_practice(c):
    client = hub.app.test_client()
    assert client.get("/state").json["canControl"]
    assert client.get("/history.csv").status_code == 200
    assert client.get("/state", base_url="http://example.org").status_code == 403
    assert client.post("/pit/run", json={}).status_code == 403
    headers = {"X-Control": "local"}
    assert client.post("/pit/run", json={}, headers={**headers, "Origin": "https://example.org"}).status_code == 403
    assert client.post("/pit/run", json={}, headers=headers).status_code == 200


def test_access(c):
    c.practice = False
    app = hub.app.test_client()
    headers = {"X-Control": "local"}
    assert not app.get("/state").json["canControl"]
    for action in ("grade", "pit/run", "reset", "stop", "safe", "ack", "diagnose"):
        assert app.post("/" + action, json={}, headers=headers).status_code == 401
    assert app.get("/history.csv").status_code == 401
    assert app.get("/state", environ_base={"REMOTE_ADDR": "8.8.8.8"}).status_code == 403
    assert (
        app.post(
            "/login", json={"password": hub.password.decode()}, headers=headers
        ).status_code
        == 200
    )
    assert app.get("/state").json["canControl"]
    assert app.post("/pit/run", json={}).status_code == 403
    assert (
        app.post(
            "/pit/run", json={}, headers={**headers, "Origin": "https://example.org"}
        ).status_code
        == 403
    )
    assert app.post("/pit/run", json={}, headers=headers).status_code == 200
    assert app.post("/pit/run", json={}, headers=headers).status_code == 409
    assert app.post("/diagnose", json={}, headers=headers).status_code == 200
    assert b"Operator" in app.get("/history.csv").data
    cookie = app.get_cookie("session")
    app.post("/logout", json={}, headers=headers)
    app.set_cookie("session", cookie.value)
    assert app.get("/history.csv").status_code == 401


@pytest.mark.parametrize(
    "fault",
    ["Uno", "Mega", "Pit", "timeout", "frozen", "estop", "bridge", "expired", "button"],
)
def test_lock_and_recovery(c, fault):
    c.command("grade", {"ntu": "0.5"})
    c.simulate()
    c.command("pit/run", {})
    c.simulate()
    assert c.run and c.outlet == "A"
    if fault in c.seen:
        c.seen[fault] -= 5
    elif fault == "timeout":
        c.started -= c.timeout
    elif fault == "frozen":
        c.uno(f"LINK {c.seq['Uno']} A")
    elif fault == "estop":
        c.mega(10, 42, 1, 0)
    elif fault == "bridge":
        c.mega(10, 8388607, 0, 0)
    elif fault == "button":
        c.pit(c.board, c.boot, 10, 0, 1, 1)
    else:
        c.graded -= 31
    c.guard()
    assert not c.run and c.fault and c.target == "C"
    c.simulate()
    c.command("ack", {})
    with pytest.raises(ValueError):
        c.command("pit/run", {})
    c.command("reset", {})
    assert not c.run and not c.fault and c.target == "C"


@pytest.mark.parametrize("entry", ["A", "inf", "nan", "-5", ""])
def test_invalid(c, entry):
    c.command("pit/run", {})
    with pytest.raises(ValueError):
        c.command("grade", {"ntu": entry})
    assert c.fault and not c.run and c.target == "C"


def test_pit_auth_and_reset(c):
    c.practice = False
    c.trip("Startup lock")
    c.command("reset", {})
    assert c.fault
    c.mega(2, 50, 0, 1)
    assert not c.fault
    app = hub.node.test_client()
    frame = b"ESP32-C6,ab,2,0,0,0"
    c.boot = "ab"
    c.command("pit/run", {})
    assert app.post("/node/pit", data=frame).status_code == 403
    headers = {"X-Signature": hub.sign(frame)}
    assert app.post("/node/pit", data=frame, headers=headers).text == hub.sign(
        frame + b",run"
    )
    assert app.post("/node/pit", data=frame, headers=headers).text == hub.sign(
        frame + b",stop"
    )
    assert c.fault and not c.run


def test_reboot(c):
    c.command("pit/run", {})
    fresh = Center(c.root, False, c.limits, commissioned=True)
    assert fresh.fault and not fresh.run and fresh.target == "C"
    assert fresh.check()
    fresh.db.close()


def test_inventory(c):
    import json

    def parts():
        return {x["name"]: x["status"] for x in inspect(c)}

    assert parts()["Feed pump"] == parts()["Diverter servo"] == "Unknown"
    assert parts()["CRM sync"] == "Unknown"
    path = c.root / "sync.json"
    for stamp, error, status in [
        (0, False, "Offline"),
        (time.time(), True, "Warning"),
        (time.time(), False, "Healthy"),
    ]:
        path.write_text(
            json.dumps(
                {
                    "at": stamp,
                    "last": "test",
                    "pending": 0,
                    "error": error,
                    "live": False,
                    "sms": {},
                }
            )
        )
        assert parts()["CRM sync"] == status
        assert not c.fault


def test_feedback_is_not_assumed(c):
    import json

    path = c.root / "modem.json"
    path.write_text(json.dumps({"at": time.time(), "connected": True, "signal": 18}))
    parts = {x["name"]: x for x in inspect(c)}
    assert parts["GSM modem"]["status"] == "Healthy"
    assert parts["SMS delivery"]["status"] == "Unknown"
    path.write_text(json.dumps({"at": time.time() - 60, "connected": True}))
    assert (
        next(x for x in inspect(c) if x["name"] == "GSM modem")["status"] == "Offline"
    )


def test_no_restart_after_missing_permit(c):
    c.command("pit/run", {})
    c.simulate()
    c.pit(c.board, c.boot, 3, 0, 0, 0)
    assert c.fault and not c.run


def test_level_full(c):
    c.command("pit/run", {})
    c.simulate()
    c.pit(c.board, c.boot, 3, 1, 0, 0)
    assert not c.run
    with pytest.raises(ValueError):
        c.command("pit/run", {})


def test_practice_isolated_from_live_settings(tmp_path, monkeypatch):
    import sys
    import threading

    servers = []
    monkeypatch.setattr(hub, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["hub", "--port", "none", "--mega", "COM99"])
    monkeypatch.setenv("HUB_LAN", "invalid")
    monkeypatch.setenv("MINELOOP_OPERATOR_PASSWORD", secrets.token_hex(16))
    monkeypatch.setattr(hub, "find_port", lambda: pytest.fail("USB discovery"))
    monkeypatch.setattr(hub, "load_limits", lambda: pytest.fail("site limits"))
    monkeypatch.setattr(hub, "center", None)
    monkeypatch.setattr(hub, "password", b"")
    monkeypatch.setattr(hub, "key", b"")

    class Server:
        def __init__(self, host, port, app, **kwargs):
            servers.append(host)

        def serve_forever(self):
            pass

    def start(thread):
        assert thread._target == hub.watch

    monkeypatch.setattr(hub, "make_server", Server)
    monkeypatch.setattr(threading.Thread, "start", start)
    hub.main()
    try:
        assert not hub.password
        assert servers == ["127.0.0.1"]
        state = hub.app.test_client().get("/state").get_json()
        assert state["practice"] and state["link"]
        assert state["mega"]["link"] and state["pit"]["link"]
        assert state["pit"]["cmd"] == "stop"
    finally:
        hub.center.db.close()
