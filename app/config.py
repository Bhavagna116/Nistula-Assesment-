"""
config.py — Application configuration loaded from environment variables.

Uses pydantic-settings for validated, typed config values.
"""

import os
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Typed settings loaded from .env or environment."""

    # Claude API
    anthropic_api_key: str
    claude_model: str = "claude-sonnet-4-5"

    # App meta
    app_name: str = "Nistula Guest Messaging API"
    app_version: str = "1.0.0"
    debug: bool = False

    # Timeouts (seconds)
    claude_timeout: int = 30

    @field_validator("anthropic_api_key")
    @classmethod
    def api_key_must_not_be_placeholder(cls, v: str) -> str:
        if v in ("your_anthropic_api_key_here", "", "sk-placeholder"):
            raise ValueError(
                "ANTHROPIC_API_KEY is not set. "
                "Copy .env.example → .env and add your real API key."
            )
        return v

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (singleton)."""
    return Settings()
