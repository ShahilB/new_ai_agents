from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class Settings:
    app_name: str = "AI Customer Support Agent"
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    chat_model: str = os.getenv("OLLAMA_CHAT_MODEL", "llama3.2:latest")
    embedding_model: str = os.getenv("OLLAMA_EMBED_MODEL", "mxbai-embed-large:latest")
    retrieval_top_k: int = int(os.getenv("RETRIEVAL_TOP_K", "4"))
    kb_chunk_size: int = int(os.getenv("KB_CHUNK_SIZE", "700"))
    kb_chunk_overlap: int = int(os.getenv("KB_CHUNK_OVERLAP", "120"))
    return_window_days: int = int(os.getenv("RETURN_WINDOW_DAYS", "7"))
    data_dir: Path = BASE_DIR / "data"
    knowledge_base_dir: Path = data_dir / "knowledge_base"
    orders_path: Path = data_dir / "orders.json"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
