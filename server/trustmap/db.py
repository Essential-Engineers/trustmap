"""SQLite storage (SPEC section 4).

Privacy: reporter_id and ip_prefix arrive here already hashed (reporter_h,
conn_h). Report notes are never stored, only a shingle fingerprint.
Times are UTC epoch seconds (float).
"""
from __future__ import annotations

import csv
import json
import os
import sqlite3
import threading
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS areas (
    pincode TEXT PRIMARY KEY, locality TEXT NOT NULL, city TEXT NOT NULL,
    lat REAL NOT NULL, lng REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS verified (
    type TEXT NOT NULL, value TEXT NOT NULL, name TEXT NOT NULL,
    PRIMARY KEY (type, value)
);
CREATE TABLE IF NOT EXISTS cases (
    case_id TEXT PRIMARY KEY, type TEXT NOT NULL, value TEXT NOT NULL,
    verdict TEXT NOT NULL DEFAULT 'NO_REPORTS',
    distinct_reporters INTEGER NOT NULL DEFAULT 0,
    report_count INTEGER NOT NULL DEFAULT 0,
    score REAL NOT NULL DEFAULT 0,
    burst_flag INTEGER NOT NULL DEFAULT 0,
    scam_type TEXT, first_seen REAL, last_seen REAL,
    known_at REAL,                 -- server time the case first became KNOWN_SCAM
    updated_at REAL,
    explain TEXT,                  -- JSON counts behind the verdict (no reporter data)
    UNIQUE (type, value)
);
CREATE TABLE IF NOT EXISTS reports (
    report_id TEXT PRIMARY KEY,
    case_id TEXT NOT NULL REFERENCES cases(case_id),
    occurred_at REAL NOT NULL, reported_at REAL NOT NULL,
    received_at REAL NOT NULL,     -- server clock; used for "reported before confirmation"
    reporter_h TEXT NOT NULL, conn_h TEXT NOT NULL,
    channel TEXT NOT NULL, scam_type TEXT NOT NULL,
    pincode TEXT NOT NULL REFERENCES areas(pincode),
    has_screenshot INTEGER NOT NULL DEFAULT 0,
    amount_lost INTEGER NOT NULL DEFAULT 0,
    note_class TEXT NOT NULL, note_shingles BLOB,
    group_id INTEGER, weight REAL NOT NULL DEFAULT 0,
    counted INTEGER NOT NULL DEFAULT 0,      -- trusted, one per group: map, alerts, evidence
    in_burst INTEGER NOT NULL DEFAULT 0,     -- 1 burst or Wi-Fi ring (reputation penalty), 2 crew only (none)
    on_verified INTEGER NOT NULL DEFAULT 0,
    on_topic INTEGER NOT NULL DEFAULT 0,     -- the note mentions words for the claimed type (no text kept)
    response TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_reports_case ON reports(case_id);
CREATE INDEX IF NOT EXISTS idx_reports_area_time ON reports(pincode, occurred_at);
CREATE INDEX IF NOT EXISTS idx_reports_reporter ON reports(reporter_h, reported_at);
CREATE INDEX IF NOT EXISTS idx_reports_conn ON reports(conn_h, reported_at);
-- One dispute per identifier. status: under_review -> approved | rejected | expired.
CREATE TABLE IF NOT EXISTS challenges (
    challenge_id TEXT PRIMARY KEY, case_id TEXT NOT NULL UNIQUE,
    claimant_name TEXT NOT NULL, contact_email TEXT, proof_note TEXT,
    status TEXT NOT NULL, created_at REAL NOT NULL,
    expires_at REAL, decided_at REAL, decision_note TEXT,
    reporters_at_filing INTEGER NOT NULL DEFAULT 0
);
-- A reporter (hashed) who got 429 on an identifier: their reports on it are untrusted.
CREATE TABLE IF NOT EXISTS strikes (
    case_id TEXT NOT NULL, reporter_h TEXT NOT NULL, at REAL NOT NULL,
    PRIMARY KEY (case_id, reporter_h)
);
CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class Database:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._local = threading.local()     # per thread: a read-only connection, and whether a tx is open
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA synchronous=NORMAL")
            self.conn.execute("PRAGMA foreign_keys=ON")
            self.conn.executescript(SCHEMA)
            self._add_columns("cases", {"explain": "TEXT"})   # databases created before these columns
            self._add_columns("reports", {"on_topic": "INTEGER NOT NULL DEFAULT 0"})
            self._add_columns("challenges", {"expires_at": "REAL", "decided_at": "REAL", "decision_note": "TEXT",
                                             "reporters_at_filing": "INTEGER NOT NULL DEFAULT 0"})

    def _add_columns(self, table: str, cols: dict[str, str]) -> None:
        have = {r["name"] for r in self.conn.execute(f"PRAGMA table_info({table})")}
        for name, decl in cols.items():
            if name not in have:
                self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")

    # -- helpers ------------------------------------------------------------
    def _reader(self) -> sqlite3.Connection | None:
        """This thread's read-only connection. WAL lets it read while a write transaction runs, so
        lookups never queue behind the background re-score. None (use the locked main connection)
        for in-memory databases and inside a transaction, which must see its own writes."""
        if self.path == ":memory:" or getattr(self._local, "in_tx", False):
            return None
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.path, isolation_level=None)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA query_only=ON")
            self._local.conn = conn
        return conn

    def q(self, sql: str, params=()) -> list[sqlite3.Row]:
        reader = self._reader()
        if reader is not None:
            return reader.execute(sql, params).fetchall()
        with self.lock:
            return self.conn.execute(sql, params).fetchall()

    def one(self, sql: str, params=()) -> sqlite3.Row | None:
        reader = self._reader()
        if reader is not None:
            return reader.execute(sql, params).fetchone()
        with self.lock:
            return self.conn.execute(sql, params).fetchone()

    def run(self, sql: str, params=()) -> None:
        with self.lock:
            self.conn.execute(sql, params)

    def tx(self):
        """Usage: with db.tx(): ...  (BEGIN IMMEDIATE ... COMMIT under the lock)."""
        return _Tx(self)

    # -- seed data ----------------------------------------------------------
    def seed(self, normalise_fn) -> None:
        with self.tx():
            with open(DATA_DIR / "areas.csv", newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    self.conn.execute(
                        "INSERT OR REPLACE INTO areas VALUES (?,?,?,?,?)",
                        (r["pincode"], r["locality"], r["city"], float(r["lat"]), float(r["lng"])),
                    )
            with open(DATA_DIR / "verified.csv", newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    ident = normalise_fn(r["type"], r["value"])
                    self.conn.execute(
                        "INSERT OR REPLACE INTO verified VALUES (?,?,?)",
                        (ident.type, ident.value, r["name"]),
                    )

    # -- key/value (licence, clock high-water mark) ---------------------------
    def kv_get(self, key: str):
        row = self.one("SELECT value FROM kv WHERE key = ?", (key,))
        return json.loads(row["value"]) if row else None

    def kv_set(self, key: str, value) -> None:
        self.run("INSERT OR REPLACE INTO kv VALUES (?, ?)", (key, json.dumps(value)))

    # LicenseManager store interface
    def load_license(self):
        return self.kv_get("license")

    def save_license(self, body: dict) -> None:
        self.kv_set("license", body)

    def load_clock(self) -> float:
        return float(self.kv_get("clock_max_seen") or 0.0)

    def save_clock(self, t: float) -> None:
        self.kv_set("clock_max_seen", t)

    # -- reset (POST /admin/reset): reports and derived state only ------------
    def reset_reports(self) -> None:
        with self.tx():
            for table in ("reports", "challenges", "strikes", "cases"):
                self.conn.execute(f"DELETE FROM {table}")


class _Tx:
    def __init__(self, db: Database):
        self.db = db

    def __enter__(self):
        self.db.lock.acquire()
        self.db._local.in_tx = True
        try:
            self.db.conn.execute("BEGIN IMMEDIATE")
        except BaseException:
            self.db._local.in_tx = False
            self.db.lock.release()
            raise
        return self.db.conn

    def __exit__(self, exc_type, exc, _tb):
        # An exception with commit=True (e.g. a 429 that records a strike) keeps the writes.
        keep = exc_type is None or getattr(exc, "commit", False)
        try:
            self.db.conn.execute("COMMIT" if keep else "ROLLBACK")
        finally:
            self.db._local.in_tx = False
            self.db.lock.release()
        return False


def open_db() -> Database:
    return Database(os.environ.get("DB_PATH", "trustmap.db"))
