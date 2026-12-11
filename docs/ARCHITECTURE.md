# LeadReply architecture

LeadReply is a small, readable Python package. The core is a simple, linear
pipeline — read an inbound lead, extract the facts, score it, and draft a reply
— driven by a swappable **engine**.

```
leadreply/
  cli.py        # demo / reply / chat entry points
  agent.py      # LeadReplyAgent — ties extract + draft together (ReplyResult)
  parse.py      # InboundLead + LeadInsight dataclasses, source detection
  score.py      # score(), recommended_action(), the printable Lead Card
  reply.py      # ReplyDraft dataclass + the natural email/SMS builders
  engine.py     # MockEngine (stdlib) + ClaudeEngine (optional) + get_engine()
  prompts.py    # simplified reference prompts (see IP note)
  config.py     # defaults + file + env config (business, agent, tone, channels)
  store.py      # save reply cards to replies/<id>.json and replies.jsonl
```

## The pipeline

```
   inbound message (form / Zillow / Facebook / email / DM)
            │
            ▼
   engine.extract(inbound)  ──►  LeadInsight
            │   intent, contact, budget, interest, timeline/urgency,
            │   the questions asked, and the source
            ▼
   score(insight)  ──►  (temperature, points 0-100)
   recommended_action(insight)  ──►  (priority, next step)
            │
            ▼
   engine.draft(insight, config)  ──►  ReplyDraft
            │   email_subject + email_body + sms_body
            ▼
   store.save_reply(result)  ──►  replies/<id>.json  +  replies.jsonl
```

## The two layers

- **Agent (deterministic glue):** `LeadReplyAgent.handle()` calls the engine to
  extract, then to draft, and bundles the two into a `ReplyResult`. No branching
  logic of its own — the intelligence lives in the engine and the scorer.
- **Engine (swappable):** owns *understanding and wording*.
  - `MockEngine` — pure stdlib regex/keyword extraction and templated-but-natural
    drafting. Deterministic, offline, zero dependencies. Used for the demo, the
    tests, and offline operation.
  - `ClaudeEngine` — uses the Anthropic API when the SDK and `ANTHROPIC_API_KEY`
    are present; it always runs the deterministic extractor first so it never
    regresses, and falls back to the mock drafter on any error.

`get_engine()` picks the best available engine and prints which one is active.

## Scoring

`score()` returns `(temperature, points)`:

- **points (0-100)** measure completeness across the captured fields — intent,
  a contact channel, budget, a named interest, a timeline, and whether the lead
  actually asked something.
- **temperature** layers in buying signals. A lead is **hot** when it is
  substantially complete *and* urgent (wants to move soon) *and* left a way to
  reach them; **warm** at ≥40 points; otherwise **cold**.

`recommended_action()` turns the temperature into one concrete next step for a
human: call now, follow up today (naming the single biggest gap), or nurture.

## What is not here

The production LeadReply from DM WebSoft uses a proprietary prompt, reply-eval,
and brand-voice tuning layer that is not part of this public reference. See
`prompts.py` for the note, and the README for how to have it set up, hosted,
and wired to your CRM and inbox.
