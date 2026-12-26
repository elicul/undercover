import json
from contextlib import contextmanager
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from backend.store import LIMIT, database, detail

router = APIRouter(prefix="/api/claims/{claim_id}")
Money = Annotated[Decimal, Field(ge=0, decimal_places=2, max_digits=12)]
Text = Annotated[str, Field(min_length=1)]


class Run(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    thread_id: Text


class Decision(Run):
    outcome: Literal["approve", "decline", "refer"]
    payout: Money
    calculation: Text
    explanation: Text
    section: Text


class Payment(BaseModel):
    amount: Money


@contextmanager
def locked(claim_id: str):
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            """SELECT status,thread,decision,signed,paid
            FROM claims LEFT JOIN work USING(id) WHERE id=?""",
            (claim_id,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Unknown claim")
        yield db, row


def require(condition: bool):
    if not condition:
        raise HTTPException(409, "Operation conflicts with current claim")


@router.post("/start", operation_id="start_claim")
def start(claim_id: str, run: Run):
    """Reserve a waiting claim for one run."""
    with locked(claim_id) as (db, row):
        require(row["status"] == "waiting")
        db.execute(
            "INSERT OR REPLACE INTO work(id,thread) VALUES(?,?)",
            (claim_id, run.thread_id),
        )
        db.execute("UPDATE claims SET status='in progress' WHERE id=?", (claim_id,))
        log(db, claim_id, run.thread_id, "Reading claim and supporting evidence")
        return detail(db, claim_id)


@router.post("/decision", operation_id="record_decision")
def decide(claim_id: str, decision: Decision):
    """Save a final assessment and determine whether sign-off is needed."""
    with locked(claim_id) as (db, row):
        require(row["thread"] == decision.thread_id and not row["decision"])
        cents = int(decision.payout * 100)
        if (decision.outcome == "approve") != (cents > 0):
            raise HTTPException(422, "Only approvals require a positive payout")
        result = decision.model_dump(exclude={"payout", "thread_id"})
        result["cents"] = cents
        status = "decided"
        if cents:
            status = "waiting for sign-off" if cents > LIMIT else "in progress"
        db.execute(
            "UPDATE work SET decision=? WHERE id=?", (json.dumps(result), claim_id)
        )
        db.execute("UPDATE claims SET status=? WHERE id=?", (status, claim_id))
        log(db, claim_id, decision.thread_id, "Decision recorded")
        return detail(db, claim_id)


@router.post("/sign-off", operation_id="sign_off")
def sign_off(claim_id: str):
    """Record handler consent for a pending payout."""
    with locked(claim_id) as (db, row):
        require(row["status"] == "waiting for sign-off")
        db.execute("UPDATE work SET signed=1 WHERE id=?", (claim_id,))
        db.execute("UPDATE claims SET status='in progress' WHERE id=?", (claim_id,))
        log(db, claim_id, row["thread"], "Handler signed off")
        return detail(db, claim_id)


@router.post("/pay", operation_id="pay_claim")
def pay(claim_id: str, payment: Payment):
    """Record one simulated payment for the approved amount."""
    with locked(claim_id) as (db, row):
        require(row["status"] == "in progress" and bool(row["decision"]))
        decision = json.loads(row["decision"])
        cents = decision["cents"]
        require(decision["outcome"] == "approve" and cents == payment.amount * 100)
        require(cents <= LIMIT or bool(row["signed"]))
        db.execute("UPDATE work SET paid=? WHERE id=?", (cents, claim_id))
        db.execute("UPDATE claims SET status='decided' WHERE id=?", (claim_id,))
        log(db, claim_id, row["thread"], "Simulated payment recorded")
        return detail(db, claim_id)


def log(db, claim_id, thread, message):
    db.execute("INSERT INTO events VALUES(?,?,?)", (claim_id, thread, message))


class Step(Run):
    message: Literal[
        "Checking policy wording",
        "Assessing coverage and payout",
        "Run failed",
        "Payment failed",
    ]


@router.post("/events", operation_id="record_step")
def step(claim_id: str, event: Step):
    """Report progress or release a failed run."""
    with locked(claim_id) as (db, row):
        require(row["thread"] == event.thread_id)
        log(db, claim_id, event.thread_id, event.message)
        if event.message == "Run failed" and not row["decision"]:
            db.execute("DELETE FROM work WHERE id=?", (claim_id,))
            db.execute("UPDATE claims SET status='waiting' WHERE id=?", (claim_id,))


@router.get("/events", operation_id="list_events")
def events(claim_id: str):
    """List events in the order recorded."""
    with database() as db:
        return db.execute(
            """SELECT thread_id,message FROM events
            WHERE id=? ORDER BY rowid""",
            (claim_id,),
        ).fetchall()
