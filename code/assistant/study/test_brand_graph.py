from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from serve import MARKET, with_sources

class MarketEvidenceTest(unittest.TestCase):
    def test_same_quarter_gap(self):
        a=MARKET.answer('Compare Samsung and Xiaomi smartphone shares in Q2 2023.')
        self.assertIn('3 percentage points',a['paragraphs'][-1]['text'])
    def test_missing_share_and_unlisted_brand(self):
        a=MARKET.answer('What share did boAt have in the Indian earbud market in Q1 2023?')
        self.assertIn('does not give a percentage',a['paragraphs'][0]['text'])
        a=MARKET.answer('What was Sony’s earbud share in Q2 2023?')
        self.assertIn('no separately reported figure',a['boundary'])
        self.assertTrue(with_sources(a)['sources'][0]['url'].startswith('https://'))
    def test_different_geography_and_year(self):
        a=MARKET.answer('What was Xiaomi’s smartphone shipment share in France in 2024?')
        self.assertEqual(a['mode'],'related')
        self.assertIn('India only',a['boundary'])
        self.assertIn('historical',a['boundary'])
    def test_actual_graph_paths(self):
        n='market-audio-2023Q2-boat'
        self.assertIn(n,MARKET.related('brand:boAt','reported_in'))
        self.assertEqual(MARKET.related(n,'published_by'),['source:cp-tws-q2'])
        self.assertIn('purchase-audio-Rural',MARKET.household_nodes(n,'measured_by'))
        self.assertEqual(MARKET.household_nodes(n,'defined_by'),['scope'])
