"""The UnderCover Agent."""

import json
import os
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.utils.json import parse_json_markdown
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openai/gpt-6-luna"


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=10)


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or GPT-6 Luna by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def assess(client, claim, thread_id, llm):
    path = "/api/claims/" + claim["claim_id"]
    instructions = client.get("/api/instructions").raise_for_status().json()

    def report(message):
        client.post(
            path + "/events", json=dict(thread_id=thread_id, message=message)
        ).raise_for_status()

    report("Checking policy wording")
    wording = client.get("/api/policy-wording").raise_for_status().json()
    agent = create_agent(llm or model(), tools=[], system_prompt=instructions)
    report("Assessing coverage and payout")
    result = agent.invoke(
        {
            "messages": [
                {
                    "role": "user",
                    "content": json.dumps({"policy_wording": wording, "claim": claim}),
                }
            ]
        },
        config={"configurable": {"thread_id": thread_id}},
    )
    response = parse_json_markdown(result["messages"][-1].text, parser=json.loads)
    if not isinstance(response, dict):
        raise ValueError("Expected a decision object")
    response["thread_id"] = thread_id
    return client.post(path + "/decision", json=response).raise_for_status().json()


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Work one claim, leaving larger payments for handler review."""
    path = "/api/claims/" + claim_id
    with backend() as client:
        claim = (
            client.post(path + "/start", json={"thread_id": thread_id})
            .raise_for_status()
            .json()
        )
        failure = "Run failed"
        try:
            saved = assess(client, claim, thread_id, llm)
            decision = saved["decision"]
            amount = decision["payout"]
            if saved["status"] == "in progress":
                failure = "Payment failed"
                saved = (
                    client.post(path + "/pay", json={"amount": amount})
                    .raise_for_status()
                    .json()
                )
        except Exception:
            client.post(
                path + "/events", json=dict(thread_id=thread_id, message=failure)
            )
            raise
        return f"{claim_id} {decision['outcome']} ${amount:,.2f} ({saved['status']})"


def cli(claim_id: str | None) -> int:
    ids = [claim_id] if claim_id else waiting()
    if not ids:
        print("No waiting claims")
    failed = False
    for current in ids:
        try:
            print(run(current, str(uuid4())))
        except Exception as error:
            print(f"{current} failed ({type(error).__name__})")
            failed = True
    return int(failed)


def waiting() -> list[str]:
    with backend() as client:
        queue = client.get("/api/claims").raise_for_status().json()
    return [c["claim_id"] for c in queue if c["status"] == "waiting"]
