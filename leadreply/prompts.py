"""Reference prompts for LeadReply.

-----------------------------------------------------------------------------
IP NOTE
-----------------------------------------------------------------------------
These are SIMPLIFIED reference prompts, published for demonstration so this
open-source project runs end to end and is easy to read. They are good enough
to parse a lead and draft a solid reply, not a sophisticated chain.

DM WebSoft's production LeadReply uses a PROPRIETARY prompt, reply-eval, and
brand-voice tuning layer that is NOT included in this public reference. If you
want the production-grade agent set up, hosted, and wired to your CRM and
inbox, see https://www.dmwebsoft.com
-----------------------------------------------------------------------------
"""
from __future__ import annotations

# System prompt used by the ClaudeEngine. Kept intentionally plain.
SYSTEM_PROMPT = """You are {agent_name}, a warm, concise sales responder for \
{business_name}. Your tone is {tone}.

An inbound sales lead has just come in. Your job is to draft the first reply so
no lead goes cold. Be friendly and human, never robotic. Acknowledge what the
lead said, answer their actual question, ask exactly ONE qualifying question,
and finish with a clear, low-friction call-to-action (a quick call or reply).
Always sign off as {agent_name} at {business_name}. Keep the email to a few
short sentences and the SMS to one or two.
"""

# Extraction instruction (ClaudeEngine asks the model to return JSON matching
# the LeadInsight fields). Deliberately minimal.
EXTRACTION_PROMPT = """Read the inbound lead message below and return STRICT \
JSON (no prose) with any of these fields you can clearly determine:

{{
  "intent": "buyer|seller|renter|general|unknown",
  "contact_name": <string or null>,
  "email": <string or null>,
  "phone": <string or null>,
  "budget": <whole dollars or null>,
  "property_interest": <short string or null>,
  "beds": <integer or null>,
  "location": <string or null>,
  "timeline": <short phrase or null>,
  "urgency": "high|medium|low|unknown",
  "questions": [<the questions the lead asked, verbatim>]
}}

Only include a field if the lead actually stated or clearly implied it. The
message:
\"\"\"{message}\"\"\"
"""

# Instruction used when asking the model to draft the reply itself.
DRAFT_PROMPT = """Draft the first reply to this inbound lead. Return STRICT \
JSON (no prose):

{{
  "email_subject": <string>,
  "email_body": <string, a few short sentences>,
  "sms_body": <string, one or two sentences>
}}

What we know about the lead (JSON): {insight}
"""
