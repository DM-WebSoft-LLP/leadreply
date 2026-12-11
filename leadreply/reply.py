"""The drafted reply: an email + SMS variant, and the builders that write them.

:class:`ReplyDraft` is the structured output. :func:`build_draft` is the
deterministic, stdlib-only drafter used by :class:`~leadreply.engine.MockEngine`.
It picks natural, on-brand wording from the parsed insight — acknowledging the
enquiry, answering the lead's question, asking ONE qualifying question, and
making a clear call-to-action — then signs it with the configured agent and
business. It is intentionally readable; the production phrasing/eval layer is
proprietary (see :mod:`leadreply.prompts`).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:  # pragma: no cover - type hints only
    from leadreply.parse import LeadInsight


@dataclass
class ReplyDraft:
    """A ready-to-send reply in two channels."""

    email_subject: str
    email_body: str
    sms_body: str

    def to_dict(self) -> dict:
        return {
            "email_subject": self.email_subject,
            "email_body": self.email_body,
            "sms_body": self.sms_body,
        }

    def render(self) -> str:
        """Pretty, labelled block for the terminal."""
        rule = "-" * 60
        return "\n".join([
            "  Email",
            "  " + rule,
            f"  Subject: {self.email_subject}",
            "",
            _indent(self.email_body),
            "",
            "  SMS",
            "  " + rule,
            _indent(self.sms_body),
        ])


def _indent(text: str, prefix: str = "  ") -> str:
    return "\n".join(prefix + line if line else line for line in text.split("\n"))


# ---------------------------------------------------------------------------
# Wording helpers
# ---------------------------------------------------------------------------


def _asked_about_availability(insight: "LeadInsight") -> bool:
    blob = " ".join(insight.questions).lower() + " " + insight.raw_message.lower()
    return "still available" in blob or "available" in blob or "still on the market" in blob


def _answer_line(insight: "LeadInsight", interest: str) -> str:
    if _asked_about_availability(insight):
        return (
            f"Good news — {interest} is still on the market, and I'd be glad to "
            "help you take the next step."
        )
    if insight.intent == "seller":
        return (
            "I'd be happy to help you with a clear, no-obligation valuation and "
            "a plan to get it sold for the best price."
        )
    if insight.intent == "renter":
        return (
            f"I'd be glad to help you secure {interest} — I can walk you through "
            "availability and the application in a couple of minutes."
        )
    if insight.intent == "buyer":
        return (
            f"I'd love to help you move forward on {interest} and answer anything "
            "you need to know."
        )
    return "Thanks for getting in touch — I'd be glad to help however I can."


def _qualifying_question(insight: "LeadInsight") -> str:
    if insight.budget is None and insight.intent in ("buyer", "renter"):
        return (
            "So I can line up the right options for you, what budget range are "
            "you working with?"
        )
    if insight.intent == "seller" and not (insight.property_interest or insight.location):
        return "Whereabouts is the property you're thinking of selling?"
    if insight.urgency in ("unknown", "low"):
        return "Out of interest, how soon are you hoping to make a move?"
    return "Would mornings or afternoons suit you better for a quick call?"


def _call_window(insight: "LeadInsight") -> str:
    return "later today" if insight.is_urgent() else "this week"


# ---------------------------------------------------------------------------
# Builder
# ---------------------------------------------------------------------------


def build_draft(insight: "LeadInsight", config: Optional[dict] = None) -> ReplyDraft:
    """Compose an on-brand email + SMS reply from a parsed lead."""
    config = config or {}
    business = config.get("business_name", "Lumen Realty")
    agent = config.get("agent_name", "Maya")
    signature = config.get("signature", "")
    phone = config.get("reply_phone", "")
    booking_link = config.get("booking_link", "")

    first = insight.first_name() or "there"
    interest = insight.interest_label()
    about = f" about {interest}" if interest != "your enquiry" else ""

    # --- email ---------------------------------------------------------
    if insight.property_interest:
        subject = f"Re: your enquiry about {insight.property_interest}"
    elif insight.intent == "seller":
        subject = f"{agent} at {business} — let's get your place valued"
    else:
        subject = f"Thanks for reaching out to {business}"

    answer = _answer_line(insight, interest)
    question = _qualifying_question(insight)
    window = _call_window(insight)

    cta_bits = [f"Are you free for a quick 10-minute call {window}?"]
    if phone:
        cta_bits.append(f"You can reply here or call/text me directly at {phone}.")
    else:
        cta_bits.append("Just reply here and let me know a good time.")
    if booking_link:
        cta_bits.append(f"Prefer to pick a slot yourself? Grab a time here: {booking_link}")
    cta = " ".join(cta_bits)

    sign_lines = ["Warm regards,", agent, business]
    if signature:
        sign_lines.append(signature)

    email_body = "\n".join([
        f"Hi {first},",
        "",
        f"Thanks for reaching out{about} — great to hear from you.",
        "",
        answer,
        "",
        question,
        "",
        cta,
        "",
        *sign_lines,
    ])

    # --- sms -----------------------------------------------------------
    if _asked_about_availability(insight):
        short_answer = "yes, it's still available!"
    elif insight.intent == "seller":
        short_answer = "happy to help you get it valued."
    else:
        short_answer = "happy to help."

    sms_body = (
        f"Hi {first}, it's {agent} from {business}. Thanks for your message"
        f"{about} — {short_answer} When's a good time for a quick call? "
        f"You can reply right here. - {agent}"
    )

    return ReplyDraft(email_subject=subject, email_body=email_body, sms_body=sms_body)
