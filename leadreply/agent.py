"""The LeadReply agent: read an inbound lead, then draft a reply.

The flow is deliberately small and linear:

    inbound message -> engine.extract() -> LeadInsight
                     -> engine.draft()   -> ReplyDraft

:class:`LeadReplyAgent` ties the two engine calls together and bundles the
result (the parsed insight and the drafted reply) into a :class:`ReplyResult`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from leadreply.engine import Engine, MockEngine
from leadreply.parse import InboundLead, LeadInsight
from leadreply.reply import ReplyDraft


@dataclass
class ReplyResult:
    """Everything LeadReply produces for one inbound lead."""

    inbound: InboundLead
    insight: LeadInsight
    draft: ReplyDraft

    def card(self) -> str:
        return self.insight.card()

    def to_dict(self) -> dict:
        return {
            "source": self.inbound.source or self.insight.source,
            "inbound_message": self.inbound.message,
            "insight": self.insight.to_dict(),
            "draft": self.draft.to_dict(),
        }


class LeadReplyAgent:
    def __init__(self, config: dict, engine: Optional[Engine] = None) -> None:
        self.config = config
        self.engine = engine or MockEngine(config)

    def handle(self, inbound: InboundLead) -> ReplyResult:
        """Parse an inbound lead and draft a reply."""
        insight = self.engine.extract(inbound)
        draft = self.engine.draft(insight, self.config)
        return ReplyResult(inbound=inbound, insight=insight, draft=draft)

    def reply_to(self, message: str, source: Optional[str] = None) -> ReplyResult:
        """Convenience wrapper around :meth:`handle` for a raw message string."""
        return self.handle(InboundLead(message=message, source=source))
