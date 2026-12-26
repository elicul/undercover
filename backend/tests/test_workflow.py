from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from backend.main import app

PATH = "/api/claims/CLM-1001"
RUN = {"thread_id": "a"}


@pytest.mark.parametrize(
    ("outcome", "amount"),
    [
        ("approve", 999.99),
        ("approve", 1000),
        ("approve", 1000.01),
        ("decline", 0),
        ("refer", 0),
    ],
)
def test_workflow(tmp_path, monkeypatch, outcome, amount):
    monkeypatch.setenv("CLAIMS_DB", str(tmp_path / "test.db"))
    decision = dict(
        RUN,
        outcome=outcome,
        payout=amount,
        calculation="Total",
        explanation="Covered. Receipts supplied.",
        section="3",
    )
    with TestClient(app) as client:

        def pay(value):
            return client.post(PATH + "/pay", json={"amount": value}).status_code

        assert client.post(PATH + "/start", json=RUN).is_success
        assert client.post(PATH + "/start", json=RUN).status_code == 409
        assert pay(amount) == 409
        assert pay(1.001) == 422
        url = PATH + "/decision"
        for field in decision:
            body = decision.copy()
            del body[field]
            assert client.post(url, json=body).status_code == 422
        assert (
            client.post(url, json=dict(decision, payout=int(not amount))).status_code
            == 422
        )
        assert client.post(url, json=decision).is_success
        assert client.post(url, json=decision).status_code == 409
        if not amount:
            assert pay(1) == 409
            assert client.get(PATH).json()["status"] == "decided"
            return
        if amount > 1000:
            assert pay(1000) == pay(amount) == 409
            assert client.get(PATH).json()["paid"] is None
            assert client.post(PATH + "/sign-off").is_success
        assert pay(1) == 409
        with ThreadPoolExecutor(2) as pool:
            assert sorted(pool.map(pay, [amount, amount])) == [200, 409]
        assert pay(amount) == 409
    with TestClient(app) as restarted:
        record = restarted.get(PATH).json()
        assert record["decision"]["payout"] == record["paid"] == amount
        assert record["signed"] == (amount > 1000)
        assert record["status"] == "decided"


def test_operations():
    schema = app.openapi()
    ids = set()
    for path in schema["paths"].values():
        for op in path.values():
            assert op["operationId"] not in ids
            ids.add(op["operationId"])
            assert len(op["description"].splitlines()) == 1
            assert all(p["required"] for p in op.get("parameters", []))
            if "requestBody" in op:
                assert op["requestBody"]["required"]
