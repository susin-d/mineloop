"""The hub on a laptop (D-53): picking the Uno's port, modem lock and clock check."""

from __future__ import annotations

import importlib.util
from types import SimpleNamespace

import pytest
from hub_agent import clock, sms
from hub_agent.config import REPO_ROOT

pytest.importorskip("flask")


@pytest.fixture(scope="module")
def hub():
    spec = importlib.util.spec_from_file_location(
        "mineloop_hub", REPO_ROOT / "code" / "bench" / "hub" / "mineloop_hub.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def port(device: str, vid=None, pid=None):
    return SimpleNamespace(device=device, vid=vid, pid=pid, description=device)


UNO = port("COM5", 0x2341, 0x0043)
MEGA = port("COM6", 0x2341, 0x0042)
CH340_A = port("COM7", 0x1A86, 0x7523)  # clone board or USB-serial adapter: same chip
CH340_B = port("COM8", 0x1A86, 0x7523)
BUILT_IN = port("COM1")


def test_uno_is_found_among_the_other_usb_devices(hub) -> None:
    assert hub.pick_uno([BUILT_IN, MEGA, CH340_A, UNO]) == "COM5"
    # D-58: a clone board shares its chip with USB-serial adapters, so it stays unassigned.
    assert hub.pick_uno([BUILT_IN, CH340_A]) is None
    assert hub.pick_uno([MEGA, CH340_A]) is None


def test_hub_waits_rather_than_opening_the_wrong_device(hub) -> None:
    assert hub.pick_uno([]) is None
    assert hub.pick_uno([BUILT_IN, MEGA]) is None


def test_hub_refuses_to_guess(hub) -> None:
    with pytest.raises(SystemExit, match="--port"):
        hub.pick_uno([UNO, port("COM9", 0x2341, 0x0043)])


def test_modem_lock_allows_one_user_at_a_time(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(sms, "MODEM_LOCK", tmp_path / "modem.lock")
    with sms.modem_lock():
        with pytest.raises(TimeoutError):
            with sms.modem_lock(timeout_s=0.1):
                pass
    with sms.modem_lock(timeout_s=0.1):  # released again
        pass


W32TM = "Leap Indicator: {leap}\nStratum: 4\nSource: {source}\nPoll Interval: 10 (1024s)\n"


@pytest.mark.parametrize("text, synced", [
    (W32TM.format(leap="0(no warning)", source="time.windows.com,0x9 "), True),
    (W32TM.format(leap="3(not synchronized)", source="Local CMOS Clock"), False),
    (W32TM.format(leap="0(no warning)", source="Local CMOS Clock"), False),
    (W32TM.format(leap="0(no warning)", source="Free-running System Clock"), False),
    ("", False),  # service not running, or not Windows
])
def test_windows_clock_check(monkeypatch, text: str, synced: bool) -> None:
    monkeypatch.setattr(clock, "_run", lambda cmd: text)
    assert clock._windows_synced() is synced
