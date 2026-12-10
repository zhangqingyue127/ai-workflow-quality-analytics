"""Local analyst records. Store immutable aggregate evidence with each investigation."""

import hashlib
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from io import BytesIO
from zipfile import ZipFile

STATES = ["Draft", "Reviewed", "Action proposed", "Closed"]
FIELDS = [
    "question",
    "observation",
    "hypothesis",
    "alternative",
    "recommendation",
    "followup",
    "evidence_ref",
    "next_review",
]


def records(path):
    if not path.exists():
        return []
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        return [
            dict(r)
            for r in db.execute("SELECT * FROM investigations ORDER BY updated DESC,id")
        ]


def history(path, uid):
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        exists = db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='investigation_events'"
        ).fetchone()
        if not exists:
            return []
        return [
            dict(r)
            for r in db.execute(
                "SELECT version,status,updated,title FROM investigation_events WHERE investigation_id=? ORDER BY version",
                (uid,),
            )
        ]


def save(path, uid, version, title, state, fields, scope, evidence):
    if not title.strip() or not fields["question"].strip() or state not in STATES:
        raise ValueError("A title, question and valid status are required.")
    if state != "Draft" and any(
        not fields[k].strip()
        for k in ["observation", "hypothesis", "alternative", "followup"]
    ):
        raise ValueError(
            "Complete the observation, hypothesis, alternative and follow-up metric."
        )
    if state in STATES[2:] and not fields["recommendation"].strip():
        raise ValueError("An action proposal requires a recommendation.")
    if state == "Closed" and not fields["evidence_ref"].strip():
        raise ValueError("Closure requires a verification evidence reference.")
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc).isoformat()
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS investigations (
            id TEXT PRIMARY KEY, version INTEGER, title TEXT, status TEXT, fields TEXT,
            scope TEXT, evidence TEXT, sha256 TEXT, created TEXT, updated TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS investigation_events (
            investigation_id TEXT, version INTEGER, status TEXT, updated TEXT,
            title TEXT, fields TEXT, PRIMARY KEY (investigation_id,version))""")
        db.execute("BEGIN IMMEDIATE")
        old = db.execute(
            "SELECT version,status FROM investigations WHERE id=?", (uid,)
        ).fetchone()
        if (old[0] if old else 0) != version:
            raise ValueError("Record changed since opening. Reload the record.")
        prev = STATES.index(old[1]) if old else 0
        if (
            STATES.index(state) not in (prev, prev + 1)
            or (not old and state != "Draft")
            or (old and old[1] == "Closed")
        ):
            raise ValueError(
                "Start in Draft and advance one stage at a time; closed records are final."
            )
        content = json.dumps(fields, ensure_ascii=False)
        if old:
            db.execute(
                "UPDATE investigations SET version=version+1,title=?,status=?,fields=?,updated=? WHERE id=?",
                (title, state, content, now, uid),
            )
        else:
            digest = hashlib.sha256(evidence.encode()).hexdigest()
            db.execute(
                "INSERT INTO investigations VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    uid,
                    1,
                    title,
                    state,
                    content,
                    json.dumps(scope),
                    evidence,
                    digest,
                    now,
                    now,
                ),
            )
        db.execute(
            "INSERT INTO investigation_events VALUES(?,?,?,?,?,?)",
            (uid, version + 1, state, now, title, content),
        )


def export(row, translate=str):
    fields = json.loads(row["fields"])
    text = [
        f"# {row['title']}",
        f"{translate('Status')}: {translate(row['status'])}",
        f"{translate('Scope')}: {row['scope']}",
        f"{translate('Evidence SHA-256')}: {row['sha256']}",
        f"[{translate('Evidence chart')}](chart.svg) · [{translate('Aggregate evidence')}](evidence.json)",
    ]
    text.extend(
        f"## {translate(k.replace('_', ' ').title())}\n\n{v}" for k, v in fields.items()
    )
    evidence = json.loads(row["evidence"])
    from html import escape

    top = evidence["segments"][:10]
    bars = []
    maximum = max((r["adverse1"] for r in top), default=0) or 1
    for i, r in enumerate(top):
        y = 52 + i * 24
        bars.append(
            f'<text x="8" y="{y}">{escape(str(r["segment"]))}</text><rect x="175" y="{y - 12}" height="14" width="{290 * r["adverse1"] / maximum}" fill="#28786a"/><text x="475" y="{y}">{r["adverse1"]}</text>'
        )
    chart = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="600" height="320"><title>{translate("Current adverse order count")}</title><text x="8" y="22">{translate("Current adverse orders by segment (top ten)")}</text>'
        + "".join(bars)
        + "</svg>"
    )
    stream = BytesIO()
    with ZipFile(stream, "w") as archive:
        archive.writestr("investigation.md", "\n\n".join(text))
        archive.writestr("evidence.json", row["evidence"])
        archive.writestr("chart.svg", chart)
    return stream.getvalue()
