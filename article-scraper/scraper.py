import httpx
import trafilatura

_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; crawler/1.0)"}


def scrape_url(url):
    response = httpx.get(url, timeout=30, follow_redirects=True, headers=_HEADERS)
    response.raise_for_status()
    content = trafilatura.extract(response.text, include_comments=False, include_tables=False)
    if not content:
        raise ValueError(f"No content extracted from {url}")
    return content
