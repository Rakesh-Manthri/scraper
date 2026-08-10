# The Polite Scraper — Books to Scrape Pipeline

A production-grade, polite web scraping pipeline built in Python. It crawls catalogue pages from the Books to Scrape practice sandbox, extracts raw detail fields, normalizes prices and ratings, validates every record against a Pydantic schema, handles failures gracefully, and outputs an execution report.

---

## 🎯 Target Classification
* **Target Site:** [Books to Scrape](https://books.toscrape.com/)
* **Scope:** First 3 catalogue pages (60 unique book detail pages).
* **Robots.txt Check:** Requested `https://books.toscrape.com/robots.txt` $\rightarrow$ returned `404 Not Found`.
* **Permission & Intent:** Books to Scrape is explicitly hosted as a practice sandbox for web scraping.
* **Target Statement:** *"I will not reuse this code on another site without checking its rules and terms first."*

---

## 🛠️ Stack & Politeness Rules
* **Language/Lane:** Python 3.10+ (Requests, BeautifulSoup4, Pydantic v2)
* **Custom User-Agent:** `FlyRankInternshipA9/1.0 (+https://github.com/yourusername/scraper)`
* **Polite Delay:** Minimum $500\text{ ms}$ delay between non-cached network requests.
* **Timeout:** $5\text{-second}$ timeout on all HTTP calls to prevent process hanging.
* **Disk Caching:** HTML pages are cached in `cache/` during development to prevent redundant network traffic.

---

## 🚀 How to Run (Under 5 Minutes)

```bash
# 1. Clone repository
git clone [https://github.com/yourusername/scraper.git](https://github.com/yourusername/scraper.git)
cd scraper

# 2. Create virtual environment & install dependencies
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Execute the pipeline
python src/main.py
```

## Output files will be generated in output/:

* output/books.json: 60 schema-validated, deduplicated book records.

* output/errors.json: Log of invalid records or validation failures.

* output/run-report.json: Detailed execution summary report.

## 📊 Run Report Evidence (output/run-report.json)

```JSON
{
  "start_time": "2026-08-10T06:19:50.198415+00:00",
  "duration_seconds": 3.1,
  "catalogue_pages_discovered": 3,
  "urls_discovered": 60,
  "pages_fetched_network": 0,
  "cache_hits": 63,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 1,
  "errors": [
    {
      "url": "https://books.toscrape.com/catalogue/broken-page-test_9999/index.html",
      "error": "HTTP Error Status 404 for https://books.toscrape.com/catalogue/broken-page-test_9999/index.html"
    }
  ]
}
```

## Why No Browser Was Needed
The data is already present in the raw static HTML the server sends, so running a headless browser would only add memory and CPU cost without any benefit.

## ⚠️ Honest Limitations
Static Selector Dependency: The extractor relies on CSS selectors specific to Books to Scrape structure (.product_main h1, p.price_color). A redesign of the site markup will break raw field extraction.

## 🛡️ Ethics Note
Always look for an official API before writing a scraper. Never bypass authentication, paywalls, CAPTCHAs, or rate-limiting blocks, and collect only the data strictly necessary for your application.