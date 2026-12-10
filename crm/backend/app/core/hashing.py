"""Deterministic SHA-256 hash chain for append-only StageRecords (D-17)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

GENESIS_HASH = "0" * 64


def canonicalize_payload(payload: dict[str, Any] | None) -> str:
    return json.dumps(payload or {}, sort_keys=True, separators=(",", ":"), default=str)


def compute_stage_hash(
    *,
    prev_hash: str,
    block_id: str,
    seq_no: int,
    stage: str,
    recorded_at: datetime,
    evidence_photo_key: str | None,
    payload_json: dict[str, Any] | None,
) -> str:
    ts = (
        recorded_at.astimezone(UTC).isoformat(timespec="seconds")
        if recorded_at.tzinfo is not None
        else recorded_at.replace(tzinfo=UTC).isoformat(timespec="seconds")
    )
    material = "|".join(
        [
            prev_hash,
            str(block_id),
            str(seq_no),
            stage,
            ts,
            evidence_photo_key or "",
            canonicalize_payload(payload_json),
        ]
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def verify_stage_chain(records: Sequence[Any]) -> tuple[bool, list[str]]:
    """Verify an ordered sequence of StageRecord objects; returns (is_valid, errors)."""
    errors: list[str] = []
    expected_prev = GENESIS_HASH
    for idx, rec in enumerate(records, start=1):
        if rec.seq_no != idx:
            errors.append(f"Sequence gap at index {idx}: got seq_no={rec.seq_no}")
        if rec.prev_hash != expected_prev:
            errors.append(
                f"Broken prev_hash at seq_no={rec.seq_no}: expected {expected_prev[:12]}..., "
                f"got {rec.prev_hash[:12]}..."
            )
        recomputed = compute_stage_hash(
            prev_hash=rec.prev_hash,
            block_id=str(rec.block_id),
            seq_no=rec.seq_no,
            stage=rec.stage,
            recorded_at=rec.recorded_at,
            evidence_photo_key=rec.evidence_photo_key,
            payload_json=rec.payload_json,
        )
        if rec.record_hash != recomputed:
            errors.append(f"Hash mismatch at seq_no={rec.seq_no} (tampering detected)")
        expected_prev = rec.record_hash
    return (len(errors) == 0, errors)


def hash_device_key(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
