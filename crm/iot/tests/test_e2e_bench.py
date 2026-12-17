"""End to end on one machine: Rust hub (test simulator) -> agent -> real CRM backend.

Skipped unless the CRM backend (crm/backend, with uvicorn + aiosqlite) is installed and
the Rust hub is built (code/hub). CI runs it in the `laptop-hub` job. Nothing touches real
hardware: the hub runs with --port none --test-simulator and SMS stays in dry-run.
"""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.cookiejar import CookieJar
from pathlib import Path

import pytest

IOT = Path(__file__).resolve().parents[1]
REPO = IOT.parents[1]
BACKEND = REPO / "crm" / "backend"
HUB_EXE = "mineloop-hub.exe" if os.name == "nt" else "mineloop-hub"


def _hub_binary() -> Path | None:
    """The Rust hub (code/hub): MINELOOP_HUB_BIN, else a cargo build."""
    if os.environ.get("MINELOOP_HUB_BIN"):
        return Path(os.environ["MINELOOP_HUB_BIN"])
    for profile in ("debug", "release"):
        path = REPO / "code" / "target" / profile / HUB_EXE
        if path.is_file():
            return path
    return None

pytest.importorskip("uvicorn")
pytest.importorskip("aiosqlite")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait(url: str, timeout: float = 20) -> None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=1)
            return
        except Exception:  # noqa: BLE001
            time.sleep(0.2)
    raise RuntimeError(f"{url} did not come up")


def _call(method: str, url: str, body=None, headers=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode(),
                                 method=method, headers={"Content-Type": "application/json",
                                                         **(headers or {})})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


@pytest.fixture
def crm(tmp_path: Path, monkeypatch):
    db = tmp_path / "crm.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db}")
    monkeypatch.setenv("CRM_AUTH_MODE", "dev")
    sys.path.insert(0, str(BACKEND))
    try:
        from app.core.config import get_settings
    except ImportError:
        pytest.skip("CRM backend not installed (pip install -e crm/backend[dev])")
    get_settings.cache_clear()
    import uvicorn
    from app.main import create_app
    from app.models.entities import Base, Site, SiteMembership, User
    from sqlalchemy.ext.asyncio import create_async_engine

    async def setup() -> None:
        from sqlalchemy.ext.asyncio import async_sessionmaker

        eng = create_async_engine(os.environ["DATABASE_URL"])
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(eng)() as s:
            site = Site(site_code="TN01", name="Bench", district="-", state="-")
            admin = User(email="admin@mineloop.example", full_name="Admin", is_org_admin=True)
            s.add_all([site, admin])
            await s.flush()
            s.add(SiteMembership(site_id=site.id, user_id=admin.id, role="OrgAdmin"))  # D-51
            await s.commit()
        await eng.dispose()

    asyncio.run(setup())
    port = _free_port()
    from app.core.database import get_db
    from sqlalchemy.ext.asyncio import async_sessionmaker
    from sqlalchemy.pool import NullPool

    engine = create_async_engine(os.environ["DATABASE_URL"], poolclass=NullPool)
    factory = async_sessionmaker(engine, expire_on_commit=False, autoflush=False)

    async def test_db():
        async with factory() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_db] = test_db
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port,
                                           log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{port}"
    _wait(url + "/healthz")
    yield url
    server.should_exit = True
    t.join(timeout=5)
    asyncio.run(engine.dispose())
    get_settings.cache_clear()


