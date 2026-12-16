from __future__ import annotations

import csv
from pathlib import Path
from unittest.mock import patch

from sync_daemon import (
    LocalTelemetryQueue,
    SyncConfig,
    flush_queue_once,
    ingest_csv_directory,
    process_sms_outbox_once,
)


def test_offline_csv_queue_and_idempotent_flush(tmp_path: Path) -> None:
    log_dir = tmp_path / "logs"
    log_dir.mkdir()
    csv_file = log_dir / "bench_telemetry_20261208_120000.csv"
    with csv_file.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "timestamp",
                "state",
                "batch_id",
                "water_a_l",
                "water_b_l",
                "water_c_l",
                "faults",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "timestamp": "2026-12-08T12:00:00+05:30",
                "state": "RUNNING",
                "batch_id": "BCH-TN01-261208-01",
                "water_a_l": "12.5",
                "water_b_l": "4.0",
                "water_c_l": "0.5",
                "faults": "",
            }
        )
        writer.writerow(
            {
                "timestamp": "2026-12-08T12:01:00+05:30",
                "state": "FAILSAFE",
                "batch_id": "BCH-TN01-261208-01",
                "water_a_l": "0.0",
                "water_b_l": "0.0",
                "water_c_l": "3.0",
                "faults": "TURB_FROZEN",
            }
        )

    queue = LocalTelemetryQueue(tmp_path / "queue.db")
    try:
        assert ingest_csv_directory(log_dir, queue) == 2
        # Re-ingesting the same CSV is idempotent (0 duplicates queued)
        assert ingest_csv_directory(log_dir, queue) == 0
        pending = queue.pending_batch()
        assert len(pending) == 2
        assert pending[1][1]["failsafe_triggered"] is True

        cfg = SyncConfig(
            api_url="https://api.mineloop.example",
            device_key="ml_edge_test",
            queue_db=tmp_path / "queue.db",
            log_dir=log_dir,
            sms_live=False,
        )
        with patch("sync_daemon._http_json", return_value={"inserted": 2}) as mock_http:
            assert flush_queue_once(cfg, queue) == 2
            assert mock_http.call_count == 1
        assert queue.pending_batch() == []
    finally:
        queue.close()


def test_sms_outbox_dry_run_never_invokes_modem(tmp_path: Path) -> None:
    cfg = SyncConfig(
        api_url="https://api.mineloop.example",
        device_key="ml_edge_test",
        queue_db=tmp_path / "queue.db",
        log_dir=tmp_path,
        sms_live=False,
    )
    fake_jobs = [
        {
            "id": "job-1",
            "recipient_phone": "+919000000101",
            "message_text": "MineLoop DSP-01: Lot dispatched.",
            "category": "dispatch",
        }
    ]
    calls = []

    def fake_http(url: str, **kwargs):
        calls.append((url, kwargs))
        if "sms-outbox?limit=" in url:
            return fake_jobs
        return {"status": "Sent"}

    with (
        patch("sync_daemon._http_json", side_effect=fake_http),
        patch("sync_daemon.subprocess.run") as mock_subproc,
    ):
        assert process_sms_outbox_once(cfg) == 1
        mock_subproc.assert_not_called()
        assert any("/ack" in c[0] for c in calls)
