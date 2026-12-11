from unittest.mock import MagicMock

import pytest

from app import storage


@pytest.fixture
def db_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("POSTGRES_HOST", raising=False)
    monkeypatch.delenv("POSTGRES_PORT", raising=False)
    monkeypatch.setenv("POSTGRES_USER", "test-user")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test-password")
    monkeypatch.setenv("POSTGRES_DB", "test-db")


def test_get_connection_uses_env_vars_and_defaults(
    db_env: None, monkeypatch: pytest.MonkeyPatch
):
    fake_connect = MagicMock()
    monkeypatch.setattr(storage.psycopg, "connect", fake_connect)

    storage.get_connection()

    fake_connect.assert_called_once_with(
        host="postgres",
        port="5432",
        user="test-user",
        password="test-password",
        dbname="test-db",
    )


def test_get_connection_uses_custom_host_and_port(
    db_env: None, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("POSTGRES_HOST", "db.example")
    monkeypatch.setenv("POSTGRES_PORT", "6543")
    fake_connect = MagicMock()
    monkeypatch.setattr(storage.psycopg, "connect", fake_connect)

    storage.get_connection()

    assert fake_connect.call_args.kwargs["host"] == "db.example"
    assert fake_connect.call_args.kwargs["port"] == "6543"


def test_get_connection_missing_required_env_var_raises(
    db_env: None, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.delenv("POSTGRES_PASSWORD")
    monkeypatch.setattr(storage.psycopg, "connect", MagicMock())

    with pytest.raises(KeyError, match="POSTGRES_PASSWORD"):
        storage.get_connection()


def test_save_result_inserts_row_and_returns_id(monkeypatch: pytest.MonkeyPatch):
    conn = MagicMock()
    conn.__enter__.return_value = conn
    conn.execute.return_value.fetchone.return_value = (7,)
    monkeypatch.setattr(storage, "get_connection", lambda: conn)

    result_id = storage.save_result(
        {
            "word_count": 3,
            "character_count": 11,
            "sentence_count": 1,
            "unique_word_count": 2,
            "top_words": [("hi", 2), ("there", 1)],
        }
    )

    assert result_id == 7
    sql, params = conn.execute.call_args.args
    assert "INSERT INTO analysis_results" in sql
    assert params == (3, 11, 1, 2, '[["hi", 2], ["there", 1]]', "neutral")


def _row(result_id: int = 3):
    from datetime import datetime

    return (result_id, datetime(2026, 12, 1, 9, 30), 3, 11, 1, 2, '[["hi", 2]]', "positive")


def _conn_returning(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    conn = MagicMock()
    conn.__enter__.return_value = conn
    monkeypatch.setattr(storage, "get_connection", lambda: conn)
    return conn


def test_get_result_returns_dict_with_parsed_top_words(monkeypatch: pytest.MonkeyPatch):
    conn = _conn_returning(monkeypatch)
    conn.execute.return_value.fetchone.return_value = _row()

    result = storage.get_result(3)

    assert result["top_words"] == [["hi", 2]]
    assert result["sentiment"] == "positive"
    assert result["created_at"] == "2026-12-01T09:30:00"


def test_get_result_returns_none_when_missing(monkeypatch: pytest.MonkeyPatch):
    conn = _conn_returning(monkeypatch)
    conn.execute.return_value.fetchone.return_value = None

    assert storage.get_result(99) is None


def test_list_results_queries_newest_first(monkeypatch: pytest.MonkeyPatch):
    conn = _conn_returning(monkeypatch)
    conn.execute.return_value.fetchall.return_value = [_row(2), _row(1)]

    results = storage.list_results(5)

    assert [r["id"] for r in results] == [2, 1]
    sql, params = conn.execute.call_args.args
    assert "ORDER BY id DESC" in sql and params == (5,)
