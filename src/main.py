import datetime
import os
import re
import time
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

USER_AGENT = "FlyRankInternshipA9/1.0 (+https://github.com/yourusername/scraper)"
TIMEOUT_SEC = 5
POLITE_DELAY_SEC = 0.5


def fetch_with_cache(url: str, cache_filename: str) -> tuple[str, bool]:
    cache_path = os.path.join("cache", cache_filename)

    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            content = f.read()
        return content, True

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

    return html, False


def discover_books(start_url: str, max_pages: int = 3) -> list[dict]:
    """Returns a list of dicts with 'product_url' and 'source_page'."""
    items = []
    current_url = start_url
    pages_crawled = 0

    while current_url and pages_crawled < max_pages:
        pages_crawled += 1
        cache_name = f"catalogue-page-{pages_crawled}.html"
        html, _ = fetch_with_cache(current_url, cache_name)
        soup = BeautifulSoup(html, "html.parser")

        book_anchors = soup.select("article.product_pod h3 a")
        for anchor in book_anchors:
            href = anchor.get("href")
            if href:
                abs_url = urljoin(current_url, href)
                items.append({
                    "product_url": abs_url,
                    "source_page": current_url
                })

        next_button = soup.select_one("li.next a")
        if next_button and next_button.get("href"):
            current_url = urljoin(current_url, next_button.get("href"))
        else:
            current_url = None

    # Deduplicate keeping source_page mapping
    seen_urls = set()
    unique_items = []
    for item in items:
        if item["product_url"] not in seen_urls:
            seen_urls.add(item["product_url"])
            unique_items.append(item)

    return unique_items


def extract_raw_book(product_url: str, source_page: str, index: int) -> dict:
    """Fetches a detail page and extracts the 8 raw text fields."""
    # Sanitize URL for filename
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "_", product_url.split("/")[-2])
    cache_file = f"book-{index:02d}-{safe_slug}.html"

    html, _ = fetch_with_cache(product_url, cache_file)
    soup = BeautifulSoup(html, "html.parser")

    # Title
    title_el = soup.select_one(".product_main h1")
    title = title_el.get_text(strip=True) if title_el else "Unknown"

    # Price Text
    price_el = soup.select_one(".product_main p.price_color")
    price_text = price_el.get_text(strip=True) if price_el else ""

    # Availability Text
    avail_el = soup.select_one(".product_main p.instock.availability")
    availability_text = avail_el.get_text(strip=True) if avail_el else ""

    # Star Rating Text (Extract class name like 'Three')
    rating_el = soup.select_one(".product_main p.star-rating")
    rating_text = "None"
    if rating_el:
        classes = rating_el.get("class", [])
        for c in classes:
            if c != "star-rating":
                rating_text = c
                break

    # Description (Optional)
    desc_el = soup.select_one("#product_description ~ p")
    description = desc_el.get_text(strip=True) if desc_el else None

    # Timestamp
    fetched_at = datetime.datetime.now(datetime.timezone.utc).isoformat()

    return {
        "title": title,
        "product_url": product_url,
        "price_text": price_text,
        "availability_text": availability_text,
        "rating_text": rating_text,
        "description": description,
        "source_page": source_page,
        "fetched_at": fetched_at,
    }


if __name__ == "__main__":
    start_catalogue = "https://books.toscrape.com/catalogue/page-1.html"

    print("--- Stage 2: Discovering Links ---")
    book_targets = discover_books(start_catalogue, max_pages=3)
    print(f"Discovered {len(book_targets)} unique book targets.")

    print("\n--- Stage 3: Extracting Raw Records ---")
    raw_records = []
    for idx, target in enumerate(book_targets, start=1):
        record = extract_raw_book(target["product_url"], target["source_page"], idx)
        raw_records.append(record)

    print(f"\nSummary: detail_pages={len(raw_records)}")
    print("\nSample Complete Raw Record:")
    import json
    print(json.dumps(raw_records[0], indent=2))