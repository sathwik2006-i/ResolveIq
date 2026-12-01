"""Curated FAQ knowledge center and feedback helpers."""

import json
from pathlib import Path
from typing import Any

from app.services.incident_store import (
    get_faq_feedback_summary,
    record_faq_feedback,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FAQ_FILE = PROJECT_ROOT / "data" / "faqs.json"


def _load_faqs() -> list[dict[str, Any]]:
    """Load the curated FAQ catalog from its version-controlled JSON file."""
    try:
        with FAQ_FILE.open("r", encoding="utf-8") as handle:
            records = json.load(handle)
    except FileNotFoundError as exc:
        raise RuntimeError(f"FAQ catalog not found: {FAQ_FILE}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("FAQ catalog contains invalid JSON.") from exc

    if not isinstance(records, list):
        raise RuntimeError("FAQ catalog must contain a JSON list.")

    return [item for item in records if isinstance(item, dict)]


def get_faq(faq_id: str) -> dict[str, Any] | None:
    """Return one FAQ plus its feedback counts."""
    for item in _load_faqs():
        if item.get("faq_id") == faq_id:
            summary = get_faq_feedback_summary(faq_id)
            return {
                **item,
                "helpful_count": summary["helpful_count"],
                "not_helpful_count": summary["not_helpful_count"],
            }
    return None


def list_faqs(
    query: str | None = None,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Search FAQs by phrase/tokens and optionally filter by category."""
    records = _load_faqs()
    normalized_query = (query or "").strip().casefold()
    tokens = [token for token in normalized_query.split() if token]
    normalized_category = (category or "").strip().casefold()

    matches: list[tuple[int, int, dict[str, Any]]] = []
    for position, item in enumerate(records):
        item_category = str(item.get("category", "")).casefold()
        if normalized_category and item_category != normalized_category:
            continue

        searchable = " ".join(
            [
                str(item.get("title", "")),
                str(item.get("question", "")),
                str(item.get("answer", "")),
                " ".join(str(tag) for tag in item.get("tags", [])),
            ]
        ).casefold()

        if not tokens:
            score = 0
        else:
            matched_tokens = sum(token in searchable for token in tokens)
            if matched_tokens == 0:
                continue
            score = matched_tokens
            if normalized_query and normalized_query in searchable:
                score += 3

        matches.append((score, position, item))

    matches.sort(key=lambda entry: (-entry[0], entry[1]))
    result = []
    for _, _, item in matches:
        summary = get_faq_feedback_summary(str(item.get("faq_id", "")))
        result.append({
            **item,
            "helpful_count": summary["helpful_count"],
            "not_helpful_count": summary["not_helpful_count"],
        })
    return result


def submit_faq_feedback(faq_id: str, helpful: bool) -> dict[str, int]:
    """Persist one helpful/not-helpful vote for a known FAQ."""
    if get_faq(faq_id) is None:
        raise ValueError("FAQ not found.")
    return record_faq_feedback(faq_id, helpful)
