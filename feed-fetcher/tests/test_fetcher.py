import pytest
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

from fetcher import parse_entry_guid, parse_entry_published, fetch_feed, run_fetch_cycle


def test_parse_entry_guid_uses_id():
    entry = {"id": "guid-123", "link": "https://example.com"}
    assert parse_entry_guid(entry) == "guid-123"


def test_parse_entry_guid_falls_back_to_link():
    entry = {"link": "https://example.com/article"}
    assert parse_entry_guid(entry) == "https://example.com/article"


def test_parse_entry_guid_returns_empty_when_neither():
    assert parse_entry_guid({}) == ""


def test_parse_entry_published_uses_published_parsed():
    entry = {"published_parsed": (2024, 1, 15, 10, 30, 0, 0, 0, 0)}
    result = parse_entry_published(entry)
    assert result == datetime(2024, 1, 15, 10, 30, 0, tzinfo=timezone.utc)


def test_parse_entry_published_falls_back_to_now():
    entry = {}
    result = parse_entry_published(entry)
    assert isinstance(result, datetime)
    assert result.tzinfo is not None


@patch("fetcher.update_feed_last_fetched")
@patch("fetcher.insert_inbox_item")
@patch("fetcher.feedparser.parse")
def test_fetch_feed_inserts_new_entries(mock_parse, mock_insert, mock_update):
    mock_insert.return_value = 1
    mock_parse.return_value = MagicMock(
        entries=[
            {
                "id": "guid-1",
                "title": "Article 1",
                "link": "https://example.com/1",
                "published_parsed": (2024, 1, 15, 0, 0, 0, 0, 0, 0),
                "summary": "A summary",
            }
        ]
    )

    count = fetch_feed(feed_id=1, url="https://example.com/rss")

    assert count == 1
    mock_insert.assert_called_once_with(
        1,
        "guid-1",
        "Article 1",
        "https://example.com/1",
        datetime(2024, 1, 15, tzinfo=timezone.utc),
        "A summary",
    )
    mock_update.assert_called_once_with(1)


@patch("fetcher.update_feed_last_fetched")
@patch("fetcher.insert_inbox_item")
@patch("fetcher.feedparser.parse")
def test_fetch_feed_skips_duplicates(mock_parse, mock_insert, mock_update):
    mock_insert.return_value = None  # already exists
    mock_parse.return_value = MagicMock(
        entries=[{"id": "guid-dup", "link": "https://example.com/dup", "summary": ""}]
    )

    count = fetch_feed(feed_id=1, url="https://example.com/rss")

    assert count == 0
    mock_update.assert_called_once_with(1)


@patch("fetcher.fetch_feed")
@patch("fetcher.get_due_feeds")
def test_run_fetch_cycle_processes_due_feeds(mock_due, mock_fetch):
    mock_due.return_value = [(1, "https://a.com/rss", "A", 900), (2, "https://b.com/rss", "B", 900)]
    mock_fetch.return_value = 3

    run_fetch_cycle()

    assert mock_fetch.call_count == 2
    mock_fetch.assert_any_call(feed_id=1, url="https://a.com/rss")
    mock_fetch.assert_any_call(feed_id=2, url="https://b.com/rss")


@patch("fetcher.fetch_feed")
@patch("fetcher.get_due_feeds")
def test_run_fetch_cycle_continues_on_error(mock_due, mock_fetch):
    mock_due.return_value = [(1, "https://bad.com/rss", "Bad", 900), (2, "https://ok.com/rss", "OK", 900)]
    mock_fetch.side_effect = [Exception("timeout"), 2]

    run_fetch_cycle()  # should not raise

    assert mock_fetch.call_count == 2


@patch("fetcher.update_feed_last_fetched")
@patch("fetcher.feedparser.parse")
def test_fetch_feed_raises_on_bozo_feed(mock_parse, mock_update):
    mock_parse.return_value = MagicMock(entries=[], bozo=True, bozo_exception=Exception("bad xml"))

    with pytest.raises(ValueError, match="Feed parse error"):
        fetch_feed(feed_id=1, url="https://example.com/bad-rss")

    mock_update.assert_not_called()
