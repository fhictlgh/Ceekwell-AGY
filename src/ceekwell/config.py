from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file.

    Note: Explicitly ignores OPENAI_API_KEY from the environment per user configuration;
    all LLM traffic goes through Portkey using PORTKEY_API_KEY and optional Portkey
    routing credentials.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    portkey_api_key: str = Field(default="", alias="PORTKEY_API_KEY")
    portkey_virtual_key: Optional[str] = Field(default=None, alias="PORTKEY_VIRTUAL_KEY")
    portkey_config_id: Optional[str] = Field(default=None, alias="PORTKEY_CONFIG_ID")
    portkey_provider: Optional[str] = Field(default=None, alias="PORTKEY_PROVIDER")
    provider_api_key: Optional[str] = Field(default=None, alias="PROVIDER_API_KEY")
    portkey_base_url: Optional[str] = Field(default=None, alias="PORTKEY_BASE_URL")

    llm_model: str = Field(default="gpt-6.1-sol", alias="LLM_MODEL")
    llm_timeout_s: int = Field(default=60, alias="LLM_TIMEOUT_S", ge=1)

    max_revisions: int = Field(default=6, alias="MAX_REVISIONS", ge=1)
    daily_call_cap: int = Field(default=2000, alias="DAILY_CALL_CAP", ge=0)

    max_question_chars: int = Field(default=300, alias="MAX_QUESTION_CHARS", ge=1)
    max_sql_chars: int = Field(default=1000, alias="MAX_SQL_CHARS", ge=1)
    max_note_chars: int = Field(default=300, alias="MAX_NOTE_CHARS", ge=1)

    debug_token: Optional[str] = Field(default=None, alias="DEBUG_TOKEN")
    content_dir: Path = Field(default=Path("./content"), alias="CONTENT_DIR")
