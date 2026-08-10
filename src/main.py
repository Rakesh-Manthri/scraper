import os
import time
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

USER_AGENT = "FlyRankInternshipA9/1.0 (+https://github.com/yourusername/scraper)"
TIMEOUT_SEC = 5
POLITE_DELAY_SEC = 0.5


def fetch_with_cache(url: str, cache_filename: str) -> tuple[str, bool]:
    """Fetches a URL with custom headers/timeout or reads from disk cache.
    Returns a tuple of (html_content, was_cache_hit).
    """
    cache_path = os.path.join("cache", cache_filename)

    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            content = f.read()
        print(f"CACHE HIT [{cache_filename}] - Size: {len(content)} bytes")
        return content, True

    # Throttle before making network request
    time.sleep(POLITE_DELAY_SEC)

    headers = {"User-Agent": USER_AGENT}
    try:
        response = requests.get(url, headers=headers, timeout=TIMEOUT_SEC)
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Network error fetching {url}: {e}")

    if response.status_code != 200:
        raise RuntimeError(f"HTTP Error Status {response.status_code} for {url}")

    html = response.text
    os.makedirs("cache", exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"FETCH [{url}] - Size: {len(html)} bytes")
    return html, False


def discover_books(start_url: str, max_pages: int = 3) -> tuple[list[str], int]:
    """Crawls up to max_pages starting from start_url and extracts absolute book URLs."""
    discovered_urls = []
    current_url = start_url
    pages_crawled = 0

    while current_url and pages_crawled < max_pages:
        pages_crawled += 1
        cache_name = f"catalogue-page-{pages_crawled}.html"
        
        html, _ = fetch_with_cache(current_url, cache_name)
        soup = BeautifulSoup(html, "html.parser")

        # 1. Extract book links on current page
        book_anchors = soup.select("article.product_pod h3 a")
        for anchor in book_anchors:
            href = anchor.get("href")
            if href:
                # Always resolve absolute URL using urljoin
                abs_url = urljoin(current_url, href)
                discovered_urls.append(abs_url)

        # 2. Find "next" page link
        next_button = soup.select_one("li.next a")
        if next_button and next_button.get("href"):
            current_url = urljoin(current_url, next_button.get("href"))
        else:
            current_url = None

    # Deduplicate while preserving order
    unique_urls = list(dict.fromkeys(discovered_urls))
    return unique_urls, pages_crawled


if __name__ == "__main__":
    start_catalogue = "https://books.toscrape.com/catalogue/page-1.html"
    
    print("--- Crawling Catalogue Pages ---")
    urls, total_pages = discover_books(start_catalogue, max_pages=3)

    print("\n--- Discovery Summary ---")
    print(f"catalogue_pages={total_pages}")
    print(f"discovered={len(urls)}")
    print(f"unique_urls={len(set(urls))}")