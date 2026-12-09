"""Gateway search proxy: the search service is mocked, so no containers are needed.

Run inside the gateway image: pip install pytest && python -m pytest tests
"""
import httpx
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


class FakeAnswer:
    def __init__(self, status_code, data):
        self.status_code = status_code
        self._data = data

    def json(self):
        return self._data


def test_search_forwards_body_and_answer(monkeypatch):
    seen = {}

    def fake_request(method, url, **kwargs):
        seen.update(method=method, url=url, json=kwargs.get("json"))
        return FakeAnswer(200, {"results": [], "took_ms": 1})

    monkeypatch.setattr(httpx, "request", fake_request)
    answer = client.post("/api/search", json={"query": "python", "top_k": 5})
    assert answer.status_code == 200 and answer.json()["took_ms"] == 1
    assert seen["method"] == "POST" and seen["url"].endswith("/search") and seen["json"]["top_k"] == 5


def test_search_keeps_error_status(monkeypatch):
    error = {"error": {"code": "unknown_ranker", "message": "x"}}
    monkeypatch.setattr(httpx, "request", lambda *a, **k: FakeAnswer(400, error))
    answer = client.post("/api/search", json={"query": "python", "ranker": "nope"})
    assert answer.status_code == 400 and answer.json() == error


def test_search_down_is_503(monkeypatch):
    def down(*a, **k):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "request", down)
    answer = client.get("/api/rankers")
    assert answer.status_code == 503 and answer.json()["error"]["code"] == "search_unavailable"


def test_feedback_rejects_bad_label():
    body = {"search_id": "s_1", "resume_id": "a" * 64, "label": "maybe"}
    assert client.post("/api/feedback", json=body).status_code == 400
