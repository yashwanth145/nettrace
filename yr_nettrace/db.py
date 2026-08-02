"""
SQLite persistence for connection history, traceroute results, and
bandwidth samples. Kept intentionally simple (stdlib sqlite3) so the
tool has zero extra runtime dependency for its data layer.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List

from .models import Connection, TraceHop, TrafficSample

DEFAULT_DB_PATH = Path.home() / ".yr_nettrace" / "nettrace.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS connections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conn_key TEXT NOT NULL,
    family TEXT, type TEXT,
    laddr_ip TEXT, laddr_port INTEGER,
    raddr_ip TEXT, raddr_port INTEGER,
    status TEXT, pid INTEGER,
    process_name TEXT, process_exe TEXT,
    bytes_sent INTEGER, bytes_recv INTEGER,
    first_seen TEXT, last_seen TEXT
);

CREATE TABLE IF NOT EXISTS traceroutes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target TEXT NOT NULL,
    run_at TEXT NOT NULL,
    hop INTEGER, ip TEXT, hostname TEXT, rtt_ms REAL,
    lat REAL, lon REAL, city TEXT, country TEXT, isp TEXT,
    is_private INTEGER
);

CREATE TABLE IF NOT EXISTS traffic_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    bytes_sent INTEGER, bytes_recv INTEGER,
    send_rate_bps REAL, recv_rate_bps REAL
);

CREATE INDEX IF NOT EXISTS idx_conn_key ON connections(conn_key);
CREATE INDEX IF NOT EXISTS idx_trace_target ON traceroutes(target);
"""


def ensure_db(path: Path = DEFAULT_DB_PATH) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.executescript(SCHEMA)
    return path


@contextmanager
def get_conn(path: Path = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    ensure_db(path)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def save_connections(connections: List[Connection], path: Path = DEFAULT_DB_PATH) -> None:
    with get_conn(path) as conn:
        conn.executemany(
            """INSERT INTO connections
               (conn_key, family, type, laddr_ip, laddr_port, raddr_ip, raddr_port,
                status, pid, process_name, process_exe, bytes_sent, bytes_recv,
                first_seen, last_seen)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            [
                (
                    c.key(), c.family, c.type, c.laddr_ip, c.laddr_port, c.raddr_ip,
                    c.raddr_port, c.status, c.pid, c.process_name, c.process_exe,
                    c.bytes_sent, c.bytes_recv, c.first_seen, c.last_seen,
                )
                for c in connections
            ],
        )


def save_traceroute(target: str, run_at: str, hops: List[TraceHop], path: Path = DEFAULT_DB_PATH) -> None:
    with get_conn(path) as conn:
        conn.executemany(
            """INSERT INTO traceroutes
               (target, run_at, hop, ip, hostname, rtt_ms, lat, lon, city, country, isp, is_private)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            [
                (
                    target, run_at, h.hop, h.ip, h.hostname, h.rtt_ms,
                    h.lat, h.lon, h.city, h.country, h.isp, int(h.is_private),
                )
                for h in hops
            ],
        )


def save_traffic_sample(sample: TrafficSample, path: Path = DEFAULT_DB_PATH) -> None:
    with get_conn(path) as conn:
        conn.execute(
            """INSERT INTO traffic_samples
               (timestamp, bytes_sent, bytes_recv, send_rate_bps, recv_rate_bps)
               VALUES (?,?,?,?,?)""",
            (sample.timestamp, sample.bytes_sent, sample.bytes_recv,
             sample.send_rate_bps, sample.recv_rate_bps),
        )


def recent_traceroutes(target: str, limit: int = 1, path: Path = DEFAULT_DB_PATH) -> List[dict]:
    with get_conn(path) as conn:
        rows = conn.execute(
            "SELECT * FROM traceroutes WHERE target = ? ORDER BY run_at DESC LIMIT ?",
            (target, limit),
        ).fetchall()
        return [dict(r) for r in rows]
