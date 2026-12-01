"""Tests for semantic retrieval of verified historical incidents."""

from langchain_core.documents import Document
import pytest

from app.services import similar_incident_service as similar_service


class FakeResolvedStore:
    def __init__(self, results):
        self.results = results
        self.queries = []

    def similarity_search_with_score(self, query, k):
        self.queries.append((query, k))
        return self.results[:k]


def test_similar_search_returns_verified_historical_resolution(monkeypatch):
    fake_store = FakeResolvedStore([
        (
            Document(
                page_content="VPN credential issue",
                metadata={
                    "incident_id": "INC-OLD-001",
                    "description": "VPN rejected sign-in after password change.",
                    "category": "access",
                    "priority": "medium",
                    "affected_scope": "single_user",
                    "resolution_note": "Removed stale VPN credentials and signed in again.",
                    "resolved_at": "2026-11-20T10:00:00+00:00",
                    "resolution_verified": True,
                },
            ),
            0.12,
        )
    ])

    monkeypatch.setattr(
        similar_service,
        "list_verified_resolutions",
        lambda only_unindexed=False: [{"incident_id": "INC-OLD-001"}],
    )
    monkeypatch.setattr(similar_service, "_ensure_verified_records_are_indexed", lambda: 0)
    monkeypatch.setattr(similar_service, "get_resolved_incident_store", lambda: fake_store)

    results = similar_service.find_similar_resolved_incidents(
        "VPN fails after I updated my password.",
        category="access",
        top_k=3,
    )

    assert len(results) == 1
    assert results[0]["incident_id"] == "INC-OLD-001"
    assert results[0]["resolution_verified"] is True
    assert results[0]["similarity"] == 0.88
    assert "Category: access" in fake_store.queries[0][0]


def test_similar_search_skips_low_confidence_and_excluded_cases(monkeypatch):
    fake_store = FakeResolvedStore([
        (
            Document(
                page_content="unrelated",
                metadata={
                    "incident_id": "INC-OLD-002",
                    "description": "Old database outage",
                    "category": "database",
                    "priority": "high",
                    "affected_scope": "multiple_users",
                    "resolution_note": "Restarted service after approval.",
                    "resolution_verified": True,
                },
            ),
            0.8,
        ),
        (
            Document(
                page_content="same record",
                metadata={
                    "incident_id": "INC-EXCLUDE",
                    "description": "Current issue",
                    "category": "access",
                    "priority": "medium",
                    "affected_scope": "single_user",
                    "resolution_note": "Cleared approved credential cache.",
                    "resolution_verified": True,
                },
            ),
            0.1,
        ),
    ])

    monkeypatch.setattr(
        similar_service,
        "list_verified_resolutions",
        lambda only_unindexed=False: [{"incident_id": "INC-EXCLUDE"}],
    )
    monkeypatch.setattr(similar_service, "_ensure_verified_records_are_indexed", lambda: 0)
    monkeypatch.setattr(similar_service, "get_resolved_incident_store", lambda: fake_store)

    results = similar_service.find_similar_resolved_incidents(
        "Current issue description is long enough.",
        exclude_incident_id="INC-EXCLUDE",
    )
    assert results == []


def test_similar_search_rejects_invalid_input():
    with pytest.raises(ValueError):
        similar_service.find_similar_resolved_incidents("bad")


def test_similar_search_excludes_cross_category_incidents(monkeypatch):
    """A semantically close case from another category is not a similar incident."""
    fake_store = FakeResolvedStore([
        (
            Document(
                page_content="VPN authentication issue",
                metadata={
                    "incident_id": "INC-OLD-ACCESS",
                    "description": "Employee cannot authenticate to VPN.",
                    "category": "access",
                    "priority": "medium",
                    "affected_scope": "single_user",
                    "resolution_note": "Cleared stale VPN credentials and reconnected.",
                    "resolved_at": "2026-11-20T10:00:00+00:00",
                    "resolution_verified": True,
                },
            ),
            0.10,
        )
    ])

    monkeypatch.setattr(
        similar_service,
        "list_verified_resolutions",
        lambda only_unindexed=False: [{"incident_id": "INC-OLD-ACCESS"}],
    )
    monkeypatch.setattr(similar_service, "_ensure_verified_records_are_indexed", lambda: 0)
    monkeypatch.setattr(similar_service, "get_resolved_incident_store", lambda: fake_store)

    results = similar_service.find_similar_resolved_incidents(
        "Office printer is offline and cannot print documents.",
        category="hardware",
    )

    assert results == []


def test_similar_search_applies_stricter_distance_cutoff(monkeypatch):
    """A same-category but weaker semantic result must not be shown."""
    fake_store = FakeResolvedStore([
        (
            Document(
                page_content="Printer offline",
                metadata={
                    "incident_id": "INC-OLD-HARDWARE",
                    "description": "An office printer is offline.",
                    "category": "hardware",
                    "priority": "low",
                    "affected_scope": "single_user",
                    "resolution_note": "Restarted the printer and verified its network connection.",
                    "resolved_at": "2026-11-20T10:00:00+00:00",
                    "resolution_verified": True,
                },
            ),
            0.27,
        )
    ])

    monkeypatch.setattr(
        similar_service,
        "list_verified_resolutions",
        lambda only_unindexed=False: [{"incident_id": "INC-OLD-HARDWARE"}],
    )
    monkeypatch.setattr(similar_service, "_ensure_verified_records_are_indexed", lambda: 0)
    monkeypatch.setattr(similar_service, "get_resolved_incident_store", lambda: fake_store)
    monkeypatch.setattr(similar_service, "MAX_SIMILAR_INCIDENT_DISTANCE", 0.25)

    results = similar_service.find_similar_resolved_incidents(
        "Office printer is offline and cannot print documents.",
        category="hardware",
    )

    assert results == []
