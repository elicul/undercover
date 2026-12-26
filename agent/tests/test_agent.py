import json
import runpy
import sys

import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main
from backend.main import app, instructions


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    assert main.model().model_name == "openai/gpt-6-luna"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"


def reply(outcome="approve", payout: float = 420):
    return AIMessage(
        content=json.dumps(
            dict(
                outcome=outcome,
                payout=payout,
                calculation="245 + 95 + 80",
                explanation="Covered. Receipts supplied.",
                section="3. Trip Delay",
            )
        )
    )


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAIMS_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(main, "backend", lambda: TestClient(app))
    with TestClient(app) as c:
        yield c


def command(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["agent", *args])
    with pytest.raises(SystemExit) as result:
        runpy.run_module("agent", run_name="__main__")
    return result.value.code


def test_cli(client, monkeypatch, capsys):
    path = "/api/claims/CLM-1001"

    def replies():
        events = client.get(path + "/events").json()
        assert len(events) == 3
        yield reply()
        yield AIMessage(content="invalid")
        yield reply("decline", 0)
        yield reply("refer", 0)
        yield reply("approve", 1000.01)
        for _ in range(21):
            yield reply()

    class Stub(GenericFakeChatModel):
        def _generate(self, messages, *args, **kwargs):
            assert messages[0].content == instructions()
            assert "previous_claims" in messages[1].text
            assert "12. Definitions" in messages[1].text
            return super()._generate(messages, *args, **kwargs)

    stub = Stub(messages=replies())
    monkeypatch.setattr(main, "model", lambda: stub)
    assert command(monkeypatch, "CLM-1001") == 0
    assert "CLM-1001 approve $420.00" in capsys.readouterr().out
    events = client.get(path + "/events").json()
    assert len({e["thread_id"] for e in events}) == 1
    assert events[-1]["message"] == "Simulated payment recorded"
    assert command(monkeypatch) == 1
    lines = capsys.readouterr().out.splitlines()
    queue = client.get("/api/claims").json()
    assert [line.split()[0] for line in lines] == [c["claim_id"] for c in queue[1:]]
    assert queue[1]["status"] == "waiting"
    assert queue[4]["status"] == "waiting for sign-off"
    assert command(monkeypatch) == 0
    assert command(monkeypatch) == 0
    assert "No waiting claims" in capsys.readouterr().out


def test_payment_failure(client, monkeypatch):
    post = TestClient.post

    def fail(self, url, **kwargs):
        if url.endswith("/pay"):
            raise httpx.ConnectError("offline")
        return post(self, url, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(TestClient, "post", fail)
        with pytest.raises(httpx.ConnectError):
            main.run("CLM-1001", "one", GenericFakeChatModel(messages=iter([reply()])))
    path = "/api/claims/CLM-1001"
    assert client.get(path).json()["decision"]["payout"] == 420
    assert client.post(path + "/pay", json={"amount": 420}).is_success
