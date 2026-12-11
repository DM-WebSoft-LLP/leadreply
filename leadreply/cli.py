"""Command-line interface for LeadReply.

Subcommands: demo, reply, chat, plus --version.
Everything runs on bare stdlib Python 3.9+ in mock mode (zero keys, zero deps).
"""
from __future__ import annotations

import argparse
import sys

from leadreply import __version__
from leadreply.agent import LeadReplyAgent
from leadreply.config import load_config
from leadreply.engine import MockEngine, get_engine
from leadreply.parse import InboundLead
from leadreply.store import save_reply

# A realistic inbound Zillow lead for the `demo` command (deterministic).
DEMO_MESSAGE = (
    "Hi, I saw your listing for 142 Maple Street on Zillow and I'm really "
    "interested. Is it still available? We're hoping to buy in the next couple "
    "of weeks and our budget is around $625k. Could someone give me a call? "
    "Thanks - Jordan Blake, jordan.blake@email.com, (415) 555-0132"
)
DEMO_SOURCE = "Zillow"

_RULE = "=" * 64


def _print_result(result, inbound: InboundLead) -> None:
    print("  Inbound lead")
    print("  " + "-" * 60)
    for line in _wrap(inbound.message, 58):
        print(f"  {line}")
    print()
    print(result.draft.render())
    print()
    print(_RULE)
    print(result.card())
    print(_RULE)


def _wrap(text: str, width: int):
    import textwrap

    return textwrap.wrap(text, width=width) or [""]


def cmd_demo(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    engine = MockEngine(config)
    print(_RULE)
    print(f"  LeadReply demo  —  {config['business_name']}")
    print(f"  Engine: {engine.name} (deterministic, zero API keys)")
    print(f"  Inbound source: {DEMO_SOURCE}")
    print(_RULE)
    print()

    agent = LeadReplyAgent(config, engine)
    inbound = InboundLead(message=DEMO_MESSAGE, source=DEMO_SOURCE)
    result = agent.handle(inbound)
    _print_result(result, inbound)
    print()

    card_path, reply_id = save_reply(result, base_dir=args.replies_dir)
    print(f"  Reply {reply_id} saved to {card_path}")
    print(f"  Appended to {args.replies_dir}/replies.jsonl")
    return 0


def cmd_reply(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    engine = get_engine(config)
    agent = LeadReplyAgent(config, engine)

    message = args.message
    if not message or not message.strip():
        print("Nothing to reply to. Pass the inbound message in quotes, e.g.:")
        print('    python3 -m leadreply reply "Is 142 Maple St still available?"')
        return 1

    inbound = InboundLead(message=message, source=args.source)
    result = agent.handle(inbound)
    print()
    _print_result(result, inbound)
    print()
    card_path, reply_id = save_reply(result, base_dir=args.replies_dir)
    print(f"  Saved reply {reply_id} to {card_path}")
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    engine = get_engine(config)
    agent = LeadReplyAgent(config, engine)

    print()
    print("LeadReply interactive drafter. Paste an inbound lead message, then")
    print("press Enter on a blank line to draft a reply. (Ctrl-C to quit.)")
    print()

    try:
        while True:
            print("Paste inbound lead (blank line to send, Ctrl-C to quit):")
            lines = []
            while True:
                try:
                    line = input()
                except EOFError:
                    line = ""
                if line == "":
                    break
                lines.append(line)
            message = "\n".join(lines).strip()
            if not message:
                break
            inbound = InboundLead(message=message, source=args.source)
            result = agent.handle(inbound)
            print()
            _print_result(result, inbound)
            print()
            save_reply(result, base_dir=args.replies_dir)
    except KeyboardInterrupt:
        print("\n(ended)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="leadreply",
        description="LeadReply — a free AI agent that drafts an instant reply "
                    "to every inbound lead. A free AI Pod by DMAI (DM WebSoft).",
    )
    parser.add_argument(
        "--version", action="version", version=f"LeadReply {__version__}"
    )
    parser.add_argument(
        "--config", default="leadreply.config.json",
        help="Path to a config JSON file (optional).",
    )
    parser.add_argument(
        "--replies-dir", default="replies",
        help="Directory to save drafted reply cards (default: replies/).",
    )

    sub = parser.add_subparsers(dest="command")

    p_demo = sub.add_parser("demo", help="Draft a reply to a sample lead (no keys needed).")
    p_demo.set_defaults(func=cmd_demo)

    p_reply = sub.add_parser("reply", help="Draft a reply to one inbound message.")
    p_reply.add_argument("message", nargs="?", default="", help="The inbound lead message, in quotes.")
    p_reply.add_argument("--source", default=None, help="Where the lead came from, e.g. Zillow.")
    p_reply.set_defaults(func=cmd_reply)

    p_chat = sub.add_parser("chat", help="Paste a message, get a drafted reply; repeat.")
    p_chat.add_argument("--source", default=None, help="Where the leads come from, e.g. Email.")
    p_chat.set_defaults(func=cmd_chat)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        # Default to the demo so `python3 -m leadreply` does something useful.
        return cmd_demo(args)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
