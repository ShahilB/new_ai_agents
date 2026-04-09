from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent
DATA_DIR = PACKAGE_DIR / "data"
KNOWLEDGE_BASE_DIR = PACKAGE_DIR / "knowledge_base"

DATA_DIR.mkdir(parents=True, exist_ok=True)

load_dotenv(PROJECT_DIR / ".env")
load_dotenv(PACKAGE_DIR / ".env")

DEFAULT_DB_URL = f"sqlite+aiosqlite:///{(DATA_DIR / 'support_sessions.db').as_posix()}"


@dataclass(frozen=True)
class Settings:
    app_name: str
    model: str
    embedding_model: str
    db_url: str
    escalation_log_path: Path


def get_settings() -> Settings:
    return Settings(
        app_name=os.getenv("SUPPORT_AGENT_APP_NAME", "customer_support_agent"),
        model=os.getenv("SUPPORT_AGENT_MODEL", "gemini-2.5-flash"),
        embedding_model=os.getenv(
            "SUPPORT_AGENT_EMBEDDING_MODEL",
            "gemini-embedding-2-preview",
        ),
        db_url=os.getenv("SUPPORT_AGENT_DB_URL", DEFAULT_DB_URL),
        escalation_log_path=DATA_DIR / "escalations.jsonl",
    )


settings = get_settings()
