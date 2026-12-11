"""Lead-reading engines.

An ``Engine`` does two things:
  * ``extract(inbound)`` - read an :class:`~leadreply.parse.InboundLead` and
    return a filled :class:`~leadreply.parse.LeadInsight`.
  * ``draft(insight, config)`` - compose a :class:`~leadreply.reply.ReplyDraft`.

``MockEngine`` is pure stdlib (regex + keywords), deterministic, and needs no
network or API key. ``ClaudeEngine`` uses Anthropic's API when the SDK and a
key are available, and otherwise falls back to the mock.
"""
from __future__ import annotations

import os
import re
from typing import List, Optional

from leadreply import prompts
from leadreply.parse import InboundLead, LeadInsight, detect_source
from leadreply.reply import ReplyDraft, build_draft

# Model id used by ClaudeEngine when available.
CLAUDE_MODEL = "claude-sonnet-5-5"

_WORD_NUMBERS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
}

# Ordered urgency table: (pattern, human phrase, level). First match wins.
# A ``None`` phrase means the phrase is built from the matched number.
_URGENCY_TABLE = [
    (r"\b(asap|a\.s\.a\.p|immediately|right away|straight away|as soon as possible|urgent(?:ly)?)\b",
     "as soon as possible", "high"),
    (r"\b(today|tonight)\b", "today", "high"),
    (r"\bthis weekend\b", "this weekend", "high"),
    (r"\b(this week|within the week|next week|by the end of the week)\b",
     "within the week", "high"),
    (r"\b(?:the |a |next )?(?:couple|few|two)\s+of?\s*weeks\b",
     "in the next couple of weeks", "high"),
    (r"\b(this|next)\s+month\b|\bwithin a month\b|\b30 days\b",
     "within the next month", "medium"),
    (r"\b(?:a |the )?(?:couple|few)\s+of\s+months\b|\bnext (?:couple|few) months\b",
     "in the next few months", "medium"),
    (r"\bthis quarter\b", "this quarter", "medium"),
    (r"\b(\d+)\s+months?\b", None, None),
    (r"\bsoon\b", "soon", "medium"),
    (r"\b(this year|later this year)\b", "later this year", "low"),
    (r"\bnext year\b", "next year", "low"),
    (r"\b(just (?:looking|browsing)|browsing|no rush|no hurry|not in a hurry|"
     r"early (?:days|stages)|just (?:starting|exploring)|down the (?:road|line))\b",
     "just browsing for now", "low"),
]

# Avoid false-positive "names" captured right after a greeting/verb.
_NAME_STOPWORDS = {
    "looking", "after", "hoping", "keen", "interested", "wondering",
    "reaching", "writing", "emailing", "trying", "available", "the", "a",
}


class Engine:
    """Interface for lead-reading engines."""

    name = "engine"

    def extract(self, inbound: InboundLead) -> LeadInsight:
        raise NotImplementedError

    def draft(self, insight: LeadInsight, config: dict) -> ReplyDraft:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# MockEngine
# ---------------------------------------------------------------------------


