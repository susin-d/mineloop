from __future__ import annotations

import sys
from pathlib import Path

import pytest

IOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(IOT_DIR))

from hub_agent.config import AgentConfig  # noqa: E402
from hub_agent.outbox import Outbox  # noqa: E402


@pytest.fixture
def outbox(tmp_path: Path) -> Outbox:
    ob = Outbox(tmp_path / "outbox.db", assume_clock_synced=True)
    yield ob
    ob.close()


@pytest.fixture
def cfg(tmp_path: Path) -> AgentConfig:
    return AgentConfig.load(
        env_file=tmp_path / "none.env",
        environ={
            "MINELOOP_CRM_URL": "http://127.0.0.1:9",
            "MINELOOP_EDGE_DEVICE_KEY": "ml_edge_test",
            "MINELOOP_SITE_ID": "TN01",
            "MINELOOP_HUB_ID": "laptop-bench",
            "MINELOOP_ALLOW_HTTP": "true",
            "MINELOOP_OUTBOX_DB": str(tmp_path / "outbox.db"),
            "MINELOOP_HUB_URL": "http://127.0.0.1:9",
            "MINELOOP_HUB_LOG_DIR": str(tmp_path / "hub"),
            "MINELOOP_ASSUME_CLOCK_SYNCED": "true",
        },
    )
