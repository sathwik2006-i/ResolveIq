"""FastAPI integration tests using a temporary SQLite database."""

from fastapi.testclient import TestClient

import app.main as main_module


def test_triage_persists_incident_and_returns_id(
    isolated_database,
    monkeypatch,
):
    fake_result = {
        "category": "access",
        "priority": "medium",
        "affected_scope": "single_user",
        "classification_reason": "Single-user VPN access issue.",
        "answer": "Verify the username and approved identity portal.",
        "sources": [
            {
                "source": "vpn_troubleshooting.md",
                "page": None,
                "chunk_id": 1,
                "distance": 0.12,
                "excerpt": "Verify the username.",
            }
        ],
        "used_context": True,
        "status": "recommendation_ready",
        "escalation_reason": "",
    }

    monkeypatch.setattr(
        main_module,
        "process_incident",
        lambda question, top_k: fake_result,
    )

    with TestClient(main_module.app) as client:
        response = client.post(
            "/api/v1/incidents/triage",
            json={
                "question": "One employee cannot authenticate to VPN.",
                "top_k": 4,
            },
        )

        assert response.status_code == 200
        created = response.json()
        assert created["incident_id"].startswith("INC-")
        assert created["category"] == "access"
        assert created["status"] == "recommendation_ready"

        # Verify list endpoint
        listing = client.get("/api/v1/incidents")
        assert listing.status_code == 200
        assert listing.json()["count"] == 1

        # Verify detail endpoint
        detail = client.get(
            f"/api/v1/incidents/{created['incident_id']}"
        )
        assert detail.status_code == 200
        assert detail.json()["incident_id"] == created["incident_id"]

        # Verify status update endpoint
        update = client.patch(
            f"/api/v1/incidents/{created['incident_id']}/status",
            json={"status": "in_progress"},
        )
        assert update.status_code == 200
        assert update.json()["status"] == "in_progress"

        # Verify analytics endpoint
        analytics = client.get("/api/v1/analytics/summary?days=7")
        assert analytics.status_code == 200
        assert analytics.json()["total_incidents"] == 1
        assert analytics.json()["priority_counts"]["medium"] == 1


def test_incidents_endpoint_rejects_invalid_filter(isolated_database):
    with TestClient(main_module.app) as client:
        response = client.get(
            "/api/v1/incidents?priority=urgent"
        )
        assert response.status_code == 422


def test_status_endpoint_rejects_invalid_status(
    isolated_database,
    sample_incident_result,
):
    from app.services.incident_store import create_incident

    incident = create_incident(
        "VPN login failure.",
        sample_incident_result,
    )

    with TestClient(main_module.app) as client:
        response = client.patch(
            f"/api/v1/incidents/{incident['incident_id']}/status",
            json={"status": "not_a_valid_status"},
        )
        assert response.status_code == 422


def test_dashboard_and_static_assets_are_served(isolated_database):
    with TestClient(main_module.app) as client:
        dashboard = client.get("/dashboard")
        assert dashboard.status_code == 200
        assert "Incident Operations" in dashboard.text

        javascript = client.get("/static/app.js")
        assert javascript.status_code == 200


def test_faq_endpoints_and_feedback(isolated_database):
    with TestClient(main_module.app) as client:
        listing = client.get("/api/v1/faqs")
        assert listing.status_code == 200
        assert listing.json()["count"] >= 8

        filtered = client.get("/api/v1/faqs?category=network")
        assert filtered.status_code == 200
        assert all(item["category"] == "network" for item in filtered.json()["faqs"])

        faq_id = "http-403"
        vote = client.post(
            f"/api/v1/faqs/{faq_id}/feedback",
            json={"helpful": True},
        )
        assert vote.status_code == 200
        assert vote.json()["helpful_count"] == 1

        detail = client.get(f"/api/v1/faqs/{faq_id}")
        assert detail.status_code == 200
        assert detail.json()["helpful_count"] == 1

        missing = client.get("/api/v1/faqs/not-a-real-faq")
        assert missing.status_code == 404


def test_resolved_status_requires_note_and_indexes_resolution(
    isolated_database,
    sample_incident_result,
    monkeypatch,
):
    from app.services.incident_store import create_incident

    incident = create_incident("VPN sign-in fails after password reset.", sample_incident_result)
    indexed_ids = []

    def fake_index(record):
        indexed_ids.append(record["incident_id"])
        from app.services.incident_store import mark_incident_similarity_indexed
        mark_incident_similarity_indexed(record["incident_id"])
        return True

    monkeypatch.setattr(main_module, "index_resolved_incident", fake_index)

    with TestClient(main_module.app) as client:
        missing_note = client.patch(
            f"/api/v1/incidents/{incident['incident_id']}/status",
            json={"status": "resolved"},
        )
        assert missing_note.status_code == 422

        resolved = client.patch(
            f"/api/v1/incidents/{incident['incident_id']}/status",
            json={
                "status": "resolved",
                "resolution_note": "Removed the expired saved credential and signed in again with the current password.",
            },
        )
        assert resolved.status_code == 200
        body = resolved.json()
        assert body["status"] == "resolved"
        assert body["resolution_verified"] is True
        assert body["similarity_indexed"] is True
        assert indexed_ids == [incident["incident_id"]]
