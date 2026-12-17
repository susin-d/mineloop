"""The hub on a laptop (D-53): SMS through mineloop-sms, modem lock and clock check.
Uno port selection is tested with the Rust hub (code/hub)."""

from __future__ import annotations

import subprocess
from types import SimpleNamespace

import pytest
from hub_agent import clock, sms


def _cfg():
    return SimpleNamespace(sms_port="COM12", sms_baud=9600, sms_timeout_s=60.0)


@pytest.mark.parametrize("code, status", [(0, "sent"), (1, "failed"), (3, "failed"),
                                          (4, "uncertain"), (5, "failed")])
def test_sms_tool_exit_codes(monkeypatch, tmp_path, code: int, status: str) -> None:
    monkeypatch.setenv("MINELOOP_SMS_BIN", str(tmp_path / "mineloop-sms"))
    seen = {}

    def run(cmd, **kwargs):
        seen["cmd"] = cmd
        out = "[t] ERROR: Not registered on the network: +911234560001\n" if code else ""
        return subprocess.CompletedProcess(cmd, code, stdout=out, stderr="")

    monkeypatch.setattr(sms.subprocess, "run", run)
    result, detail = sms.modem_sender(_cfg())("+911234560001", "Pump stopped")
    assert result == status
    assert seen["cmd"][1:6] == ["--port", "COM12", "--baud", "9600", "send"]
    assert "1234560001" not in detail  # number masked in what the agent logs and reports
    if code == 3:
        assert detail.startswith("message rejected before sending")


def test_sms_tool_missing(monkeypatch) -> None:
    monkeypatch.delenv("MINELOOP_SMS_BIN", raising=False)
    monkeypatch.setattr(sms, "REPO_ROOT", sms.Path("/nonexistent"))
    with pytest.raises(RuntimeError, match="cargo build"):
        sms.modem_sender(_cfg())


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
