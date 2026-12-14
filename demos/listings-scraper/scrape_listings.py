"""Polite scraper for public listing pages (demo target: books.toscrape.com, a public practice site).
Collects title, price, rating, availability and URL from every listing page, follows pagination,
waits between requests, retries on errors and writes CSV + XLSX.  pip install requests beautifulsoup4 openpyxl
"""
import csv, re, time, random, requests
from urllib.parse import urljoin
from bs4 import BeautifulSoup
START = "https://books.toscrape.com/catalogue/page-1.html"
HEAD = {"User-Agent": "Mozilla/5.0 (data collection for client; contact via Freelancer)"}
RATING = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

def get(url, tries=3):
    for i in range(tries):
        try:
            r = requests.get(url, headers=HEAD, timeout=20)
            if r.status_code == 200:
                return r.content.decode("utf-8", "replace")
        except requests.RequestException:
            pass
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"failed: {url}")

def scrape(start=START, max_pages=None):
    rows, url, page = [], start, 0
    while url and (max_pages is None or page < max_pages):
        soup = BeautifulSoup(get(url), "html.parser"); page += 1
        for art in soup.select("article.product_pod"):
            a = art.h3.a
            rows.append({
                "title": a["title"].strip(),
                "price_gbp": float(re.sub(r"[^0-9.]", "", art.select_one(".price_color").text)),
                "rating": RATING.get(art.select_one("p.star-rating")["class"][1], None),
                "in_stock": "In stock" in art.select_one(".availability").text,
                "url": urljoin(url, a["href"]),
                "source_page": page,
            })
        nxt = soup.select_one("li.next a")
        url = urljoin(url, nxt["href"]) if nxt else None
        time.sleep(random.uniform(0.8, 1.6))  # be polite
    seen, clean = set(), []
    for r in rows:  # de-duplicate by URL
        if r["url"] not in seen:
            seen.add(r["url"]); clean.append(r)
    return clean

if __name__ == "__main__":
    data = scrape(max_pages=5)
    with open("listings.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)
    print(len(data), "rows saved to listings.csv")
