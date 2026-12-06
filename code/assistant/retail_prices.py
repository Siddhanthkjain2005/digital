"""Fixed Indian retailer listings and live, variant-specific INR quotes."""
import csv
from http.client import HTTPException
import json
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from evidence import ROOT, TABLES
from site_ui import page_with_nav

LISTINGS = ROOT / "data/sources/retail_product_listings.csv"
SNAPSHOT = TABLES / "R01_retail_quotes.csv"
GROUPS = TABLES / "E11_category_demand.csv"
OFFLINE = "Retail prices and household demand.html"
POOL = ThreadPoolExecutor(max_workers=6)
SOURCE_FIELDS = ("product_id", "retailer", "variant_id", "price_inr", "available", "checked_at")


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def json_at(url):
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "PoME-retail-price-view/1.0"})
    with urlopen(request, timeout=6) as response:
        if urlsplit(response.url).netloc != urlsplit(url).netloc:
            raise ValueError("Retailer changed host")
        payload = response.read(2_000_001)
        if len(payload) > 2_000_000:
            raise ValueError("Response exceeds the product feed limit")
        return json.loads(payload)


def fetch_quote(listing):
    url = listing["url"]
    # The storefront reports prices in minor units of the presentment currency.
    store = urlsplit(url)
    cart = json_at(f"{store.scheme}://{store.netloc}/cart.js?currency=INR")
    if not isinstance(cart, dict) or cart.get("currency") != "INR":
        raise ValueError("The store did not confirm INR")
    product = json_at(url + ".js?currency=INR")
    variants = product.get("variants") if isinstance(product, dict) else None
    if not isinstance(variants, list):
        raise ValueError("No retailer variant list")
    variant = next((v for v in variants if isinstance(v, dict) and str(v.get("id")) == listing["variant_id"]), None)
    if not variant or variant.get("sku") != listing["retailer_sku"]:
        raise ValueError("Exact retailer variant or SKU no longer matches")
    price = variant.get("price")
    if type(price) is not int or price <= 0 or not isinstance(variant.get("available"), bool):
        raise ValueError("Incomplete offer")
    return {"price_inr": price / 100, "available": variant["available"],
            "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


class PriceBook:
    def __init__(self):
        self.products = {}
        for listing in rows(LISTINGS):
            self.products.setdefault(listing["product_id"], []).append(listing)
        self.locks = {key: threading.Lock() for key in self.products}
        self.cached = {}
        self.last_good = {}
        for row in rows(SNAPSHOT) if SNAPSHOT.exists() else []:
            self.last_good[(row["product_id"], row["retailer"], row["variant_id"])] = {
                "price_inr": float(row["price_inr"]), "available": row["available"].lower() == "true",
                "checked_at": row["checked_at"]}

    def _offer(self, listing, refresh):
        key = (listing["product_id"], listing["retailer"], listing["variant_id"])
        quote = self.last_good.get(key)
        status = "saved" if quote else "unavailable"
        if not listing["variant_id"]:
            status = "link_only"
        elif refresh:
            try:
                quote = fetch_quote(listing)
                self.last_good[key] = quote
                status = "verified"
            except (OSError, HTTPException, ValueError, KeyError, TypeError):
                status = "last_seen" if quote else "unavailable"
        return {**listing, **(quote or {}), "status": status}

    def offers(self, product_id):
        # Requests for one product share a fetch. Only pre-registered URLs are eligible.
        with self.locks[product_id]:
            expiry, offers = self.cached.get(product_id, (0, []))
            if time.monotonic() >= expiry:
                offers = list(POOL.map(lambda r: self._offer(r, True), self.products[product_id]))
                ttl = 60 if any(r["status"] in ("last_seen", "unavailable") for r in offers) else 600
                self.cached[product_id] = (time.monotonic() + ttl, offers)
            return offers

    def page(self, standalone=False):
        payload = {"listings": [self._offer(r, False) for listings in self.products.values() for r in listings],
                   "groups": rows(GROUPS)}
        template = Path(__file__).with_name("retail_prices.html").read_text()
        page = template.replace("__RETAIL_DATA__", json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c"))
        return page_with_nav(page, "prices", standalone)

    def snapshot(self):
        records = []
        for key in self.products:
            offers = self.offers(key)
            for row in offers:
                if "checked_at" in row:
                    records.append({field: row[field] for field in SOURCE_FIELDS})
            print(key, ", ".join(r["retailer"] + " " + r["status"] for r in offers), flush=True)
        if not records:
            raise RuntimeError("No verified offers available to save")
        import tempfile
        with tempfile.NamedTemporaryFile("w", dir=TABLES, delete=False, encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=SOURCE_FIELDS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(records)
        Path(stream.name).replace(SNAPSHOT)


def build():
    (ROOT / "dashboard" / OFFLINE).write_text(PriceBook().page(standalone=True), encoding="utf-8")


if __name__ == "__main__":
    if "--snapshot" in sys.argv:
        PriceBook().snapshot()
    if "--build" in sys.argv:
        build()
