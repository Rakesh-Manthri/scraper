import datetime
import json
import os
import re
import time
from typing import Optional
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from pydantic import BaseModel, Field, HttpUrl

USER_AGENT = "FlyRankInternshipA9/1.0 (+https://github.com/yourusername/scraper)"
TIMEOUT_SEC = 5
POLITE_DELAY_SEC = 0.5

RATING_MAP = {
    "One": 1,
    "Two": 2,
    "Three": 3,
    "Four": 4,
    "Five": 5,
}

# Global counters for run reporting
metrics = {
    "pages_fetched_network": 0,
    "cache_hits": 0,
    "failed_pages": 0,
    "failed_urls": [],
}


class BookRecord(BaseModel):
    title: str = Field(min_length=1)
    product_url: HttpUrl
    price_text: str
    price_gbp: float = Field(gt=0)
    availability_text: str
    rating_text: str
    rating_num: int = Field(ge=1, le=5)
    description: Optional[str] = None
    source_page: HttpUrl
    fetched_at: str


def fetch_with_cache(url: str, cache_filename: str) -> tuple[str, bool]:
    """Fetches a URL with local cache support, single retry for 5xx/timeouts, and metric tracking."""
    cache_path = os.path.join("cache", cache_filename)

    # 1. Check local cache
    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            content = f.read()
        metrics["cache_hits"] += 1
        return content, True

    # Helper function for HTTP GET
    def _do_fetch():
        time.sleep(POLITE_DELAY_SEC)
        headers = {"User-Agent": USER_AGENT}
        return requests.get(url, headers=headers, timeout=TIMEOUT_SEC)

    # 2. Network fetch with 1-time retry for timeouts or 5xx
    response = None
    try:
        response = _do_fetch()
    except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
        print(f"WARN: Initial fetch failed for {url} ({e}). Retrying once after 1s...")
        time.sleep(1.0)
        response = _do_fetch()

    # Check status code rules
    if response.status_code != 200:
        if response.status_code >= 500:
            print(f"WARN: Server error {response.status_code} for {url}. Retrying once...")
            time.sleep(1.0)
            response = _do_fetch()

        if response.status_code != 200:
            raise RuntimeError(f"HTTP Error Status {response.status_code} for {url}")

    # Success: Save to cache
    html = response.text
    metrics["pages_fetched_network"] += 1
    os.makedirs("cache", exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as f:
        f.write(html)

    return html, False


def discover_books(start_url: str, max_pages: int = 3) -> tuple[list[dict], int]:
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

    seen_urls = set()
    unique_items = []
    for item in items:
        if item["product_url"] not in seen_urls:
            seen_urls.add(item["product_url"])
            unique_items.append(item)

    return unique_items, pages_crawled


def extract_raw_book(product_url: str, source_page: str, index: int) -> dict:
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]", "_", product_url.split("/")[-2])
    cache_file = f"book-{index:02d}-{safe_slug}.html"

    html, _ = fetch_with_cache(product_url, cache_file)
    soup = BeautifulSoup(html, "html.parser")

    title_el = soup.select_one(".product_main h1")
    title = title_el.get_text(strip=True) if title_el else "Unknown"

    price_el = soup.select_one(".product_main p.price_color")
    price_text = price_el.get_text(strip=True) if price_el else ""

    avail_el = soup.select_one(".product_main p.instock.availability")
    availability_text = avail_el.get_text(strip=True) if avail_el else ""

    rating_el = soup.select_one(".product_main p.star-rating")
    rating_text = "None"
    if rating_el:
        classes = rating_el.get("class", [])
        for c in classes:
            if c != "star-rating":
                rating_text = c
                break

    desc_el = soup.select_one("#product_description ~ p")
    description = desc_el.get_text(strip=True) if desc_el else None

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


def clean_and_normalize(raw_record: dict) -> tuple[Optional[dict], Optional[dict]]:
    try:
        price_match = re.search(r"[\d.]+", raw_record.get("price_text", ""))
        price_gbp = float(price_match.group(0)) if price_match else 0.0

        rating_text = raw_record.get("rating_text", "")
        rating_num = RATING_MAP.get(rating_text, 0)

        candidate = {
            **raw_record,
            "price_gbp": price_gbp,
            "rating_num": rating_num,
        }

        validated = BookRecord(**candidate)
        return json.loads(validated.model_dump_json()), None

    except Exception as e:
        return None, {
            "record": raw_record,
            "error": str(e)
        }


def generate_run_report(start_time: float, catalogue_pages: int, urls_discovered: int, valid_count: int, invalid_count: int):
    os.makedirs("output", exist_ok=True)
    end_time = time.time()

    report = {
        "start_time": datetime.datetime.fromtimestamp(start_time, tz=datetime.timezone.utc).isoformat(),
        "duration_seconds": round(end_time - start_time, 2),
        "catalogue_pages_discovered": catalogue_pages,
        "urls_discovered": urls_discovered,
        "pages_fetched_network": metrics["pages_fetched_network"],
        "cache_hits": metrics["cache_hits"],
        "valid_records": valid_count,
        "invalid_records": invalid_count,
        "failed_pages": metrics["failed_pages"],
        "errors": metrics["failed_urls"],
    }

    with open(os.path.join("output", "run-report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    return report


if __name__ == "__main__":
    start_timestamp = time.time()
    start_catalogue = "https://books.toscrape.com/catalogue/page-1.html"

    print("--- Stage 2: Discovering Links ---")
    book_targets, catalogue_pages_count = discover_books(start_catalogue, max_pages=3)

    # --- Stage 5 Failure Drill: Inject one deliberately broken URL ---
    fake_broken_target = {
        "product_url": "https://books.toscrape.com/catalogue/broken-page-test_9999/index.html",
        "source_page": start_catalogue
    }
    book_targets.append(fake_broken_target)

    print(f"Total targets (including 1 injected broken target): {len(book_targets)}")

    print("\n--- Stage 3 & 5: Extracting Records with Failure Resilience ---")
    raw_records = []
    for idx, target in enumerate(book_targets, start=1):
        try:
            record = extract_raw_book(target["product_url"], target["source_page"], idx)
            raw_records.append(record)
        except Exception as e:
            print(f"FAILED [Target #{idx}]: {target['product_url']} - Error: {e}")
            metrics["failed_pages"] += 1
            metrics["failed_urls"].append({
                "url": target["product_url"],
                "error": str(e)
            })

    print("\n--- Stage 4: Cleaning & Validating ---")
    valid_records = []
    error_records = []

    for raw in raw_records:
        valid, err = clean_and_normalize(raw)
        if valid:
            valid_records.append(valid)
        else:
            error_records.append(err)

    # Store valid records
    os.makedirs("output", exist_ok=True)
    unique_books = {b["product_url"]: b for b in valid_records}
    final_books = list(unique_books.values())

    with open(os.path.join("output", "books.json"), "w", encoding="utf-8") as f:
        json.dump(final_books, f, indent=2, ensure_ascii=False)

    with open(os.path.join("output", "errors.json"), "w", encoding="utf-8") as f:
        json.dump(error_records, f, indent=2, ensure_ascii=False)

    # Stage 5: Generate Final Run Report
    report = generate_run_report(
        start_time=start_timestamp,
        catalogue_pages=catalogue_pages_count,
        urls_discovered=len(book_targets) - 1,  # exclude the injected fake
        valid_count=len(final_books),
        invalid_count=len(error_records)
    )

    print("\n=== RUN REPORT SUMMARY ===")
    print(json.dumps(report, indent=2))