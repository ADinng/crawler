import os
from unittest.mock import patch, MagicMock

import db


@patch.dict(os.environ, {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_get_scraped_items_returns_rows(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchall.return_value = [
        (1, "Title", "https://example.com", "article content"),
    ]

    result = db.get_scraped_items(batch_size=5)

    assert result == [(1, "Title", "https://example.com", "article content")]
    mock_conn.commit.assert_called_once()


@patch.dict(os.environ, {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_get_scraped_items_uses_for_update_skip_locked(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchall.return_value = []

    db.get_scraped_items(batch_size=5)

    sql = mock_cur.execute.call_args[0][0]
    assert "FOR UPDATE SKIP LOCKED" in sql


@patch.dict(os.environ, {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_write_processed_item_inserts_row(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.write_processed_item(
        inbox_item_id=1,
        summary="Test summary",
        key_insights=["insight1"],
        tags=["devops"],
        career_score=4,
        life_fit_score=3,
        curiosity_score=5,
        routing="thinking_vault",
        vault_file_path="/vault/2026-06-11-test.md",
        llm_model="claude-haiku-4-5-20251001",
        llm_reasoning="Highly relevant",
    )

    mock_cur.execute.assert_called_once()
    sql, args = mock_cur.execute.call_args[0]
    assert "INSERT INTO processed_items" in sql
    assert args[0] == 1               # inbox_item_id
    assert args[4] == 4               # career_score
    assert args[7] == "thinking_vault"  # routing
    assert args[2] == '["insight1"]'  # key_insights JSON-serialized
    assert args[3] == '["devops"]'    # tags JSON-serialized
    mock_conn.commit.assert_called_once()


@patch.dict(os.environ, {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_mark_ai_processed_updates_status(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.mark_ai_processed(item_id=7)

    mock_cur.execute.assert_called_once()
    sql, args = mock_cur.execute.call_args[0]
    assert "ai_processed" in sql
    assert args == (7,)
    mock_conn.commit.assert_called_once()
