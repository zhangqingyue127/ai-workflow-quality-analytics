"""Local review queue. Each ticket ID denotes one immutable submission."""
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from workflow.service import baseline, decide


class Ticket(BaseModel):
    ticket_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,80}$")
    text: str = Field(min_length=1, max_length=2000)
    order_id: str
    status: str


class Review(BaseModel):
    outcome: Literal["approved", "rejected"]


def create_app(database, classifier=baseline):
    path = Path(database)
    app = FastAPI(title="After-sales review")

    def connect():
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, timeout=10)
        db.execute("""CREATE TABLE IF NOT EXISTS tickets
                   (id TEXT PRIMARY KEY, request TEXT NOT NULL, result TEXT NOT NULL, state TEXT NOT NULL)""")
        return db

    @app.post("/tickets")
    def submit(ticket: Ticket):
        try:
            result = decide(ticket.text, ticket.order_id, ticket.status, classifier)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        request = ticket.model_dump_json()
        state = "pending" if result["needs_review"] else "automatic"
        with closing(connect()) as db, db:
            db.execute("INSERT OR IGNORE INTO tickets VALUES (?, ?, ?, ?)",
                       (ticket.ticket_id, request, json.dumps(result), state))
            old, stored, state = db.execute("SELECT request,result,state FROM tickets WHERE id=?",
                                           (ticket.ticket_id,)).fetchone()
            if old != request:
                raise HTTPException(409, "Ticket ID already used for another request.")
        return dict(ticket_id=ticket.ticket_id, state=state, result=json.loads(stored))

    @app.get("/reviews")
    def pending():
        with closing(connect()) as db:
            rows = db.execute("SELECT id,request,result FROM tickets WHERE state='pending' ORDER BY rowid")
            return [dict(ticket_id=i, text=json.loads(q)["text"], result=json.loads(r)) for i,q,r in rows]

    @app.post("/reviews/{ticket_id}")
    def resolve(ticket_id: str, review: Review):
        with closing(connect()) as db, db:
            db.execute("UPDATE tickets SET state=? WHERE id=? AND state='pending'", (review.outcome, ticket_id))
            row = db.execute("SELECT state FROM tickets WHERE id=?", (ticket_id,)).fetchone()
            if row is None:
                raise HTTPException(404, "Unknown ticket.")
            if row[0] != review.outcome:
                raise HTTPException(409, "Ticket already resolved or automatic.")
        return dict(ticket_id=ticket_id, state=row[0])
    return app


def configured_app():
    root = Path(__file__).resolve().parents[1]
    mode = os.getenv("WORKFLOW_CLASSIFIER", "rules")
    classifier = baseline
    if mode in ("basic", "enhanced"):
        from workflow.evaluate import flan
        classifier = flan(Path(os.getenv("WORKFLOW_MODEL", root / "artifacts/flan-t5-small")), mode == "enhanced")
    elif mode != "rules":
        raise ValueError("WORKFLOW_CLASSIFIER must be rules, basic or enhanced.")
    return create_app(root / "artifacts/reviews.sqlite", classifier)


app = configured_app()