@pytest.fixture
def hub(tmp_path: Path):
    """The Rust hub with a temporary data folder (its CSV logs land there, not in the repo)."""
    binary = _hub_binary()
    if binary is None:
        pytest.skip("Rust hub not built: run `cargo build -p mineloop-hub` in code/")
    hub_dir = tmp_path / "hub"
    hub_dir.mkdir()
    password = secrets.token_hex(16)
    port = _free_port()
    # Synthetic test-only limits (NOT bench values; real limits stay in local config, D-25).
    env = {**os.environ, "MINELOOP_OPERATOR_PASSWORD": password, "HUB_LAN": "",
           "MINELOOP_GRADE_A_BELOW": "1", "MINELOOP_GRADE_B_UP_TO": "2"}
    proc = subprocess.Popen([str(binary), "--port", "none", "--test-simulator",
                             "--web-port", str(port), "--data-dir", str(hub_dir)], env=env, cwd=hub_dir,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    try:
        _wait(url + "/state")
        opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

        def post(path, payload):
            with opener.open(urllib.request.Request(url + path, json.dumps(payload).encode(),
                             headers={"Content-Type": "application/json", "X-Control": "local"})) as r:
                assert json.load(r)["ok"]

        post("/login", {"password": password})
        yield url, hub_dir / "practice", post
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_bench_grading_reaches_the_crm(crm: str, hub, tmp_path: Path) -> None:
    hub_url, hub_dir, post = hub
    admin = {"X-Dev-User-Email": "admin@mineloop.example"}
    site = _call("GET", crm + "/api/v1/sites", headers=admin)[0]
    key = _call("POST", f"{crm}/api/v1/sites/{site['id']}/edge-devices",
                {"device_name": "laptop-bench"}, admin)["raw_api_key"]

    # Operator grades three readings on the hub dashboard (synthetic values).
    batch = "BT-TN01-261211-01"
    # Spaced like real entries: hub step 1 matches each OUTLET reply only against the
    # newest unconfirmed row, so entries within the same instant stay unconfirmed.
    for ntu in ("0.5", "1.5", "x"):
        post("/grade", {"ntu": ntu, "batch": batch})
        time.sleep(0.6)

    sys.path.insert(0, str(IOT))
    from hub_agent.agent import Agent
    from hub_agent.config import AgentConfig

    cfg = AgentConfig.load(tmp_path / "none.env", environ={
        "MINELOOP_CRM_URL": crm, "MINELOOP_EDGE_DEVICE_KEY": key, "MINELOOP_ALLOW_HTTP": "true",
        "MINELOOP_SITE_ID": "TN01", "MINELOOP_HUB_ID": "laptop-bench",
        "MINELOOP_OUTBOX_DB": str(tmp_path / "outbox.db"), "MINELOOP_HUB_URL": hub_url,
        "MINELOOP_HUB_LOG_DIR": str(hub_dir), "MINELOOP_ASSUME_CLOCK_SYNCED": "true",
    })
    assert cfg.problems() == []
    agent = Agent(cfg, log=lambda m: None)
    res = agent.once()
    assert "offline" not in res and "refused" not in res, res
    assert res["hub"]["water.graded"] == 3
    assert agent.outbox.stats()["pending"] == 0

    # What the CRM now shows.
    hubs = _call("GET", f"{crm}/api/v1/sites/{site['id']}/iot/hubs", headers=admin)
    assert hubs[0]["online"] and hubs[0]["status"]["nodes"]
    assert hubs[0]["status"]["practice"]
    assert "Feed pump" in {c["name"] for c in hubs[0]["status"]["components"]}
    graded = _call("GET", f"{crm}/api/v1/sites/{site['id']}/iot/events?type=water.graded",
                   headers=admin)
    grades = sorted(e["data"]["grade"] for e in graded)
    assert grades == ["A", "B", "C"]
    assert all(e["data"]["outlet_confirmed"] for e in graded)
    assert all(e["projection"] == "applied" for e in graded)
    batches = _call("GET", f"{crm}/api/v1/sites/{site['id']}/batches", headers=admin)
    assert [b["batch_code"] for b in batches] == [batch]

    # A second pass sends nothing new (idempotent end to end).
    agent.once()
    again = _call("GET", f"{crm}/api/v1/sites/{site['id']}/iot/events?type=water.graded",
                  headers=admin)
    assert len(again) == 3
