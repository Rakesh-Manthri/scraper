import os
import requests

USER_AGENT = "FlyRankInternshipA9/1.0 (+https://github.com/yourusername/scraper)"
TIMEOUT_SEC = 5


def fetch_with_cache(url: str, cache_filename: str) -> str:
    """Fetches a URL with custom headers and timeout, or reads from local disk cache."""
    cache_path = os.path.join("cache", cache_filename)

    # 1. Check local cache first
    if os.path.exists(cache_path):
        with open(cache_path, "r", encoding="utf-8") as f:
            content = f.read()
        print(f"CACHE HIT [{cache_filename}] - Size: {len(content)} bytes")
        return content

    # 2. Cache miss -> Fetch over network
    headers = {"User-Agent": USER_AGENT}

    try:
        response = requests.get(url, headers=headers, timeout=TIMEOUT_SEC)
    except requests.exceptions.RequestException as e:
        raise RuntimeError(f"Network error fetching {url}: {e}")

    # 3. Check status code
    if response.status_code != 200:
        raise RuntimeError(f"HTTP Error Status {response.status_code} for {url}")

    html = response.text

    # 4. Save to cache
    os.makedirs("cache", exist_ok=True)
    with open(cache_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"FETCH [{url}] - Size: {len(html)} bytes")
    return html


if __name__ == "__main__":
    target_url = "https://books.toscrape.com/catalogue/page-1.html"
    cache_file = "catalogue-page-1.html"

    print("--- First Run ---")
    fetch_with_cache(target_url, cache_file)

    print("\n--- Second Run ---")
    fetch_with_cache(target_url, cache_file)