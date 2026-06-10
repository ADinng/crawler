from unittest.mock import patch, MagicMock
import db


@patch.dict("os.environ", {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_upsert_feed_returns_id(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchone.return_value = (7,)

    result = db.upsert_feed("https://example.com/rss", "Example", 900)

    assert result == 7
    assert mock_cur.execute.called
    mock_conn.commit.assert_called_once()


@patch.dict("os.environ", {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_get_due_feeds_returns_rows(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchall.return_value = [(1, "https://example.com/rss", "Example", 900)]

    result = db.get_due_feeds()

    assert result == [(1, "https://example.com/rss", "Example", 900)]
    mock_conn.commit.assert_called_once()


@patch.dict("os.environ", {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_insert_inbox_item_returns_id(mock_connect):
    from datetime import datetime, timezone
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchone.return_value = (42,)

    dt = datetime(2024, 1, 15, tzinfo=timezone.utc)
    result = db.insert_inbox_item(1, "guid-1", "Title", "https://example.com", dt, "summary")

    assert result == 42
    mock_conn.commit.assert_called_once()


@patch.dict("os.environ", {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_insert_inbox_item_returns_none_on_duplicate(mock_connect):
    from datetime import datetime, timezone
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur
    mock_cur.fetchone.return_value = None  # ON CONFLICT DO NOTHING returns nothing

    dt = datetime(2024, 1, 15, tzinfo=timezone.utc)
    result = db.insert_inbox_item(1, "guid-existing", "Title", "https://example.com", dt, "")

    assert result is None


@patch.dict("os.environ", {"DATABASE_URL": "mock://db"})
@patch("db.psycopg2.connect")
def test_update_feed_last_fetched(mock_connect):
    mock_conn = MagicMock()
    mock_cur = MagicMock()
    mock_connect.return_value = mock_conn
    mock_conn.cursor.return_value = mock_cur

    db.update_feed_last_fetched(1)

    assert mock_cur.execute.called
    mock_conn.commit.assert_called_once()