class MockEngine(Engine):
    """Deterministic, stdlib-only engine. Good for demos, tests, and offline."""

    name = "MockEngine"

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = config or {}

    # -- extraction ------------------------------------------------------

    def extract(self, inbound: InboundLead) -> LeadInsight:
        text = inbound.message.strip()
        low = text.lower()

        insight = LeadInsight(raw_message=text)
        insight.source = inbound.source or detect_source(text) or "Website form"

        self._extract_intent(insight, low)
        self._extract_beds(insight, low)
        self._extract_property(insight, text, low)
        self._extract_budget(insight, low)
        self._extract_location(insight, text, low)
        self._extract_timeline(insight, low)
        self._extract_email(insight, text)
        self._extract_phone(insight, text)
        self._extract_name(insight, text)
        self._extract_questions(insight, text)
        return insight

    def _extract_intent(self, insight: LeadInsight, low: str) -> None:
        if re.search(r"\b(sell|selling|list(ing)? my|put .* on the market|"
                     r"valuation|appraisal|what'?s? my (?:home|house|place) worth)\b", low):
            insight.intent = "seller"
        elif re.search(r"\b(rent(?:al|ing)?s?|lease|leasing|tenant|let)\b", low):
            insight.intent = "renter"
        elif re.search(r"\b(buy|buying|purchase|purchasing|make an offer|"
                       r"viewing|tour|see the (?:home|house|place|listing)|"
                       r"still available|interested in (?:the|your) (?:listing|property|home|house))\b",
                       low):
            insight.intent = "buyer"
        elif re.search(r"\b(interested|enquir|inquir|question|more info|"
                       r"details|pricing|quote)\b", low):
            insight.intent = "general"

    def _extract_beds(self, insight: LeadInsight, low: str) -> None:
        m = re.search(
            r"\b(\d+|one|two|three|four|five|six)\s*[-\s]?(?:bed(?:room)?s?|br|bdr)\b",
            low,
        )
        if m:
            token = m.group(1)
            insight.beds = int(token) if token.isdigit() else _WORD_NUMBERS.get(token)

    def _extract_property(self, insight: LeadInsight, text: str, low: str) -> None:
        # A street address, e.g. "142 Maple Street", "88 West 4th Ave".
        m = re.search(
            r"\b(\d+\s+(?:[A-Z][a-zA-Z0-9]+\s+){0,3}"
            r"(?:St|Street|Ave|Avenue|Rd|Road|Dr|Drive|Ln|Lane|Blvd|Boulevard|"
            r"Way|Court|Ct|Place|Pl|Terrace|Ter|Cres|Crescent|Hwy|Highway|Sq|Square))\b",
            text,
        )
        if m:
            insight.property_interest = m.group(1).strip()
            return
        # "listing for <X> on Zillow" / "property at <X>" / "unit <X>".
        m = re.search(
            r"\b(?:listing|property|home|house|unit|place)\s+(?:for|at|on)\s+"
            r"([A-Z0-9][\w#-]*(?:\s+[A-Z0-9][\w#-]*){0,4})",
            text,
        )
        if m:
            candidate = m.group(1).strip()
            if candidate.lower() not in ("zillow", "facebook", "your website"):
                insight.property_interest = candidate
            return
        # An MLS / reference number, e.g. "MLS# 4482013" or "ref 20931".
        m = re.search(r"\b(?:mls#?\s*|ref(?:erence)?#?\s*)([A-Z0-9-]{4,})\b", text, re.IGNORECASE)
        if m:
            insight.property_interest = f"listing {m.group(1).strip()}"

    def _extract_budget(self, insight: LeadInsight, low: str) -> None:
        if insight.budget is not None:
            return
        best = None
        for m in re.finditer(
            r"\$?\s*(\d[\d,]*(?:\.\d+)?)\s*(k|m|million|thousand|mil)?",
            low,
        ):
            raw, suffix = m.group(1), (m.group(2) or "")
            try:
                value = float(raw.replace(",", ""))
            except ValueError:
                continue
            if suffix in ("k", "thousand"):
                value *= 1_000
            elif suffix in ("m", "million", "mil"):
                value *= 1_000_000
            else:
                had_dollar = m.group(0).strip().startswith("$")
                if not had_dollar and value < 1_000:
                    continue
            if value < 1_000 or value > 100_000_000:
                continue
            best = value if best is None else max(best, value)
        if best is not None:
            insight.budget = int(best)

    def _extract_location(self, insight: LeadInsight, text: str, low: str) -> None:
        if insight.location:
            return
        for area in self.config.get("service_areas", []):
            if re.search(r"\b" + re.escape(area.lower()) + r"\b", low):
                insight.location = area
                return
        m = re.search(
            r"\b(?:in|around|near|close to|within)\s+"
            r"([A-Z][a-zA-Z]+(?:\s[A-Z][a-zA-Z]+)?)",
            text,
        )
        if m:
            candidate = m.group(1).strip()
            # Don't mistake an address or a month for a location.
            if not re.match(r"^\d", candidate):
                insight.location = candidate

    def _extract_timeline(self, insight: LeadInsight, low: str) -> None:
        for pattern, phrase, level in _URGENCY_TABLE:
            m = re.search(pattern, low)
            if not m:
                continue
            if phrase is None:  # explicit "N months"
                months = int(m.group(1))
                phrase = f"in about {months} month" + ("s" if months != 1 else "")
                level = "high" if months <= 1 else ("medium" if months <= 3 else "low")
            insight.timeline = phrase
            insight.urgency = level
            return

    def _extract_email(self, insight: LeadInsight, text: str) -> None:
        m = re.search(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", text)
        if m:
            insight.email = m.group(0)

    def _extract_phone(self, insight: LeadInsight, text: str) -> None:
        # Require at least 10 digits so we don't grab a budget or a house number.
        for m in re.finditer(r"(\+?\(?\d[\d\-\s().]{7,}\d)", text):
            candidate = m.group(1).strip()
            digits = re.sub(r"\D", "", candidate)
            if 10 <= len(digits) <= 15:
                insight.phone = candidate
                return

    def _extract_name(self, insight: LeadInsight, text: str) -> None:
        if insight.contact_name:
            return
        # 1. A "Name:" form field.
        m = re.search(r"\b(?i:name)\s*[:\-]\s*([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)", text)
        if m and self._clean_name(m.group(1)):
            insight.contact_name = self._clean_name(m.group(1))
            return
        # 2. A sign-off: "Thanks — Jordan Blake", "Regards, Priya Shah".
        # Keywords are case-insensitive; the captured name stays case-sensitive.
        m = re.search(
            r"\b(?i:thanks|thank you|regards|best|cheers|sincerely|kind regards|"
            r"warm regards|many thanks)\s*[,\-—\s]+"
            r"([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)",
            text,
        )
        if m and self._clean_name(m.group(1)):
            insight.contact_name = self._clean_name(m.group(1))
            return
        # 3. A self-introduction.
        m = re.search(
            r"\b(?i:my name is|name's|i am|i'm|this is|it's|call me)\s+"
            r"([A-Z][a-z]+(?:\s[A-Z][a-z]+)?)",
            text,
        )
        if m and self._clean_name(m.group(1)):
            insight.contact_name = self._clean_name(m.group(1))

    def _clean_name(self, candidate: str) -> Optional[str]:
        candidate = candidate.strip()
        if candidate.split()[0].lower() in _NAME_STOPWORDS:
            return None
        return candidate

    def _extract_questions(self, insight: LeadInsight, text: str) -> None:
        questions: List[str] = []
        for chunk in re.findall(r"[^.?!\n]*\?", text):
            q = chunk.strip()
            # Trim leading connective fragments after a prior sentence.
            q = re.sub(r"^(?:and|but|so|also|plus)\s+", "", q, flags=re.IGNORECASE).strip()
            q = q[:1].upper() + q[1:] if q else q
            if len(q) > 3 and q not in questions:
                questions.append(q)
        insight.questions = questions

    # -- drafting --------------------------------------------------------

    def draft(self, insight: LeadInsight, config: dict) -> ReplyDraft:
        return build_draft(insight, config or self.config)


# ---------------------------------------------------------------------------
# ClaudeEngine (guarded import)
# ---------------------------------------------------------------------------


class ClaudeEngine(Engine):
    """Uses Anthropic's API. Falls back to the mock if the SDK/key is missing."""

    name = "ClaudeEngine"

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = config or {}
        self._fallback = MockEngine(config)
        self._client = None
        try:
            import anthropic  # noqa: F401  (guarded, lazy)

            self._client = anthropic.Anthropic()
        except Exception as exc:  # pragma: no cover - needs real SDK/key
            print(f"[engine] Anthropic SDK unavailable ({exc}); using mock engine.")
            self._client = None

    def extract(self, inbound: InboundLead) -> LeadInsight:
        # Always run the deterministic extractor first so we never regress.
        insight = self._fallback.extract(inbound)
        if self._client is None:
            return insight
        try:  # pragma: no cover - requires live API
            import json as _json

            msg = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=500,
                messages=[{
                    "role": "user",
                    "content": prompts.EXTRACTION_PROMPT.format(message=inbound.message),
                }],
            )
            data = _json.loads(msg.content[0].text)
            for key, value in data.items():
                if value in (None, "", "unknown", []):
                    continue
                if hasattr(insight, key):
                    setattr(insight, key, value)
        except Exception as exc:  # pragma: no cover
            print(f"[engine] Claude extraction failed ({exc}); kept mock result.")
        return insight

    def draft(self, insight: LeadInsight, config: dict) -> ReplyDraft:
        config = config or self.config
        if self._client is None:
            return self._fallback.draft(insight, config)
        try:  # pragma: no cover - requires live API
            import json as _json

            system = prompts.SYSTEM_PROMPT.format(
                agent_name=config.get("agent_name", "Maya"),
                business_name=config.get("business_name", "Lumen Realty"),
                tone=config.get("tone", "warm, helpful, and professional"),
            )
            msg = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=500,
                system=system,
                messages=[{
                    "role": "user",
                    "content": prompts.DRAFT_PROMPT.format(insight=insight.to_json(indent=None)),
                }],
            )
            data = _json.loads(msg.content[0].text)
            return ReplyDraft(
                email_subject=data["email_subject"],
                email_body=data["email_body"],
                sms_body=data["sms_body"],
            )
        except Exception as exc:  # pragma: no cover
            print(f"[engine] Claude drafting failed ({exc}); using mock draft.")
            return self._fallback.draft(insight, config)


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------


def get_engine(config: Optional[dict] = None, prefer: Optional[str] = None) -> Engine:
    """Return the best available engine and print which one is active.

    Uses :class:`ClaudeEngine` only when ``ANTHROPIC_API_KEY`` is set AND the
    ``anthropic`` SDK imports. Otherwise returns :class:`MockEngine`.
    """
    config = config or {}
    if prefer == "mock":
        print("[engine] Using MockEngine (forced, stdlib-only, zero API calls).")
        return MockEngine(config)

    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    has_sdk = False
    try:
        import anthropic  # noqa: F401
        has_sdk = True
    except Exception:
        has_sdk = False

    if has_key and has_sdk:
        engine = ClaudeEngine(config)
        if engine._client is not None:
            print(f"[engine] Using ClaudeEngine (model {CLAUDE_MODEL}).")
            return engine
        print("[engine] Falling back to MockEngine.")
        return MockEngine(config)

    reason = []
    if not has_key:
        reason.append("no ANTHROPIC_API_KEY")
    if not has_sdk:
        reason.append("anthropic SDK not installed")
    print(f"[engine] Using MockEngine ({', '.join(reason)}).")
    return MockEngine(config)
