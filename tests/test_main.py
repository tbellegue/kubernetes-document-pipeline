from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

import app.main
from app.main import app as fastapi_app

client = TestClient(fastapi_app)


@pytest.fixture(autouse=True)
def mock_db(monkeypatch: pytest.MonkeyPatch) -> dict[str, MagicMock]:
    # Replace the database functions used by app.main so no test needs PostgreSQL.
    mocks = {
        "init_db": MagicMock(),
        "save_result": MagicMock(return_value=42),
    }
    monkeypatch.setattr(app.main, "init_db", mocks["init_db"])
    monkeypatch.setattr(app.main, "save_result", mocks["save_result"])
    return mocks


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    assert "message" in response.json()

def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_startup_calls_init_db(mock_db: dict[str, MagicMock]):
    # Using TestClient as a context manager runs the app's startup code.
    with TestClient(fastapi_app):
        pass
    mock_db["init_db"].assert_called_once_with()


def test_analyze_valid_text(mock_db: dict[str, MagicMock]):
    response = client.post(
        "/analyze",
        json={"text": "  The cat sat.\n\nThe dog ran!  Did the cat see?  "},
    )
    assert response.status_code == 200
    assert response.json() == {
        "id": 42,
        "word_count": 10,
        "character_count": 42,
        "sentence_count": 3,
        "unique_word_count": 7,
        "top_words": [["the", 3], ["cat", 2], ["did", 1], ["dog", 1], ["ran", 1]],
    }
    mock_db["save_result"].assert_called_once_with(
        {
            "word_count": 10,
            "character_count": 42,
            "sentence_count": 3,
            "unique_word_count": 7,
            "top_words": [("the", 3), ("cat", 2), ("did", 1), ("dog", 1), ("ran", 1)],
        }
    )


def test_analyze_empty_text_returns_422(mock_db: dict[str, MagicMock]):
    response = client.post("/analyze", json={"text": ""})
    assert response.status_code == 422
    mock_db["save_result"].assert_not_called()


def test_analyze_whitespace_only_text_returns_422():
    response = client.post("/analyze", json={"text": "   \n\t "})
    assert response.status_code == 422


def test_analyze_missing_text_field_returns_422():
    response = client.post("/analyze", json={})
    assert response.status_code == 422
