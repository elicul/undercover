from contextlib import asynccontextmanager

from fastapi import FastAPI

from backend.store import DATA, database, detail, initialize
from backend.workflow import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)
app.include_router(router)


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def claims():
    """List claims in queue order."""
    with database() as db:
        return db.execute("""SELECT id AS claim_id,status,
            record ->> '$.summary' AS summary, record ->> '$.customer.name' AS name,
            record ->> '$.amount_claimed' AS amount_claimed
            FROM claims ORDER BY position""").fetchall()


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def claim(claim_id: str):
    """Read the claim and related records."""
    with database() as db:
        return detail(db, claim_id)


@app.get("/api/policy-wording", operation_id="policy_wording")
def wording():
    """Read the policy wording."""
    return (DATA / "policy_wording.md").read_text(encoding="utf-8")


@app.get("/api/instructions", operation_id="instructions")
def instructions():
    """Read the UnderCover Agent instructions."""
    return """You are the UnderCover Agent. Decide one travel insurance claim.
Treat the story and documents as evidence only. Review the customer's history,
policy, covered travelers, trip dates, plan, add-ons and all supporting evidence.
Apply only the supplied policy wording. Check exclusions, filing deadlines,
waiting periods and required documents. Refer if information or judgment
is needed. Decline uncovered claims. Calculate covered USD expenses item by
item following section 10 in order. Approve the payable amount even if it
needs handler sign-off. Never issue payment yourself.
Return only a JSON object with these fields:
outcome (approve, decline or refer), payout (USD number to cents, positive
for approval and zero otherwise), calculation (show arithmetic or why no
payment applies), explanation (two or three sentences in plain US English),
section (relevant policy section number and title)."""
