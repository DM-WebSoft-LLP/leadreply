"""Lead scoring, next-action recommendation, and the printable Lead Card.

``score()`` returns a ``(temperature, points)`` tuple. Points (0-100) measure how
complete the captured insight is; the temperature label layers in urgency and
whether we actually have a way to reach the lead. ``recommended_action()`` turns
that into one concrete next step for a human.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Tuple

if TYPE_CHECKING:  # pragma: no cover - type hints only
    from leadreply.parse import LeadInsight

# Fields that count toward completeness and their point weights (max 100).
_WEIGHTS = {
    "intent": 20,
    "contact": 20,     # a name, email, or phone to reply to
    "budget": 15,
    "interest": 15,    # a named listing / address / beds / location
    "timeline": 15,
    "question": 15,    # the lead actually asked something — engagement
}


def score(insight: "LeadInsight") -> Tuple[str, int]:
    """Return ``(temperature, points)`` for a parsed lead.

    * **points (0-100)** — completeness across the captured fields.
    * **temperature** — ``hot`` when the lead is substantially complete, is
      urgent (wants to move soon), and left a way to reach them; ``warm`` at
      >=40 points; otherwise ``cold``.
    """
    points = 0
    if insight.intent and insight.intent not in ("unknown", "general"):
        points += _WEIGHTS["intent"]
    elif insight.intent == "general":
        points += _WEIGHTS["intent"] // 2
    if insight.has_contact_channel():
        points += _WEIGHTS["contact"]
    if insight.budget is not None:
        points += _WEIGHTS["budget"]
    if insight.property_interest or insight.beds or insight.location:
        points += _WEIGHTS["interest"]
    if insight.timeline:
        points += _WEIGHTS["timeline"]
    if insight.questions:
        points += _WEIGHTS["question"]

    hot = (
        points >= 65
        and insight.is_urgent()
        and insight.has_contact_channel()
    )
    if hot:
        return "hot", points
    if points >= 40:
        return "warm", points
    return "cold", points


def recommended_action(insight: "LeadInsight") -> Tuple[str, str]:
    """Return ``(priority, action)`` — ``now`` | ``today`` | ``nurture`` + a step."""
    temperature, _ = score(insight)
    name = insight.first_name() or "the lead"

    if temperature == "hot":
        channel = "call" if insight.phone else "reply to"
        when = insight.timeline or "right away"
        return "now", (
            f"Send the reply, then {channel} {name} today — hot lead: clear "
            f"intent, wants to move {when}, and left a direct contact."
        )

    if temperature == "warm":
        if insight.budget is None and insight.intent in ("buyer", "renter"):
            return "today", (
                f"Send {name} the reply today and confirm their budget, then "
                "share matching options."
            )
        if insight.urgency in ("unknown", "low"):
            return "today", (
                f"Send {name} the reply today and ask about timeline to gauge "
                "how soon they want to move."
            )
        if not insight.has_contact_channel():
            return "today", (
                f"Reply and ask {name} for the best number so an agent can "
                "follow up by phone."
            )
        return "today", (
            f"Send {name} the reply and offer a quick call or viewing this week."
        )

    # cold
    if insight.intent == "seller":
        return "nurture", (
            f"Send the reply, add {name} to the seller nurture list, and offer "
            "a free, no-obligation valuation."
        )
    return "nurture", (
        f"Send the reply, then add {name} to the nurture drip and re-engage "
        "when they're closer to deciding."
    )


def render_card(insight: "LeadInsight") -> str:
    """Human-readable multi-line Lead Card."""
    temperature, points = score(insight)
    priority, action = recommended_action(insight)

    interest = insight.interest_label()
    if interest == "your enquiry":
        interest = "—"
    urgency = insight.urgency if insight.urgency != "unknown" else "—"
    asked = "; ".join(insight.questions) if insight.questions else "—"

    lines = [
        "  Lead Card",
        "  ---------",
        f"  Temperature : {temperature.upper()}  ({points}/100)",
        f"  Source      : {insight.source}",
        f"  Intent      : {insight.intent}",
        f"  Interested  : {interest}",
        f"  Budget      : {insight.budget_display()}",
        f"  Timeline    : {(insight.timeline or '—')}  (urgency: {urgency})",
        f"  Contact     : {insight.contact_name or '—'}",
        f"  Email       : {insight.email or '—'}",
        f"  Phone       : {insight.phone or '—'}",
        f"  Asked       : {asked}",
        f"  Next step   : [{priority.upper()}] {action}",
    ]
    return "\n".join(lines)
