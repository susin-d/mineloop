"""MineLoop Hub Offline Sync & GSM SMS Outbox Daemon (D-23, D-25).

Runs alongside the hub (code/hub/):
1. Buffers telemetry rows into a local SQLite WAL queue (survives power/network loss).
2. Flushes queued rows in idempotent batches to POST /api/v1/edge/telemetry/sync.
3. Polls GET /api/v1/edge/sms-outbox and dispatches GSM SMS via mineloop-sms (code/gsm)
   ONLY when MINELOOP_CRM_SMS_LIVE=true (defaults to safe dry-run mode).
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sqlite3
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
SMS_EXE = "mineloop-sms.exe" if os.name == "nt" else "mineloop-sms"


def sms_binary() -> Path:
    """The Rust `mineloop-sms` tool: MINELOOP_SMS_BIN, else the cargo release build."""
    given = os.getenv("MINELOOP_SMS_BIN")
    return Path(given) if given else REPO_ROOT / "code" / "target" / "release" / SMS_EXE


@dataclass(frozen=True)
class SyncConfig:
    api_url: str
    device_key: str
    queue_db: Path
    log_dir: Path
    sms_live: bool = False
    batch_size: int = 100
    poll_interval_s: float = 15.0

    @classmethod
    def from_env(cls) -> "SyncConfig":
        return cls(
            api_url=os.getenv("MINELOOP_CRM_API_URL", "http://localhost:8000").rstrip("/"),
            device_key=os.getenv("MINELOOP_EDGE_DEVICE_KEY", ""),
            queue_db=Path(
                os.getenv(
                    "MINELOOP_SYNC_QUEUE_DB",
                    str(Path(__file__).resolve().parent / "queue.db"),
                )
            ),
            log_dir=Path(
                os.getenv(
                    "MINELOOP_SYNC_LOG_DIR",
                    str(REPO_ROOT / "code" / "hub" / "data"),
                )
            ),
            sms_live=os.getenv("MINELOOP_CRM_SMS_LIVE", "false").lower() == "true",
        )


class LocalTelemetryQueue:
    """Durable SQLite WAL queue for offline quarry operation."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(db_path))
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS telemetry_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                idempotency_key TEXT NOT NULL UNIQUE,
                payload_json TEXT NOT NULL,
                synced INTEGER NOT NULL DEFAULT 0,
                created_at REAL NOT NULL
            );
            """
        )
        self.conn.commit()

    def enqueue(self, record: dict[str, Any]) -> bool:
        key = record["idempotency_key"]
        cur = self.conn.execute(
            """
            INSERT OR IGNORE INTO telemetry_queue (idempotency_key, payload_json, synced, created_at)
            VALUES (?, ?, 0, ?)
            """,
            (key, json.dumps(record, separators=(",", ":")), time.time()),
        )
        self.conn.commit()
        return cur.rowcount == 1

    def pending_batch(self, limit: int = 100) -> list[tuple[int, dict[str, Any]]]:
        rows = self.conn.execute(
            """
            SELECT id, payload_json FROM telemetry_queue
            WHERE synced = 0
            ORDER BY id ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [(row_id, json.loads(raw)) for row_id, raw in rows]

    def mark_synced(self, row_ids: list[int]) -> None:
        if not row_ids:
            return
        placeholders = ",".join("?" for _ in row_ids)
        self.conn.execute(
            f"UPDATE telemetry_queue SET synced = 1 WHERE id IN ({placeholders})",
            row_ids,
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()


def csv_row_to_telemetry(row: dict[str, str], source_name: str, line_no: int) -> dict[str, Any]:
    raw_faults = [f.strip() for f in (row.get("faults") or "").split(";") if f.strip()]
    key_seed = f"{source_name}:{line_no}:{row.get('timestamp', '')}:{row.get('batch_id', '')}"
    # "pi-" is a historic prefix; keep it so rows already sent are still recognised.
    idem_key = f"pi-{hashlib.sha256(key_seed.encode('utf-8')).hexdigest()[:24]}"
    failsafe = bool(raw_faults) or row.get("state") == "FAILSAFE"
    return {
        "idempotency_key": idem_key,
        "batch_code": (row.get("batch_id") or "").strip() or None,
        "recorded_at": row.get("timestamp") or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "grade_a_litres": row.get("water_a_l") or "0",
        "grade_b_litres": row.get("water_b_l") or "0",
        "grade_c_litres": row.get("water_c_l") or "0",
        "turbidity_health": "Fault" if failsafe else "OK",
        "failsafe_triggered": failsafe,
        "fault_codes": raw_faults,
        "raw_snapshot": dict(row),
    }


def ingest_csv_directory(log_dir: Path, queue: LocalTelemetryQueue) -> int:
    if not log_dir.exists():
        return 0
    added = 0
    for csv_path in sorted(log_dir.glob("bench_telemetry_*.csv")):
        with csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, start=1):
                if queue.enqueue(csv_row_to_telemetry(row, csv_path.name, idx)):
                    added += 1
    return added


