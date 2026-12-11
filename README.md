# LeadReply

> A free AI Pod by DMAI — the AI studio at DM WebSoft.

**Reply to every inbound lead in seconds — on brand, every time.**

A new lead fills in your website form, messages you on Zillow, or emails about a
listing. The clock is already ticking: the business that replies first usually
wins. LeadReply reads the inbound message, pulls out the key facts, **scores the
lead**, and drafts a warm, on-brand reply — an **email and an SMS variant** —
plus the single next action your team should take. It is free and
self-hostable. It runs end to end with **zero API keys** in a deterministic mock
mode, and uses Claude for understanding and phrasing when you add a key.

---

## 10-second quickstart (no keys, no dependencies)

You need Python 3.9+ — nothing else.

```bash
python3 -m leadreply demo
```

That reads a realistic inbound lead, drafts the email + SMS reply, and prints a
scored Lead Card with the next action. No API keys, no `pip install`, no network.

Other commands:

```bash
python3 -m leadreply reply "Is 142 Maple St still available? Budget ~625k. - Jordan"
python3 -m leadreply chat         # paste a message, get a drafted reply; repeat
python3 -m leadreply --version
python3 tests/test_leadreply.py   # run the test suite (stdlib only)
```

---

## Watch it work

This is the real, captured output of `python3 -m leadreply demo`
(see [`demos/sample-output/`](demos/sample-output/)):

```
================================================================
  LeadReply demo  —  Lumen Realty
  Engine: MockEngine (deterministic, zero API keys)
  Inbound source: Zillow
================================================================

  Inbound lead
  ------------------------------------------------------------
  Hi, I saw your listing for 142 Maple Street on Zillow and
  I'm really interested. Is it still available? We're hoping
  to buy in the next couple of weeks and our budget is
  around $625k. Could someone give me a call? Thanks -
  Jordan Blake, jordan.blake@email.com, (415) 555-0132

  Email
  ------------------------------------------------------------
  Subject: Re: your enquiry about 142 Maple Street

  Hi Jordan,

  Thanks for reaching out about 142 Maple Street — great to hear from you.

  Good news — 142 Maple Street is still on the market, and I'd be glad to help you take the next step.

  Would mornings or afternoons suit you better for a quick call?

  Are you free for a quick 10-minute call later today? You can reply here or call/text me directly at (415) 555-0100. Prefer to pick a slot yourself? Grab a time here: https://cal.example.com/lumen-realty

  Warm regards,
  Maya
  Lumen Realty
  lumenrealty.example · (415) 555-0100

  SMS
  ------------------------------------------------------------
  Hi Jordan, it's Maya from Lumen Realty. Thanks for your message about 142 Maple Street — yes, it's still available! When's a good time for a quick call? You can reply right here. - Maya

================================================================
  Lead Card
  ---------
  Temperature : HOT  (100/100)
  Source      : Zillow
  Intent      : buyer
  Interested  : 142 Maple Street
  Budget      : $625k
  Timeline    : in the next couple of weeks  (urgency: high)
  Contact     : Jordan Blake
  Email       : jordan.blake@email.com
  Phone       : (415) 555-0132
  Asked       : Is it still available?; Could someone give me a call?
  Next step   : [NOW] Send the reply, then call Jordan today — hot lead: clear intent, wants to move in the next couple of weeks, and left a direct contact.
================================================================
```

Every draft is also saved as CRM-ready JSON
([`demos/sample-output/sample-reply.json`](demos/sample-output/sample-reply.json)) —
the parsed insight *and* the drafted reply:

```json
{
  "source": "Zillow",
  "insight": {
    "intent": "buyer",
    "contact_name": "Jordan Blake",
    "email": "jordan.blake@email.com",
    "phone": "(415) 555-0132",
    "budget": 625000,
    "property_interest": "142 Maple Street",
    "timeline": "in the next couple of weeks",
    "urgency": "high",
    "questions": ["Is it still available?", "Could someone give me a call?"],
    "score": 100,
    "temperature": "hot",
    "recommended_priority": "now"
  },
  "draft": {
    "email_subject": "Re: your enquiry about 142 Maple Street",
    "email_body": "Hi Jordan, ...",
    "sms_body": "Hi Jordan, it's Maya from Lumen Realty. ..."
  }
}
```

