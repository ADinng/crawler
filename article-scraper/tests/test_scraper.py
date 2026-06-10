import pytest
from unittest.mock import patch, MagicMock

import httpx

from scraper import scrape_url


@patch("scraper.trafilatura.extract")
@patch("scraper.httpx.get")
def test_scrape_url_returns_content(mock_get, mock_extract):
    mock_resp = MagicMock()
    mock_resp.text = "<html><body><article>Article content</article></body></html>"
    mock_resp.raise_for_status.return_value = None
    mock_get.return_value = mock_resp
    mock_extract.return_value = "Article content"

    result = scrape_url("https://example.com/article")

    mock_get.assert_called_once_with(
        "https://example.com/article",
        timeout=30,
        follow_redirects=True,
        headers={"User-Agent": "Mozilla/5.0 (compatible; crawler/1.0)"},
    )
    mock_extract.assert_called_once_with(
        mock_resp.text, include_comments=False, include_tables=False
    )
    assert result == "Article content"


@patch("scraper.trafilatura.extract")
@patch("scraper.httpx.get")
def test_scrape_url_raises_when_no_content_extracted(mock_get, mock_extract):
    mock_resp = MagicMock()
    mock_resp.text = "<html></html>"
    mock_resp.raise_for_status.return_value = None
    mock_get.return_value = mock_resp
    mock_extract.return_value = None

    with pytest.raises(ValueError, match="No content extracted"):
        scrape_url("https://example.com/empty")


@patch("scraper.httpx.get")
def test_scrape_url_propagates_http_errors(mock_get):
    mock_resp = MagicMock()
    mock_resp.raise_for_status.side_effect = httpx.HTTPStatusError(
        "404 Not Found", request=MagicMock(), response=MagicMock()
    )
    mock_get.return_value = mock_resp

    with pytest.raises(httpx.HTTPStatusError):
        scrape_url("https://example.com/notfound")
