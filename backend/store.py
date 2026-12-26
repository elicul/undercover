import json
import os
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

from fastapi import HTTPException

DATA = Path(__file__).resolve().parents[1] / "data"


def read(name: str):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


LIMIT = round(read("company.json")["payout_approval_limit"] * 100)


@contextmanager
def database() -> Iterator[sqlite3.Connection]:
    with closing(sqlite3.connect(os.getenv("CLAIMS_DB", "claims.db"))) as db, db:
        db.row_factory = sqlite3.Row
        yield db


def records():
    policies = {p["policy_id"]: p for p in read("policies.json")}
    customers = {c["customer_id"]: c for c in read("customers.json")}
    catalog = read("plans.json")
    plans = {p["plan"]: p for p in catalog["plans"]}
    for claim in read("claims.json"):
        policy = policies[claim["policy_id"]]
        yield dict(
            claim,
            policy=policy,
            customer=customers[claim["customer_id"]],
            plan=plans[policy["plan"]],
            benefits=[
                a for a in catalog["add_ons"] if a["add_on"] in policy["add_ons"]
            ],
        )


def initialize():
    with database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS claims(
            id TEXT PRIMARY KEY, position INTEGER, record TEXT,
            status TEXT DEFAULT 'waiting')""")
        db.execute("""CREATE TABLE IF NOT EXISTS work(
            id TEXT PRIMARY KEY, thread TEXT, decision TEXT, signed INTEGER DEFAULT 0,
            paid INTEGER)""")
        db.execute("""CREATE TABLE IF NOT EXISTS events(
        id TEXT,thread_id TEXT,message TEXT)""")
        db.executemany(
            "INSERT OR IGNORE INTO claims(id,position,record) VALUES(?,?,?)",
            ((c["claim_id"], i, json.dumps(c)) for i, c in enumerate(records())),
        )


def detail(db: sqlite3.Connection, claim_id: str) -> dict:
    row = db.execute("SELECT * FROM claims WHERE id=?", (claim_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Unknown claim")
    work = db.execute("SELECT * FROM work WHERE id=?", (claim_id,)).fetchone()
    decision = json.loads(work["decision"]) if work and work["decision"] else None
    if decision:
        decision["payout"] = decision.pop("cents") / 100
    return dict(
        json.loads(row["record"]),
        status=row["status"],
        decision=decision,
        signed=bool(work and work["signed"]),
        paid=work["paid"] / 100 if work and work["paid"] else None,
    )
