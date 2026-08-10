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

# Map rating text to integers
RATING_MAP = {
    "One": 1,
    "Two": 2,
    "Three": 3,
    "Four": 4,
    "Five": 5,
}


# --- Stage 4: Pydantic Schema ---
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


# --- Stage 1 & 2: Fetching & Discovery ---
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

    return unique_items


# --- Stage 3: Raw Extraction ---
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


# --- Stage 4: Cleaning & Validation ---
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


def store_records(valid_records: list[dict], error_records: list[dict]):
    os.makedirs("output", exist_ok=True)

    unique_books = {}
    for book in valid_records:
        unique_books[book["product_url"]] = book

    final_books = list(unique_books.values())

    with open(os.path.join("output", "books.json"), "w", encoding="utf-8") as f:
        json.dump(final_books, f, indent=2, ensure_ascii=False)

    with open(os.path.join("output", "errors.json"), "w", encoding="utf-8") as f:
        json.dump(error_records, f, indent=2, ensure_ascii=False)

    return len(final_books), len(error_records)


# --- Execution Block ---
if __name__ == "__main__":
    start_catalogue = "https://books.toscrape.com/catalogue/page-1.html"

    print("--- Stage 2: Discovering Links ---")
    book_targets = discover_books(start_catalogue, max_pages=3)

    print("\n--- Stage 3: Extracting Raw Records ---")
    raw_records = []
    for idx, target in enumerate(book_targets, start=1):
        record = extract_raw_book(target["product_url"], target["source_page"], idx)
        raw_records.append(record)

    print("\n--- Stage 4: Cleaning, Validating & Storing ---")
    valid_records = []
    error_records = []

    for raw in raw_records:
        valid, err = clean_and_normalize(raw)
        if valid:
            valid_records.append(valid)
        else:
            error_records.append(err)

    stored_count, error_count = store_records(valid_records, error_records)

    print(f"Stored valid records: {stored_count}")
    print(f"Errors captured: {error_count}")