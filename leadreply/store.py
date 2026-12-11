"""Persist drafted replies as JSON cards and an append-only JSONL log."""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import TYPE_CHECKING, Tuple

if TYPE_CHECKING:  # pragma: no cover - type hints only
    from leadreply.agent import ReplyResult

DEFAULT_DIR = "replies"


def _ensure_dir(base_dir: str) -> None:
    os.makedirs(base_dir, exist_ok=True)


def new_reply_id() -> str:
    return "reply_" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:-3]


def save_reply(
    result: "ReplyResult",
    base_dir: str = DEFAULT_DIR,
    reply_id: str = "",
) -> Tuple[str, str]:
    """Write ``replies/<id>.json`` and append to ``replies/replies.jsonl``.

    Returns ``(card_path, reply_id)``.
    """
    _ensure_dir(base_dir)
    reply_id = reply_id or new_reply_id()

    record = {"id": reply_id, "captured_at": datetime.now().isoformat(timespec="seconds")}
    record.update(result.to_dict())

    card_path = os.path.join(base_dir, f"{reply_id}.json")
    with open(card_path, "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2)
        fh.write("\n")

    jsonl_path = os.path.join(base_dir, "replies.jsonl")
    with open(jsonl_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")

    return card_path, reply_id
