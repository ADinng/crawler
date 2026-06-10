from unittest.mock import patch, MagicMock

import db


@patch.dict("os.environ", {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_get_pending_items_returns_rows(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchall.return_value = [(1, "https://example.com/1"), (2, "https://example.com/2")]

    result = db.get_pending_items(batch_size=10)

    assert result == [(1, "https://example.com/1"), (2, "https://example.com/2")]
    mock_conn.commit.assert_called_once()


@patch.dict("os.environ", {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_mark_scraped_updates_status(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.mark_scraped(item_id=5, full_content="Full article text here.")

    mock_cur.execute.assert_called_once()
    args = mock_cur.execute.call_args[0]
    assert "scraped" in args[0]
    assert args[1][0] == "Full article text here."
    assert args[1][1] == 5
    mock_conn.commit.assert_called_once()


@patch.dict("os.environ", {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_mark_failed_increments_attempts(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.mark_failed(item_id=3)

    mock_cur.execute.assert_called_once()
    args = mock_cur.execute.call_args[0]
    assert "scrape_attempts" in args[0]
    assert args[1] == (3,)
    mock_conn.commit.assert_called_once()
