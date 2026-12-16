"""The hub's append-only event outbox (D-26), in one SQLite file on the hub laptop's disk.

- Events are appended with a gap-free `seq` inside one `stream_id`; they are never
  edited or deleted. `sent` only records what the CRM has confirmed.
- Several processes may append at once (hub program and agent): SQLite WAL mode plus
  BEGIN IMMEDIATE keeps seq numbers unique and gap-free.
- Log-reading cursors are stored in the same transaction as the events they produced,
  so a power cut can neither lose nor duplicate an event.
- The SMS ledger remembers which CRM job IDs were sent, never the phone numbers
  (System Design 10.7).
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence

from . import clock, contract

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY,
    event_id TEXT NOT NULL UNIQUE,
    type TEXT NOT NULL,
    time TEXT NOT NULL,
    clock_synced INTEGER NOT NULL,
    uptime_s INTEGER NOT NULL,
    batch_id TEXT,
    data TEXT NOT NULL,
    created_at TEXT NOT NULL,
    sent INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_events_unsent ON events (sent, seq);
CREATE TABLE IF NOT EXISTS sms_ledger (
    job_id TEXT PRIMARY KEY,
    status TEXT NOT NULL CHECK (status IN ('sent', 'failed', 'uncertain')),
    detail TEXT,
    at TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
BEGIN SELECT RAISE(ABORT, 'outbox events are append-only (D-26)'); END;
CREATE TRIGGER IF NOT EXISTS events_no_rewrite BEFORE UPDATE OF
    seq, event_id, type, time, clock_synced, uptime_s, batch_id, data ON events
BEGIN SELECT RAISE(ABORT, 'outbox events are append-only (D-26)'); END;
"""


class ContractError(ValueError):
    pass


@dataclass
class NewEvent:
    type: str
    data: Dict[str, Any]
    batch_id: Optional[str] = None
    time: Optional[str] = None  # ISO 8601 with offset; default now


@dataclass
class StoredEvent:
    seq: int
    event_id: str
    type: str
    time: str
    clock_synced: bool
    uptime_s: int
    batch_id: Optional[str]
    data: Dict[str, Any]

    def envelope(self, stream_id: str, site_id: str, hub_id: str) -> Dict[str, Any]:
        # Site and hub names are added at send time, so fixing a typo in hub.env
        # does not leave old events with the wrong name stuck in the outbox.
        return {
            "event_id": self.event_id,
            "stream_id": stream_id,
            "seq": self.seq,
            "site_id": site_id,
            "hub_id": hub_id,
            "type": self.type,
            "time": self.time,
            "clock_synced": self.clock_synced,
            "uptime_s": self.uptime_s,
            "batch_id": self.batch_id,
            "data": self.data,
        }


