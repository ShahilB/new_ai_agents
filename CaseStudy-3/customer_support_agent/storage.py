from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import KNOWLEDGE_BASE_DIR, settings


def load_json_records(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def keyword_score(query: str, candidate: str) -> float:
    query_tokens = _tokenize(query)
    candidate_tokens = _tokenize(candidate)
    if not query_tokens or not candidate_tokens:
        return 0.0
    overlap = len(query_tokens & candidate_tokens)
    if overlap == 0:
        return 0.0
    return overlap / len(query_tokens)


def search_incidents(query: str, limit: int = 3) -> list[dict[str, Any]]:
    incidents = load_json_records(KNOWLEDGE_BASE_DIR / "incidents.json")
    ranked: list[tuple[float, dict[str, Any]]] = []
    for incident in incidents:
        searchable_text = " ".join(
            [
                incident["service"],
                incident["status"],
                incident["severity"],
                incident["summary"],
                incident["customer_impact"],
                " ".join(incident["recommended_actions"]),
            ]
        )
        score = keyword_score(query, searchable_text)
        if score > 0:
            ranked.append((score, incident))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [incident for _, incident in ranked[:limit]]


def append_escalation_record(record: dict[str, Any]) -> None:
    settings.escalation_log_path.parent.mkdir(parents=True, exist_ok=True)
    with settings.escalation_log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
