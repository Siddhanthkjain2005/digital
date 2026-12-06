"""Regression coverage for the live assistant's direct, adjacent and unrelated answers."""
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve import respond, with_sources
from discussion import followup, unpack


class ResearchAnswersTest(unittest.TestCase):
    def answer(self, question):
        return with_sources(respond(question, 'ask', False))

    def test_brand_and_state_are_useful_context(self):
        a = self.answer("Which brand sold the most laptops in Karnataka?")
        self.assertEqual(a['mode'], 'related')
        self.assertIn('purchase-basket-Karnataka', {r['id'] for r in a['sources']})
        self.assertIn('scope', {r['id'] for r in a['sources']})
        self.assertIn('brand', a['boundary'].lower())
        self.assertTrue(a['paragraphs'])
        self.assertTrue(a['next_step'])

    def test_model_results_cite_the_held_out_tables(self):
        cases = [
            ("Is Logit + Gamma better than boosting for buyers and for all households?",
             "T15_model_comparison.csv", ["₹5,141.76", "₹5,147.62", "ranked 3 of 7"]),
            ("How well calibrated is Logit + Gamma?", "T15e_oof_calibration.csv", ["1.66", "63.06%", "59.27%"]),
            ("Does it overpredict spending for rural or urban households?", "T15f_oof_subgroups.csv", ["₹0.16", "₹62.81"]),
        ]
        for question, filename, expected in cases:
            with self.subTest(question=question):
                answer = self.answer(question)
                paragraph = answer["paragraphs"][0]
                source = next(src for src in answer["sources"] if src["id"] in paragraph["refs"])
                self.assertEqual(source["original"], "/table/" + filename)
                for value in expected:
                    self.assertIn(value, paragraph["text"])

    def test_unrelated_question_has_no_survey_citations(self):
        for q in ('What is the weather in Karnataka today?', 'How do I bake an apple pie?'):
            a = self.answer(q)
            self.assertEqual(a['mode'], 'unrelated')
            self.assertFalse(a['sources'])

    def test_direct_and_vague(self):
        a = self.answer('What share of households bought a device in Karnataka?')
        self.assertEqual(a['mode'], 'direct')
        self.assertTrue(a['paragraphs'][0]['refs'])
        self.assertEqual(self.answer('What about it?')['mode'], 'clarify')

    def test_other_related_questions(self):
        for q in ('Can a student afford to buy a laptop?', 'How can digital inclusion help education?',
                  'What about rural smartphone demand in 2026?', 'Would discounts cause more people to buy phones?'):
            a = self.answer(q)
            self.assertEqual(a['mode'], 'related', q)
            self.assertTrue(a['boundary'], q)
            self.assertTrue(any(s['used'] for s in a['sources']), q)

    def test_model_cannot_turn_brand_question_into_a_dead_end(self):
        with patch('discussion.request_json',return_value={'relation':'clarify'}):
            a=with_sources(respond('Which brand sold the most laptops in Karnataka?','ask',False,'test'))
        self.assertEqual(a['mode'],'related')
        self.assertEqual({r['id'] for r in a['sources'] if r['used']},
                         {'scope','purchase-computer-All India','purchase-basket-Karnataka',
                          'market-computer-2023Q1-hp','market-computer-2023Q2-hp'})

    def test_education_connection_cites_the_manuscript(self):
        a=self.answer('How can digital inclusion help education?')
        self.assertIn('discussion-access',{r['id'] for r in a['sources'] if r['used']})

    def test_model_quantities_and_refs_are_checked(self):
        cards=[{'id':'row','text':'The rate was 37.42%.','title':'Device purchases'}]
        result={'relation':'direct','paragraphs':[{'text':'The rate was 99%.','refs':[1]}]}
        self.assertEqual(unpack(result,cards)['paragraphs'][0]['text'],cards[0]['text'])
        result['paragraphs'][0]['refs']=[2]
        with self.assertRaises(ValueError):unpack(result,cards)

    def test_follow_up_keeps_subject_only_for_dependent_questions(self):
        previous='What do the computer purchases in rural India show?'
        self.assertIn(previous,followup('What does that mean?',previous))
        self.assertNotIn(previous,followup('Who wrote Hamlet?',previous))

    def test_purchase_percentage_keeps_its_denominator(self):
        cards=[{'id':'p','kind':'purchase','title':'Rural · computer purchases',
                'text':'In rural India, 0.19% of households purchased from the computer category.'}]
        result={'relation':'related','paragraphs':[{'text':'Computer ownership was 0.19% in rural India.','refs':[1]}],
                'boundary':'This does not measure education.'}
        self.assertEqual(unpack(result,cards)['paragraphs'][0]['text'],cards[0]['text'])

    def test_interpretation_cannot_claim_a_repair_effect(self):
        result={'relation':'related','paragraphs':[{'text':'Delaying replacement increases repair spending.','refs':[1]}],
                'boundary':'The mechanism was not measured.'}
        cards=[{'id':'rep','kind':'repair','title':'Repairs','text':'The survey measures household spending on repairs.'}]
        self.assertEqual(unpack(result,cards)['paragraphs'][0]['text'],cards[0]['text'])

    def test_both_explicit_research_topics_are_answered(self):
        q='What is the research gap and how does it relate to PoME?'
        with patch('discussion.request_json',return_value={'relation':'clarify'}):
            a=with_sources(respond(q,'ask',False,'test'))
        self.assertTrue({'discussion-gap','discussion-economics'} <= {r['id'] for r in a['sources'] if r['used']})
