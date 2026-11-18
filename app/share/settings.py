"""The only module that reads configuration: config/demo.toml and .env (ADR 0004).

First version, written for Ask: it holds the language-model settings. Watch's settings
(run date, λ, thresholds) are added here too.
"""

from __future__ import annotations

import os
import tomllib
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG_FILE = ROOT / "config" / "demo.toml"
ENV_FILE = ROOT / ".env"


@cache
def config() -> dict:
    with CONFIG_FILE.open("rb") as f:
        return tomllib.load(f)


def default_language() -> str:
    """The language when nothing says otherwise: `[language] default`, "vi" when not set."""
    return config().get("language", {}).get("default", "vi")


def secret(name: str) -> str | None:
    """A secret from the environment, or else from .env. None when it is not set."""
    if os.environ.get(name):
        return os.environ[name]
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() == name and value.strip():
                return value.strip().strip("'\"")
    return None
