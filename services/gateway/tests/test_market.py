"""Market endpoints with the database mocked (no containers needed)."""
from contextlib import contextmanager

from fastapi.testclient import TestClient

from app import db
from app.main import app

client = TestClient(app)


@contextmanager
def fake_connect():
    yield object()


def test_not_ready_when_tables_are_empty(monkeypatch):
    monkeypatch.setattr(db, "connect", fake_connect)
    monkeypatch.setattr(db, "market_meta", lambda conn: {})
    for path in ("overview", "skills", "roles", "skills/Python"):
        answer = client.get(f"/api/market/{path}")
        assert answer.status_code == 503 and answer.json()["error"]["code"] == "market_not_ready"


def test_skills_list_has_api_fields_and_shares(monkeypatch):
    row = {"name": "Python", "demand": 64, "share": 0.22, "growth": 0.05, "supply": 210, "supply_share": 0.3, "gap_index": 0.8}
    monkeypatch.setattr(db, "connect", fake_connect)
    monkeypatch.setattr(db, "market_meta", lambda conn: {"updated_at": "x"})
    monkeypatch.setattr(db, "latest_year", lambda conn: 2026)
    monkeypatch.setattr(db, "latest_quarter", lambda conn: "2026-Q4")
    monkeypatch.setattr(db, "period_rows", lambda *a: (1, [row]))
    body = client.get("/api/market/skills?sort=gap").json()
    assert body["quarter"] == "2026" and body["items"][0]["gap_index"] == 0.8 and body["items"][0]["demand_share"] == 0.22
    assert client.get("/api/market/skills?sort=bogus").status_code == 400