---

## Add Claude (optional)

The mock engine already parses and drafts with zero keys. Add Claude to switch
the understanding and phrasing from the stdlib mock to the model:

```bash
pip install anthropic
export ANTHROPIC_API_KEY=sk-ant-...
python3 -m leadreply reply "Hi, is the 2-bed in Oakland still available?"
```

LeadReply prints which engine is active at startup and **always falls back to
the mock** if the key or SDK is missing — so the demo and tests never break.

---

## Configure it

Defaults ship for a sample "Lumen Realty / Maya" brokerage. Override them with a
`leadreply.config.json` in your working directory (copy
[`examples/leadreply.config.example.json`](examples/leadreply.config.example.json))
or with environment variables (`LEADREPLY_BUSINESS_NAME`, `LEADREPLY_AGENT_NAME`,
`LEADREPLY_TONE`, `LEADREPLY_PHONE`, `LEADREPLY_BOOKING_LINK`).

```json
{
  "business_name": "Your Business",
  "agent_name": "Maya",
  "tone": "warm, helpful, and professional",
  "signature": "yourbrand.com · (000) 000-0000",
  "reply_phone": "(000) 000-0000",
  "booking_link": "https://cal.example.com/your-brand",
  "service_areas": ["Downtown", "Riverside", "The Heights"]
}
```

---

## Features

| Capability | In this free reference | Roadmap |
| --- | --- | --- |
| **Parse** an inbound lead (intent, contact, budget, interest, timeline, questions, source) | ✅ | Attachments, multi-message threads |
| **Draft** a warm reply in **email + SMS** variants | ✅ | WhatsApp & Messenger variants |
| **Score** each lead hot / warm / cold (0-100) | ✅ | Configurable scoring, A/B tuning |
| **Suggest** the single best next action | ✅ | Per-team playbooks |
| **CRM-ready JSON** per lead (`replies/<id>.json` + `replies.jsonl`) | ✅ | Native CRM integrations (HubSpot, Salesforce, Follow Up Boss) |
| Understanding & phrasing | MockEngine (stdlib) or Claude | Proprietary reply-eval + brand-voice layer |
| Channels / inbox | Drafts you copy & send | Inbox & CRM integrations, **opt-in auto-send** |
| Language | English | Multi-language |

---

## What it does / does NOT do

**It does:**
- Parse a messy inbound lead message into clean, structured fields.
- Draft a warm, on-brand reply as both an **email** and an **SMS**.
- Score the lead and suggest one concrete next action.
- Run free, self-hosted, with zero keys in mock mode.

**It does NOT:**
- **Send anything on your behalf by default.** It drafts; a human reviews and
  sends. (Auto-send is an opt-in item on the roadmap.)
- Replace human judgment — it gets the first reply out fast so you never go cold,
  but your team owns the relationship and the close.
- Ship the production prompt, reply-eval, and brand-voice tuning layer. That is
  **proprietary to DM WebSoft** and intentionally not part of this public
  reference. The prompts here (`leadreply/prompts.py`) are simplified on purpose.

---

## Don't want to self-host?

**DM WebSoft will set it up, host it, and wire it to your CRM** — your brand
voice, your channels, your inbox, your pipeline. See
**[dmwebsoft.com](https://www.dmwebsoft.com)**.

📞 **Talk to us:** ✉️ [bhargav@dmwebsoft.com](mailto:bhargav@dmwebsoft.com)  ·  💬 WhatsApp [+91 97128 00450](https://wa.me/919712800450)

---

Built by DMAI — the AI studio at DM WebSoft.
