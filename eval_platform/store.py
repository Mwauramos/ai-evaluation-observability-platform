"""Durable, redacted evaluation state."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import sqlite3


def location():
    return Path(os.environ.get("EVAL_DB", ".eval/runs.sqlite3"))


class Store:
    def __init__(self, path=None):
        self.path = Path(path or location())
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, metadata TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS cases(run_id TEXT, example TEXT, payload TEXT,
                   PRIMARY KEY(run_id,example), FOREIGN KEY(run_id) REFERENCES runs(id));
                CREATE TABLE IF NOT EXISTS registrations(kind TEXT,id TEXT,payload TEXT,PRIMARY KEY(kind,id));
            """)

    @contextmanager
    def db(self):
        connection = sqlite3.connect(self.path, timeout=12)
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def put(self, run):
        serialized = json.dumps(run, allow_nan=False)
        with self.db() as db:
            db.execute("INSERT INTO runs VALUES (?,?) ON CONFLICT(id) DO UPDATE SET metadata=excluded.metadata",
                       (run["id"], serialized))

    def import_run(self, run, rows):
        with self.db() as db:
            db.execute("INSERT OR IGNORE INTO runs VALUES (?,?)", (run["id"], json.dumps(run, allow_nan=False)))
            db.executemany("INSERT OR IGNORE INTO cases VALUES (?,?,?)",
                           [(run["id"], row["id"], json.dumps(row, allow_nan=False)) for row in rows])

    def append(self, run_id, row):
        with self.db() as db:
            db.execute("INSERT INTO cases VALUES (?,?,?)", (run_id, row["id"], json.dumps(row, allow_nan=False)))

    def list(self):
        with self.db() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT metadata FROM runs ORDER BY rowid DESC")]

    def get(self, run_id):
        with self.db() as db:
            row = db.execute("SELECT metadata FROM runs WHERE id=?", (run_id,)).fetchone()
        if row is None:
            raise KeyError(run_id)
        return json.loads(row[0])

    def rows(self, run_id):
        self.get(run_id)
        with self.db() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT payload FROM cases WHERE run_id=? ORDER BY example", (run_id,))]

    def register(self, kind, name, payload):
        raw = json.dumps(payload, sort_keys=True, allow_nan=False)
        with self.db() as db:
            db.execute("INSERT OR IGNORE INTO registrations VALUES (?,?,?)", (kind,name,raw))
            existing = db.execute("SELECT payload FROM registrations WHERE kind=? AND id=?", (kind,name)).fetchone()[0]
            if existing != raw:
                raise ValueError("Registration already exists with different metadata")
