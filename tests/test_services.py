import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app.services.gateway as gateway
import app.services.storage_service as storage_service
from app.services.analysis import app as analysis_app
from app.services.preprocessing import app as preprocessing_app


def test_preprocessing_normalizes_text():
    response = TestClient(preprocessing_app).post("/preprocess", json={"text": "  a   b\n"})
    assert response.json() == {"text": "a b"}


def test_preprocessing_rejects_empty_text():
    assert TestClient(preprocessing_app).post("/preprocess", json={"text": " "}).status_code == 422


def test_analysis_returns_stats():
    body = TestClient(analysis_app).post("/analyze", json={"text": "Hello world. Hello again."}).json()
    assert body["word_count"] == 4
    assert body["sentiment"] == "neutral"
    assert body["top_words"][0] == ["hello", 2]


def test_storage_saves_result(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(storage_service, "init_db", lambda: None)
    monkeypatch.setattr(storage_service, "save_result", lambda r: 7)
    payload = {"word_count": 1, "character_count": 1, "sentence_count": 1,
               "unique_word_count": 1, "top_words": [["a", 1]]}
    with TestClient(storage_service.app) as client:
        assert client.post("/results", json=payload).json() == {"id": 7}


def test_gateway_chains_services(monkeypatch: pytest.MonkeyPatch):
    def fake_call(client, url, payload):
        if url.endswith("/preprocess"):
            return {"text": "clean"}
        if url.endswith("/analyze"):
            return {"word_count": 1}
        return {"id": 9}

    monkeypatch.setattr(gateway, "call", fake_call)
    body = TestClient(gateway.app).post("/analyze", json={"text": "x"}).json()
    assert body == {"id": 9, "word_count": 1}


def test_gateway_returns_502_when_upstream_fails():
    class DownClient:
        def post(self, url, json):
            raise httpx.ConnectError("down")

    with pytest.raises(HTTPException) as exc:
        gateway.call(DownClient(), "http://analysis:8000/analyze", {})
    assert exc.value.status_code == 502


def test_storage_get_result_and_404(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(storage_service, "init_db", lambda: None)
    monkeypatch.setattr(storage_service, "get_result",
                        lambda i: {"id": i} if i == 1 else None)
    monkeypatch.setattr(storage_service, "list_results", lambda limit: [{"id": 1}])
    with TestClient(storage_service.app) as client:
        assert client.get("/results/1").json() == {"id": 1}
        assert client.get("/results/2").status_code == 404
        assert client.get("/results").json() == [{"id": 1}]
        assert client.get("/results?limit=0").status_code == 422


def test_gateway_passes_through_retrieval_and_404(monkeypatch: pytest.MonkeyPatch):
    def fake_get(self, url, params=None):
        status = 404 if url.endswith("/results/2") else 200
        return httpx.Response(status, json={"id": 1}, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.Client, "get", fake_get)
    client = TestClient(gateway.app)
    assert client.get("/results/1").json() == {"id": 1}
    assert client.get("/results/2").status_code == 404
    assert client.get("/results").json() == {"id": 1}
