"""Tests for LeadReply — all pass on stdlib Python 3.9+ in mock mode.

Runnable two ways:
    python3 -m pytest tests/
    python3 tests/test_leadreply.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

# Make the repo root importable when run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from leadreply import __version__
from leadreply.agent import LeadReplyAgent
from leadreply.config import load_config
from leadreply.engine import MockEngine, get_engine
from leadreply.parse import InboundLead, LeadInsight, detect_source
from leadreply.reply import build_draft
from leadreply.score import recommended_action, score
from leadreply.store import save_reply


def _config():
    return load_config("does-not-exist.json")


class TestVersion(unittest.TestCase):
    def test_version_string(self):
        self.assertEqual(__version__, "0.1.0")


class TestExtraction(unittest.TestCase):
    def setUp(self):
        self.engine = MockEngine(_config())

    def _extract(self, text, source=None):
        return self.engine.extract(InboundLead(message=text, source=source))

    def test_intent_buyer(self):
        self.assertEqual(self._extract("I'd like to buy a place").intent, "buyer")

    def test_intent_seller(self):
        self.assertEqual(self._extract("I want to sell my home").intent, "seller")

    def test_intent_renter(self):
        self.assertEqual(self._extract("looking to rent a unit").intent, "renter")

    def test_budget_k_suffix(self):
        self.assertEqual(self._extract("budget is around 625k").budget, 625_000)

    def test_budget_million(self):
        self.assertEqual(self._extract("up to 1.2 million").budget, 1_200_000)

    def test_property_address(self):
        got = self._extract("about 142 Maple Street please").property_interest
        self.assertEqual(got, "142 Maple Street")

    def test_beds(self):
        self.assertEqual(self._extract("a 3-bedroom house").beds, 3)
        self.assertEqual(self._extract("a two bedroom unit").beds, 2)

    def test_email_and_phone(self):
        p = self._extract("reach me at sam.lee@mail.com or (415) 555-0132")
        self.assertEqual(p.email, "sam.lee@mail.com")
        self.assertEqual(p.phone, "(415) 555-0132")

    def test_name_signoff(self):
        self.assertEqual(self._extract("Please call me. Thanks - Jordan Blake").contact_name,
                         "Jordan Blake")

    def test_name_form_field(self):
        self.assertEqual(self._extract("Name: Priya Shah\nMessage: hello").contact_name,
                         "Priya Shah")

    def test_timeline_urgent(self):
        p = self._extract("hoping to buy in the next couple of weeks")
        self.assertEqual(p.urgency, "high")
        self.assertTrue(p.is_urgent())

    def test_timeline_browsing(self):
        p = self._extract("honestly just browsing for now")
        self.assertEqual(p.urgency, "low")
        self.assertFalse(p.is_urgent())

    def test_questions_captured(self):
        p = self._extract("Is it still available? Can I book a viewing?")
        self.assertEqual(len(p.questions), 2)
        self.assertIn("Is it still available?", p.questions)

    def test_source_detection(self):
        self.assertEqual(detect_source("I saw it on Zillow"), "Zillow")
        self.assertEqual(self._extract("found you on Facebook").source, "Facebook")

    def test_explicit_source_wins(self):
        self.assertEqual(self._extract("hello", source="Email").source, "Email")

    def test_multiple_facts_one_message(self):
        p = self._extract(
            "I want to buy a 4 bedroom house around 1.1m, moving next month. "
            "Thanks - Dana Cole")
        self.assertEqual(p.intent, "buyer")
        self.assertEqual(p.beds, 4)
        self.assertEqual(p.budget, 1_100_000)
        self.assertEqual(p.contact_name, "Dana Cole")


class TestScoring(unittest.TestCase):
    def _hot(self):
        return LeadInsight(
            intent="buyer", budget=625_000, property_interest="142 Maple Street",
            timeline="in the next couple of weeks", urgency="high",
            contact_name="Jordan Blake", email="j@mail.com",
            questions=["Is it still available?"],
        )

    def test_hot_lead(self):
        temp, points = score(self._hot())
        self.assertEqual(temp, "hot")
        self.assertEqual(points, 100)

    def test_cold_lead(self):
        temp, points = score(LeadInsight(intent="buyer"))
        self.assertEqual(temp, "cold")
        self.assertLess(points, 40)

    def test_warm_not_hot_without_urgency(self):
        p = LeadInsight(
            intent="buyer", budget=800_000, property_interest="12 Oak Ave",
            contact_name="Pat", questions=["Is it available?"],
        )
        self.assertEqual(score(p)[0], "warm")

    def test_hot_requires_contact_channel(self):
        p = self._hot()
        p.contact_name = None
        p.email = None
        p.phone = None
        self.assertNotEqual(score(p)[0], "hot")


class TestRecommendedAction(unittest.TestCase):
    def test_hot_lead_is_now(self):
        p = LeadInsight(
            intent="buyer", budget=625_000, property_interest="142 Maple Street",
            timeline="in the next couple of weeks", urgency="high",
            contact_name="Jordan Blake", phone="(415) 555-0132",
            questions=["Is it still available?"],
        )
        priority, action = recommended_action(p)
        self.assertEqual(priority, "now")
        self.assertIn("Jordan", action)

    def test_warm_names_budget_gap(self):
        p = LeadInsight(
            intent="buyer", property_interest="12 Oak Ave", contact_name="Pat",
            questions=["Is it available?"],
        )
        self.assertEqual(score(p)[0], "warm")
        priority, action = recommended_action(p)
        self.assertEqual(priority, "today")
        self.assertIn("budget", action.lower())

    def test_cold_seller_gets_valuation(self):
        priority, action = recommended_action(LeadInsight(intent="seller"))
        self.assertEqual(priority, "nurture")
        self.assertIn("valuation", action.lower())

    def test_action_in_serialized_card(self):
        data = LeadInsight(intent="seller").to_dict()
        self.assertEqual(data["recommended_priority"], "nurture")
        self.assertIn("recommended_action", data)


class TestDraft(unittest.TestCase):
    def test_draft_has_all_channels(self):
        p = LeadInsight(
            intent="buyer", property_interest="142 Maple Street",
            contact_name="Jordan Blake", budget=625_000,
            questions=["Is it still available?"],
        )
        draft = build_draft(p, _config())
        self.assertTrue(draft.email_subject)
        self.assertIn("Jordan", draft.email_body)
        self.assertIn("142 Maple Street", draft.email_body)
        self.assertIn("Jordan", draft.sms_body)
        # It should answer the availability question.
        self.assertIn("still", draft.email_body.lower())

    def test_draft_asks_budget_when_missing(self):
        p = LeadInsight(intent="buyer", property_interest="12 Oak Ave",
                        contact_name="Pat")
        draft = build_draft(p, _config())
        self.assertIn("budget", draft.email_body.lower())

    def test_draft_falls_back_to_there(self):
        draft = build_draft(LeadInsight(intent="general"), _config())
        self.assertIn("Hi there", draft.email_body)


class TestAgentFlow(unittest.TestCase):
    def test_handle_produces_hot_reply(self):
        config = _config()
        agent = LeadReplyAgent(config, MockEngine(config))
        result = agent.reply_to(
            "Hi, is 142 Maple Street still available? Budget ~625k, buying in "
            "the next couple of weeks. Call me at (415) 555-0132. Thanks - Jordan Blake",
            source="Zillow",
        )
        self.assertEqual(result.insight.score()[0], "hot")
        self.assertEqual(result.insight.intent, "buyer")
        self.assertIn("Jordan", result.draft.email_body)
        self.assertIn("Lead Card", result.card())


class TestStore(unittest.TestCase):
    def test_save_reply_writes_files(self):
        config = _config()
        agent = LeadReplyAgent(config, MockEngine(config))
        result = agent.reply_to("I'd like to buy. Thanks - Sam Lee", source="Email")
        with tempfile.TemporaryDirectory() as tmp:
            card_path, reply_id = save_reply(result, base_dir=tmp)
            self.assertTrue(os.path.exists(card_path))
            with open(card_path) as fh:
                data = json.load(fh)
            self.assertEqual(data["id"], reply_id)
            self.assertEqual(data["insight"]["intent"], "buyer")
            self.assertIn("draft", data)
            self.assertTrue(os.path.exists(os.path.join(tmp, "replies.jsonl")))


class TestEngineSelection(unittest.TestCase):
    def test_get_engine_returns_mock_without_key(self):
        saved = os.environ.pop("ANTHROPIC_API_KEY", None)
        try:
            self.assertIsInstance(get_engine(_config()), MockEngine)
        finally:
            if saved is not None:
                os.environ["ANTHROPIC_API_KEY"] = saved


if __name__ == "__main__":
    unittest.main(verbosity=2)
