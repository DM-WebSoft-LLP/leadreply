"""Configuration loading for LeadReply.

Defaults -> optional ``leadreply.config.json`` -> environment overrides.
Pure stdlib so it loads with no third-party packages.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

DEFAULTS: Dict[str, Any] = {
    "business_name": "Lumen Realty",
    "agent_name": "Maya",
    "tone": "warm, helpful, and professional",
    "signature": "lumenrealty.example · (415) 555-0100",
    "reply_phone": "(415) 555-0100",
    "booking_link": "https://cal.example.com/lumen-realty",
    # Channels LeadReply drafts for. (Sending is never automatic by default.)
    "channels": ["email", "sms"],
    # Known areas help the mock engine recognise a location.
    "service_areas": [
        "Mission District", "Noe Valley", "Sunset", "Richmond District",
        "Bernal Heights", "Pacific Heights", "SoMa", "Marina", "Oakland",
        "Berkeley",
    ],
}

# Map config keys to environment variable names for simple overrides.
_ENV_OVERRIDES = {
    "business_name": "LEADREPLY_BUSINESS_NAME",
    "agent_name": "LEADREPLY_AGENT_NAME",
    "tone": "LEADREPLY_TONE",
    "signature": "LEADREPLY_SIGNATURE",
    "reply_phone": "LEADREPLY_PHONE",
    "booking_link": "LEADREPLY_BOOKING_LINK",
}

DEFAULT_CONFIG_PATH = "leadreply.config.json"


def load_config(path: str = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Load configuration, layering file and environment over the defaults."""
    config: Dict[str, Any] = dict(DEFAULTS)

    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                file_config = json.load(fh)
            if isinstance(file_config, dict):
                config.update(file_config)
        except (OSError, ValueError) as exc:  # pragma: no cover - defensive
            print(f"[config] Could not read {path}: {exc}. Using defaults.")

    for key, env_name in _ENV_OVERRIDES.items():
        env_value = os.environ.get(env_name)
        if env_value:
            config[key] = env_value

    return config