class Outbox:
    def __init__(self, path: Path, *, assume_clock_synced: Optional[bool] = None) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.assume_clock_synced = assume_clock_synced
        self.conn = sqlite3.connect(str(self.path), timeout=30, isolation_level=None)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA synchronous=FULL")  # an SD card power cut must not lose events
        self.conn.execute("PRAGMA busy_timeout=30000")
        self.conn.executescript(SCHEMA)
        with self._tx() as c:
            row = c.execute("SELECT value FROM meta WHERE key='stream_id'").fetchone()
            if row is None:
                c.execute("INSERT INTO meta VALUES ('stream_id', ?)", (str(uuid.uuid4()),))
                c.execute("INSERT INTO meta VALUES ('created_at', ?)", (clock.now_iso(),))
                c.execute("INSERT INTO meta VALUES ('contract_version', ?)", (contract.version(),))

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        self.conn.execute("BEGIN IMMEDIATE")
        try:
            yield self.conn
        except BaseException:
            self.conn.execute("ROLLBACK")
            raise
        else:
            self.conn.execute("COMMIT")

    # ------------------------------------------------------------------ meta
    @property
    def stream_id(self) -> str:
        return self.get_meta("stream_id")  # type: ignore[return-value]

    def get_meta(self, key: str, default: Any = None) -> Any:
        row = self.conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    def get_json(self, key: str, default: Any = None) -> Any:
        raw = self.get_meta(key)
        return default if raw is None else json.loads(raw)

    def set_meta(self, **values: Any) -> None:
        with self._tx() as c:
            self._put_meta(c, values)

    @staticmethod
    def _put_meta(c: sqlite3.Connection, values: Dict[str, Any]) -> None:
        for k, v in values.items():
            text = v if isinstance(v, str) else json.dumps(v, separators=(",", ":"))
            c.execute("INSERT INTO meta (key, value) VALUES (?, ?) "
                      "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, text))

    # ---------------------------------------------------------------- append
    def append(self, etype: str, data: Dict[str, Any], batch_id: Optional[str] = None,
               time: Optional[str] = None) -> int:
        return self.append_many([NewEvent(etype, data, batch_id, time)])[0]

    def append_many(self, events: Sequence[NewEvent], meta: Optional[Dict[str, Any]] = None
                    ) -> List[int]:
        """Append events (and optionally update meta) in one transaction. Returns seqs."""
        for e in events:
            problems = contract.validate(e.type, e.data, e.batch_id)
            if problems:
                raise ContractError(f"{e.type}: " + "; ".join(problems))
        synced = clock.clock_synced(self.assume_clock_synced)
        up = clock.uptime_s()
        seqs: List[int] = []
        with self._tx() as c:
            nxt = (c.execute("SELECT COALESCE(MAX(seq), 0) FROM events").fetchone()[0]) + 1
            for e in events:
                c.execute(
                    "INSERT INTO events (seq, event_id, type, time, clock_synced, uptime_s,"
                    " batch_id, data, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    (nxt, str(uuid.uuid4()), e.type, e.time or clock.now_iso(), int(synced), up,
                     e.batch_id, json.dumps(e.data, separators=(",", ":")), clock.now_iso()),
                )
                seqs.append(nxt)
                nxt += 1
            if meta:
                self._put_meta(c, meta)
        return seqs

    # ------------------------------------------------------------------ send
    def unsent(self, limit: int = 100) -> List[StoredEvent]:
        rows = self.conn.execute(
            "SELECT seq, event_id, type, time, clock_synced, uptime_s, batch_id, data "
            "FROM events WHERE sent=0 ORDER BY seq LIMIT ?", (limit,)).fetchall()
        return [StoredEvent(r[0], r[1], r[2], r[3], bool(r[4]), r[5], r[6], json.loads(r[7]))
                for r in rows]

    def acked_seq(self) -> int:
        row = self.conn.execute(
            "SELECT COALESCE(MIN(seq), 0) FROM events WHERE sent=0").fetchone()
        if row[0]:
            return row[0] - 1
        return self.max_seq()

    def max_seq(self) -> int:
        return self.conn.execute("SELECT COALESCE(MAX(seq), 0) FROM events").fetchone()[0]

    def set_acked(self, acked_seq: int) -> None:
        """Mirror the CRM: seq <= acked_seq is sent, everything above is not.

        If the CRM reports less than we thought (for example its database was restored
        from a backup), the later events are simply sent again; the CRM ignores any it
        already has.
        """
        with self._tx() as c:
            c.execute("UPDATE events SET sent=1 WHERE seq<=? AND sent=0", (acked_seq,))
            c.execute("UPDATE events SET sent=0 WHERE seq>? AND sent=1", (acked_seq,))

    # ------------------------------------------------------------------- SMS
    def sms_ledger(self, job_id: str) -> Optional[Dict[str, str]]:
        row = self.conn.execute("SELECT status, detail, at FROM sms_ledger WHERE job_id=?",
                                (job_id,)).fetchone()
        return None if row is None else {"status": row[0], "detail": row[1] or "", "at": row[2]}

    def record_sms(self, job_id: str, status: str, detail: str) -> int:
        """Ledger entry plus its sms.status event, atomically. Returns the event seq."""
        event_status = "sent" if status == "sent" else "failed"
        data = {"job_id": job_id, "status": event_status, "detail": (detail or None) and detail[:300]}
        problems = contract.validate("sms.status", data, None)
        if problems:
            raise ContractError("; ".join(problems))
        with self._tx() as c:
            c.execute("INSERT INTO sms_ledger (job_id, status, detail, at) VALUES (?,?,?,?) "
                      "ON CONFLICT(job_id) DO NOTHING", (job_id, status, detail[:300], clock.now_iso()))
        return self.append("sms.status", data)

    # ----------------------------------------------------------------- stats
    def stats(self) -> Dict[str, Any]:
        c = self.conn
        by_type = dict(c.execute("SELECT type, COUNT(*) FROM events GROUP BY type").fetchall())
        pending = c.execute("SELECT COUNT(*) FROM events WHERE sent=0").fetchone()[0]
        oldest = c.execute("SELECT MIN(time) FROM events WHERE sent=0").fetchone()[0]
        sms = dict(c.execute("SELECT status, COUNT(*) FROM sms_ledger GROUP BY status").fetchall())
        return {
            "file": str(self.path),
            "stream_id": self.stream_id,
            "contract_version": self.get_meta("contract_version"),
            "max_seq": self.max_seq(),
            "acked_seq": self.acked_seq(),
            "pending": pending,
            "oldest_pending_time": oldest,
            "events_by_type": by_type,
            "sms_ledger": sms,
            "last_push_ok": self.get_meta("last_push_ok"),
            "last_push_error": self.get_json("last_push_error"),
        }

    def export_csv(self, path: Path) -> int:
        import csv

        rows = self.conn.execute(
            "SELECT seq, event_id, type, time, clock_synced, uptime_s, batch_id, data, sent "
            "FROM events ORDER BY seq").fetchall()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["seq", "event_id", "type", "time", "clock_synced", "uptime_s", "batch_id",
                        "data", "sent"])
            w.writerows(rows)
        return len(rows)
