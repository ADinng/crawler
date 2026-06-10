import pytest
from config import load_feeds


def test_load_feeds_returns_list(tmp_path):
    f = tmp_path / "feeds.yaml"
    f.write_text(
        "feeds:\n"
        "  - url: https://example.com/rss\n"
        "    name: Example\n"
        "    interval_secs: 600\n"
    )
    result = load_feeds(str(f))
    assert len(result) == 1
    assert result[0]["url"] == "https://example.com/rss"
    assert result[0]["name"] == "Example"
    assert result[0]["interval_secs"] == 600


def test_load_feeds_interval_optional(tmp_path):
    f = tmp_path / "feeds.yaml"
    f.write_text("feeds:\n  - url: https://example.com/rss\n    name: Example\n")
    result = load_feeds(str(f))
    assert result[0].get("interval_secs") is None


def test_load_feeds_empty(tmp_path):
    f = tmp_path / "feeds.yaml"
    f.write_text("feeds: []\n")
    assert load_feeds(str(f)) == []
