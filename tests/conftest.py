"""Shared pytest fixtures for ResolveIQ tests."""

import pytest

import app.services.incident_store as incident_store


@pytest.fixture

def isolated_database(tmp_path, monkeypatch):
    """Use a fresh temporary SQLite database for each test."""
    test_db = tmp_path / "resolveiq_test.db"
    monkeypatch.setattr(incident_store, "DATABASE_PATH", test_db)
    incident_store.initialize_database()
    return test_db


@pytest.fixture

def sample_incident_result():
    """A representative result returned by the LangGraph workflow."""
    return {
        "category": "access",
        "priority": "medium",
        "affected_scope": "single_user",
        "classification_reason": "One employee cannot authenticate to the VPN.",
        "answer": "Verify the corporate username and approved identity portal.",
        "sources": [
            {
                "source": "vpn_troubleshooting.md",
                "page": None,
                "chunk_id": 1,
                "distance": 0.12,
                "excerpt": "Confirm the current corporate username.",
            }
        ],
        "used_context": True,
        "status": "recommendation_ready",
        "escalation_reason": "",
    }
