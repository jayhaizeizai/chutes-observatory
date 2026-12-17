"""Atomic capture batches. Identical payloads share storage across observations."""
import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime

DDL = (
    "CREATE TABLE IF NOT EXISTS payloads (sha TEXT PRIMARY KEY, body TEXT NOT NULL)",
    """CREATE TABLE IF NOT EXISTS observations (
        batch TEXT NOT NULL, source TEXT NOT NULL, observed TEXT NOT NULL,
        sha TEXT NOT NULL REFERENCES payloads(sha), PRIMARY KEY(batch, source))""",
    "CREATE INDEX IF NOT EXISTS by_source ON observations(source, observed)",
)


def now():
    return datetime.now(UTC).isoformat()


@contextmanager
def database(url):
    try:
        from sqlalchemy import create_engine, text
    except ModuleNotFoundError as exc:
        if exc.name != "sqlalchemy" or not url.startswith("sqlite:///"):
            raise
        conn = sqlite3.connect(url.removeprefix("sqlite:///"))
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                yield conn.execute
        finally:
            conn.close()
    else:
        engine = create_engine(url)
        try:
            with engine.begin() as conn:
                yield lambda sql, args=None: conn.execute(text(sql), args or {})
        finally:
            engine.dispose()


def save(url, batch, entries):
    with database(url) as run:
        for ddl in DDL:
            run(ddl)
        for source, (stamp, raw) in entries.items():
            digest = hashlib.sha256(raw).hexdigest()
            run("INSERT INTO payloads VALUES (:sha,:body) ON CONFLICT(sha) DO NOTHING",
                {"sha": digest, "body": raw.decode("utf-8")})
            key = {"batch": batch, "source": source}
            run("""INSERT INTO observations VALUES (:batch,:source,:observed,:sha)
                ON CONFLICT(batch,source) DO NOTHING""", dict(key, observed=stamp, sha=digest))
            row = run("SELECT sha FROM observations WHERE batch=:batch AND source=:source", key).fetchone()
            if row[0] != digest:
                raise ValueError("Conflicting data for same batch and source")


def load(url, batch=None):
    with database(url) as run:
        if not batch:
            row = run("SELECT batch FROM observations ORDER BY observed DESC LIMIT 1").fetchone()
            if not row:
                raise ValueError("No observations")
            batch = row[0]
        result = {}
        for source, sha, body in run("""SELECT source, sha, body FROM observations
                JOIN payloads USING(sha) WHERE batch=:batch""", {"batch": batch}):
            if hashlib.sha256(body.encode()).hexdigest() != sha:
                raise ValueError("Stored payload digest mismatch")
            result[source] = json.loads(body)
        if not result:
            raise ValueError("Unknown batch")
        return batch, result
