"""Local append-only workbench revisions, isolated by dataset or benchmark namespace."""

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


class Ledger:
    def __init__(self, path, namespace):
        self.path = Path(path)
        self.namespace = namespace

    def entries(self, kind, latest=True):
        if not self.path.exists():
            return []
        with closing(sqlite3.connect(self.path)) as db:
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'"
            ).fetchone():
                return []
            rows = db.execute(
                """SELECT entity, rev, actor, created, payload FROM events
                WHERE namespace=? AND kind=? ORDER BY sequence""",
                (self.namespace, kind),
            ).fetchall()
        result = [
            dict(id=i, revision=v, actor=a, created=t, data=json.loads(p))
            for i, v, a, t, p in rows
        ]
        return list({r["id"]: r for r in result}.values()) if latest else result

    def append(self, kind, entity, data, actor, expected=0):
        if not actor.strip() or not entity.strip():
            raise ValueError("Reviewer and record ID required.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = canonical(data)
        with closing(sqlite3.connect(self.path, timeout=15)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS events(sequence INTEGER PRIMARY KEY,
                namespace TEXT NOT NULL,kind TEXT NOT NULL,entity TEXT NOT NULL,rev INTEGER NOT NULL,
                actor TEXT NOT NULL,created TEXT NOT NULL,payload TEXT NOT NULL,
                UNIQUE(namespace,kind,entity,rev))""")
            db.execute("BEGIN IMMEDIATE")
            args = (self.namespace, kind, entity)
            row = db.execute(
                """SELECT rev,payload,actor FROM events WHERE namespace=? AND kind=? AND entity=?
                                 ORDER BY rev DESC LIMIT 1""",
                args,
            ).fetchone()
            if row and row[1:] == (payload, actor) and expected in (row[0], row[0] - 1):
                return row[0]
            if (row[0] if row else 0) != expected:
                raise ValueError("Revision conflict. Reload the saved record.")
            db.execute(
                "INSERT INTO events(namespace,kind,entity,rev,actor,created,payload) VALUES(?,?,?,?,?,?,?)",
                (
                    *args,
                    expected + 1,
                    actor,
                    datetime.now(timezone.utc).isoformat(),
                    payload,
                ),
            )
        return expected + 1
