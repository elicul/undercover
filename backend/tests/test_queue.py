from fastapi.testclient import TestClient

from backend.main import app
from backend.store import DATA, database, read


def test_queue(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAIMS_DB", str(tmp_path / "test.db"))
    with TestClient(app) as client:
        queue = client.get("/api/claims").json()
        assert len(queue) == 25
        for row, original in zip(queue, read("claims.json"), strict=True):
            assert row["status"] == "waiting"
            assert row["claim_id"] == original["claim_id"]
            c = client.get("/api/claims/" + row["claim_id"]).json()
            original.pop("status")
            assert original.items() <= c.items()
            assert c["policy"]["policy_id"] == c["policy_id"]
            assert c["customer"]["customer_id"] == c["customer_id"]
            assert c["plan"]["plan"] == c["policy"]["plan"]
        assert client.get("/api/claims/missing").status_code == 404
        assert client.get("/api/policy-wording").json() == (
            DATA / "policy_wording.md"
        ).read_text(encoding="utf-8")
        with database() as db:
            db.execute("UPDATE claims SET status='decided' WHERE position=0")
    with TestClient(app) as client:
        queue = client.get("/api/claims").json()
        assert len(queue) == 25
        assert queue[0]["status"] == "decided"
