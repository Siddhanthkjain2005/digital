"""Verify price provenance, availability, caching and product-to-survey coverage."""
import csv
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import retail_prices as retail


class PriceTests(unittest.TestCase):
    def setUp(self):
        self.book = retail.PriceBook()
        self.listing = self.book.products["sam"][0]

    def feed(self, currency="INR", sku=None, available=True):
        variant = {"id": int(self.listing["variant_id"]), "sku": sku or self.listing["retailer_sku"],
                   "price": 2599900, "available": available}
        return [{"currency": currency}, {"variants": [variant]}]

    def test_exact_variant_and_currency(self):
        with patch.object(retail, "json_at", side_effect=self.feed(available=False)):
            quote = retail.fetch_quote(self.listing)
        self.assertEqual(quote["price_inr"], 25999)
        self.assertFalse(quote["available"])
        for response in [self.feed("USD"), self.feed(sku="different"), [[]], [{"currency": "INR"}, None],
                         [{"currency": "INR"}, {"variants": [None, {}]}]]:
            with patch.object(retail, "json_at", side_effect=response), self.assertRaises(ValueError):
                retail.fetch_quote(self.listing)

    def test_outage_preserves_price_and_timestamp(self):
        with patch.object(retail, "fetch_quote", side_effect=OSError("offline")) as fetch:
            saved = self.book._offer(self.listing, False)
            checked = self.book.offers("sam")
            self.assertEqual(checked[0]["status"], "last_seen")
            self.assertEqual(checked[0]["checked_at"], saved["checked_at"])
            self.assertEqual(checked[0]["price_inr"], saved["price_inr"])
            self.assertEqual(self.book.offers("sam"), checked)
            self.assertEqual(fetch.call_count, len(checked))
            self.assertEqual(self.book.offers("mivi")[0]["status"], "link_only")
            self.assertEqual(fetch.call_count, len(checked))

    def test_coverage_matches_shipment_register(self):
        shipment_file = retail.LISTINGS.with_name("india_brand_shipments_2023.csv")
        pairs = {(r["hces_category"], r["brand"]) for r in retail.rows(shipment_file) if r["brand"] != "Others"}
        observed = {(r["category"], r["brand"]) for entries in self.book.products.values() for r in entries}
        self.assertEqual(pairs, observed)
        with retail.GROUPS.open() as stream:
            for row in csv.DictReader(stream):
                if int(row["qualifying_households"]) < 100:
                    self.assertEqual(row["rate_pct"], "")
                else:
                    self.assertLessEqual(float(row["low_pct"]), float(row["rate_pct"]))
                    self.assertLessEqual(float(row["rate_pct"]), float(row["high_pct"]))
