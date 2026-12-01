"""Tests for SQLite incident persistence and analytics."""

import pytest

from app.services import incident_store


def test_create_and_get_incident(isolated_database, sample_incident_result):
    created = incident_store.create_incident(
        "One employee cannot authenticate with the corporate VPN.",
        sample_incident_result,
    )

    assert created["incident_id"].startswith("INC-")
    assert created["category"] == "access"
    assert created["priority"] == "medium"
    assert created["status"] == "recommendation_ready"
    assert created["used_context"] is True
    assert created["resolution_verified"] is False
    assert created["similarity_indexed"] is False
    assert created["similar_incidents"] == []
    assert created["sources"][0]["source"] == "vpn_troubleshooting.md"

    fetched = incident_store.get_incident(created["incident_id"])
    assert fetched == created


def test_get_missing_incident_returns_none(isolated_database):
    assert incident_store.get_incident("INC-DOES-NOT-EXIST") is None


def test_list_incidents_filters_and_paginates(
    isolated_database,
    sample_incident_result,
):
    first = incident_store.create_incident(
        "VPN login fails for one employee.",
        sample_incident_result,
    )

    database_result = {
        **sample_incident_result,
        "category": "database",
        "priority": "high",
        "affected_scope": "multiple_users",
        "status": "awaiting_human_review",
    }
    second = incident_store.create_incident(
        "Multiple users report database timeouts.",
        database_result,
    )

    all_records = incident_store.list_incidents(limit=10)
    assert len(all_records) == 2
    assert {item["incident_id"] for item in all_records} == {
        first["incident_id"], second["incident_id"]
    }

    high_records = incident_store.list_incidents(priority="high")
    assert len(high_records) == 1
    assert high_records[0]["category"] == "database"

    pending_records = incident_store.list_incidents(
        status="awaiting_human_review"
    )
    assert len(pending_records) == 1

    access_records = incident_store.list_incidents(category="access")
    assert len(access_records) == 1

    page = incident_store.list_incidents(limit=1, offset=0)
    assert len(page) == 1


def test_update_incident_status(isolated_database, sample_incident_result):
    created = incident_store.create_incident(
        "VPN login failure.", sample_incident_result
    )

    updated = incident_store.update_incident_status(
        created["incident_id"], "in_progress"
    )

    assert updated is not None
    assert updated["status"] == "in_progress"
    assert updated["updated_at"] >= created["updated_at"]


def test_update_missing_incident_returns_none(isolated_database):
    result = incident_store.update_incident_status(
        "INC-MISSING", "resolved"
    )
    assert result is None


def test_update_rejects_invalid_status(isolated_database):
    with pytest.raises(ValueError, match="Invalid status"):
        incident_store.update_incident_status(
            "INC-MISSING", "delete_everything"
        )


def test_analytics_counts_records_correctly(
    isolated_database,
    sample_incident_result,
):
    incident_store.create_incident(
        "VPN login failure.", sample_incident_result
    )

    second_result = {
        **sample_incident_result,
        "category": "database",
        "priority": "critical",
        "affected_scope": "multiple_users",
        "status": "awaiting_human_review",
    }
    incident_store.create_incident(
        "Database service outage.", second_result
    )

    analytics = incident_store.get_incident_analytics(days=7)

    assert analytics["total_incidents"] == 2
    assert analytics["awaiting_review"] == 1
    assert analytics["high_priority"] == 1
    assert analytics["resolved_or_closed"] == 0
    assert analytics["priority_counts"]["medium"] == 1
    assert analytics["priority_counts"]["critical"] == 1
    assert analytics["category_counts"]["access"] == 1
    assert analytics["category_counts"]["database"] == 1
    assert len(analytics["daily_counts"]) == 7
    assert sum(day["count"] for day in analytics["daily_counts"]) == 2


def test_analytics_rejects_invalid_days(isolated_database):
    with pytest.raises(ValueError):
        incident_store.get_incident_analytics(days=0)

    with pytest.raises(ValueError):
        incident_store.get_incident_analytics(days=31)

    with pytest.raises(ValueError):
        incident_store.get_incident_analytics(days=True)


def test_resolved_incident_requires_and_saves_verified_note(
    isolated_database,
    sample_incident_result,
):
    created = incident_store.create_incident(
        "VPN authentication fails after password reset.",
        sample_incident_result,
    )

    with pytest.raises(ValueError, match="verified resolution"):
        incident_store.update_incident_status(
            created["incident_id"],
            "resolved",
        )

    resolved = incident_store.update_incident_status(
        created["incident_id"],
        "resolved",
        "Cleared the stale VPN credential and reconnected using the updated password.",
    )

    assert resolved["status"] == "resolved"
    assert resolved["resolution_verified"] is True
    assert resolved["resolution_note"].startswith("Cleared the stale VPN")
    assert resolved["resolved_at"]
    assert resolved["similarity_indexed"] is False

    verified = incident_store.list_verified_resolutions()
    assert len(verified) == 1
    assert verified[0]["incident_id"] == created["incident_id"]

    assert incident_store.mark_incident_similarity_indexed(created["incident_id"])
    fetched = incident_store.get_incident(created["incident_id"])
    assert fetched["similarity_indexed"] is True


def test_reopening_incident_removes_it_from_verified_history(
    isolated_database,
    sample_incident_result,
):
    created = incident_store.create_incident(
        "VPN login failure after a password update.",
        sample_incident_result,
    )
    incident_store.update_incident_status(
        created["incident_id"],
        "resolved",
        "Cleared the cached credential and reconnected using the updated password.",
    )
    assert len(incident_store.list_verified_resolutions()) == 1

    reopened = incident_store.update_incident_status(
        created["incident_id"],
        "in_progress",
    )
    assert reopened["resolution_verified"] is False
    assert reopened["similarity_indexed"] is False
    assert incident_store.list_verified_resolutions() == []


def test_initialize_database_migrates_legacy_incident_table(tmp_path, monkeypatch):
    import sqlite3

    legacy_database = tmp_path / "legacy.db"
    connection = sqlite3.connect(legacy_database)
    connection.execute(
        """
        CREATE TABLE incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            incident_id TEXT NOT NULL UNIQUE,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            priority TEXT NOT NULL,
            affected_scope TEXT NOT NULL,
            classification_reason TEXT NOT NULL DEFAULT '',
            recommendation TEXT NOT NULL DEFAULT '',
            sources_json TEXT NOT NULL DEFAULT '[]',
            used_context INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL,
            escalation_reason TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    connection.commit()
    connection.close()

    monkeypatch.setattr(incident_store, "DATABASE_PATH", legacy_database)
    incident_store.initialize_database()

    with sqlite3.connect(legacy_database) as migrated:
        columns = {row[1] for row in migrated.execute("PRAGMA table_info(incidents)")}
        tables = {row[0] for row in migrated.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    assert {
        "resolution_note",
        "resolution_verified",
        "resolved_at",
        "similarity_indexed",
        "similar_incidents_json",
    }.issubset(columns)
    assert "faq_feedback" in tables
