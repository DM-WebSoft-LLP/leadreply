"""Inbound-lead parsing and the structured insight model.

An inbound sales lead arrives as free text — a website contact form, a Zillow
or Facebook enquiry, an email, a DM. :class:`InboundLead` wraps that raw text
plus whatever source we already know. :class:`LeadInsight` is the structured
result of reading it: who the lead is, what they want, how urgent they are, and
what they actually asked.

Everything here is pure stdlib (dataclasses + json) so it runs on Python 3.9
with zero third-party packages. Scoring lives in :mod:`leadreply.score`; the
convenience methods below import it lazily to avoid a circular import.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

# Recognised inbound sources and the phrases that reveal them in raw text.
_SOURCE_PATTERNS = [
    ("Zillow", r"\bzillow\b"),
    ("Realtor.com", r"\brealtor\.com\b"),
    ("Facebook", r"\bfacebook\b|\bfb\b|\bmessenger\b"),
    ("Instagram", r"\binstagram\b|\binsta\b|\bdm\b"),
    ("Google", r"\bgoogle\b"),
    ("Email", r"\bemail\b|\be-mail\b"),
    ("Website form", r"\b(contact|enquiry|inquiry)\s+form\b|\bwebsite\b|\byour site\b"),
]


def detect_source(text: str) -> Optional[str]:
    """Best-effort guess of where a lead came from, read from the message."""
    low = text.lower()
    for label, pattern in _SOURCE_PATTERNS:
        if re.search(pattern, low):
            return label
    return None


@dataclass
class InboundLead:
    """A raw inbound message plus any metadata we already have."""

    message: str
    source: Optional[str] = None  # e.g. "Zillow", "Website form", "Email"
    received_at: Optional[str] = None

    def resolved_source(self) -> str:
        return self.source or detect_source(self.message) or "Website form"


@dataclass
class LeadInsight:
    """The structured facts extracted from an inbound lead message."""

    intent: str = "unknown"  # buyer | seller | renter | general | unknown
    contact_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    budget: Optional[int] = None  # whole dollars
    property_interest: Optional[str] = None  # listing / address / product named
    beds: Optional[int] = None
    location: Optional[str] = None
    timeline: Optional[str] = None  # human phrase, e.g. "in the next couple of weeks"
    urgency: str = "unknown"  # high | medium | low | unknown
    questions: List[str] = field(default_factory=list)
    source: str = "Website form"
    raw_message: str = ""

    # -- helpers ---------------------------------------------------------

    def first_name(self) -> Optional[str]:
        if not self.contact_name:
            return None
        return self.contact_name.split()[0]

    def has_contact_channel(self) -> bool:
        return bool(self.email or self.phone or self.contact_name)

    def is_urgent(self) -> bool:
        return self.urgency == "high"

    def interest_label(self) -> str:
        """A short label for what the lead is interested in."""
        if self.property_interest:
            return self.property_interest
        if self.beds and self.location:
            return f"a {self.beds}-bed in {self.location}"
        if self.beds:
            return f"a {self.beds}-bed home"
        if self.location:
            return f"a place in {self.location}"
        return "your enquiry"

    def budget_display(self) -> str:
        if self.budget is None:
            return "—"
        if self.budget >= 1_000_000:
            return f"${self.budget / 1_000_000:.2f}M".replace(".00M", "M")
        if self.budget >= 1_000:
            return f"${self.budget / 1_000:.0f}k"
        return f"${self.budget}"

    # -- scoring (delegated to leadreply.score) --------------------------

    def score(self) -> Tuple[str, int]:
        from leadreply.score import score as _score

        return _score(self)

    def recommended_action(self) -> Tuple[str, str]:
        from leadreply.score import recommended_action as _action

        return _action(self)

    def card(self) -> str:
        from leadreply.score import render_card

        return render_card(self)

    # -- serialization ---------------------------------------------------

    def to_dict(self) -> dict:
        temperature, points = self.score()
        priority, action = self.recommended_action()
        return {
            "intent": self.intent,
            "contact_name": self.contact_name,
            "email": self.email,
            "phone": self.phone,
            "budget": self.budget,
            "budget_display": self.budget_display(),
            "property_interest": self.property_interest,
            "beds": self.beds,
            "location": self.location,
            "timeline": self.timeline,
            "urgency": self.urgency,
            "questions": list(self.questions),
            "source": self.source,
            "score": points,
            "temperature": temperature,
            "recommended_priority": priority,
            "recommended_action": action,
        }

    def to_json(self, indent: Optional[int] = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)