def _http_json(
    url: str,
    *,
    device_key: str,
    method: str = "GET",
    body: dict[str, Any] | None = None,
    timeout_s: float = 15.0,
) -> Any:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Content-Type": "application/json",
            "X-Device-Key": device_key,
        },
    )
    with urllib.request.urlopen(req, timeout=timeout_s) as resp:
        return json.loads(resp.read().decode("utf-8"))


def flush_queue_once(cfg: SyncConfig, queue: LocalTelemetryQueue) -> int:
    batch = queue.pending_batch(limit=cfg.batch_size)
    if not batch:
        return 0
    row_ids = [r[0] for r in batch]
    records = [r[1] for r in batch]
    _http_json(
        f"{cfg.api_url}/api/v1/edge/telemetry/sync",
        device_key=cfg.device_key,
        method="POST",
        body={"records": records},
    )
    queue.mark_synced(row_ids)
    return len(row_ids)


def process_sms_outbox_once(cfg: SyncConfig) -> int:
    jobs = _http_json(
        f"{cfg.api_url}/api/v1/edge/sms-outbox?limit=10",
        device_key=cfg.device_key,
        method="GET",
    )
    handled = 0
    for job in jobs:
        status_out = "Sent"
        err_detail: str | None = None
        if not cfg.sms_live:
            print(
                f"[SMS OUTBOX DRY-RUN] to={job['recipient_phone']} msg={job['message_text']}",
                flush=True,
            )
        else:
            res = subprocess.run(
                [
                    str(sms_binary()),
                    "send",
                    "--to",
                    job["recipient_phone"],
                    "--message",
                    job["message_text"],
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=75,
                check=False,
            )
            if res.returncode != 0:
                status_out = "Failed"
                err_detail = (res.stderr or res.stdout or "mineloop-sms failed")[-300:]

        _http_json(
            f"{cfg.api_url}/api/v1/edge/sms-outbox/{job['id']}/ack",
            device_key=cfg.device_key,
            method="POST",
            body={"status": status_out, "error_detail": err_detail},
        )
        handled += 1
    return handled


def run_forever(cfg: SyncConfig) -> None:
    if not cfg.device_key:
        raise RuntimeError("MINELOOP_EDGE_DEVICE_KEY is required to run the sync daemon.")
    queue = LocalTelemetryQueue(cfg.queue_db)
    backoff = cfg.poll_interval_s
    try:
        while True:
            try:
                ingest_csv_directory(cfg.log_dir, queue)
                flushed = flush_queue_once(cfg, queue)
                sms_count = process_sms_outbox_once(cfg)
                if flushed or sms_count:
                    print(f"[SYNC] flushed={flushed} sms_handled={sms_count}", flush=True)
                backoff = cfg.poll_interval_s
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                print(f"[SYNC OFFLINE] retry in {backoff:.0f}s ({exc})", flush=True)
                backoff = min(backoff * 2.0, 300.0)
            time.sleep(backoff)
    finally:
        queue.close()


if __name__ == "__main__":
    run_forever(SyncConfig.from_env())
