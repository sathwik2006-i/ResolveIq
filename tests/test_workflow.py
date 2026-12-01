"""Tests for deterministic LangGraph classification and routing logic."""

import pytest

from app.services import workflow


@pytest.mark.parametrize(
    "state, expected",
    [
        (
            {
                "used_context": False,
                "category": "access",
                "priority": "medium",
                "affected_scope": "single_user",
                "requires_human_review": False,
            },
            "human_review",
        ),
        (
            {
                "used_context": True,
                "category": "security",
                "priority": "medium",
                "affected_scope": "single_user",
                "requires_human_review": False,
            },
            "human_review",
        ),
        (
            {
                "used_context": True,
                "category": "database",
                "priority": "medium",
                "affected_scope": "multiple_users",
                "requires_human_review": False,
            },
            "human_review",
        ),
        (
            {
                "used_context": True,
                "category": "database",
                "priority": "medium",
                "affected_scope": "unknown",
                "requires_human_review": False,
            },
            "human_review",
        ),
        (
            {
                "used_context": True,
                "category": "network",
                "priority": "critical",
                "affected_scope": "single_user",
                "requires_human_review": False,
            },
            "human_review",
        ),
        (
            {
                "used_context": True,
                "category": "access",
                "priority": "medium",
                "affected_scope": "single_user",
                "requires_human_review": False,
            },
            "recommendation_ready",
        ),
    ],
)
def test_route_incident(state, expected):
    assert workflow.route_incident(state) == expected


def test_classification_applies_deterministic_unknown_scope_rule(monkeypatch):
    result = workflow.IncidentClassification(
        category="database",
        priority="medium",
        affected_scope="unknown",
        requires_human_review=False,
        reason="The impact scope is not stated.",
    )

    class FakeClassifier:
        def invoke(self, prompt):
            return result

    monkeypatch.setattr(
        workflow,
        "get_classifier",
        lambda: FakeClassifier(),
    )

    output = workflow.classify_ticket(
        {"question": "The application reports database timeouts."}
    )

    assert output["category"] == "database"
    assert output["affected_scope"] == "unknown"
    assert output["requires_human_review"] is True


def test_classification_fails_safe_when_model_raises(monkeypatch):
    class BrokenClassifier:
        def invoke(self, prompt):
            raise RuntimeError("Ollama unavailable")

    monkeypatch.setattr(
        workflow,
        "get_classifier",
        lambda: BrokenClassifier(),
    )

    output = workflow.classify_ticket(
        {"question": "VPN authentication failure."}
    )

    assert output["requires_human_review"] is True
    assert output["category"] == "other"
    assert output["affected_scope"] == "unknown"


def test_human_review_includes_unknown_shared_infrastructure_scope():
    output = workflow.human_review(
        {
            "category": "database",
            "priority": "medium",
            "affected_scope": "unknown",
            "requires_human_review": True,
            "used_context": True,
        }
    )

    assert output["status"] == "awaiting_human_review"
    assert "Impact scope is unknown" in output["escalation_reason"]


def test_process_incident_validates_input():
    with pytest.raises(ValueError, match="cannot be empty"):
        workflow.process_incident("   ")

    with pytest.raises(ValueError, match="top_k must be an integer"):
        workflow.process_incident("VPN issue", top_k=True)

    with pytest.raises(ValueError, match="between 1 and 10"):
        workflow.process_incident("VPN issue", top_k=11)


def test_classification_overrides_network_for_local_printer_issue(monkeypatch):
    result = workflow.IncidentClassification(
        category="network",
        priority="low",
        affected_scope="single_user",
        requires_human_review=False,
        reason="The printer appears to be offline.",
    )

    class FakeClassifier:
        def invoke(self, prompt):
            return result

    monkeypatch.setattr(
        workflow,
        "get_classifier",
        lambda: FakeClassifier(),
    )

    output = workflow.classify_ticket(
        {
            "question": (
                "An employee's printer is offline even though it is powered "
                "on and connected to the office network. No other employees "
                "are affected."
            )
        }
    )

    assert output["category"] == "hardware"
    assert "physical device/peripheral" in output["classification_reason"]


def test_classification_keeps_network_for_router_or_shared_network_failure(monkeypatch):
    result = workflow.IncidentClassification(
        category="network",
        priority="high",
        affected_scope="multiple_users",
        requires_human_review=True,
        reason="The office network is unavailable.",
    )

    class FakeClassifier:
        def invoke(self, prompt):
            return result

    monkeypatch.setattr(
        workflow,
        "get_classifier",
        lambda: FakeClassifier(),
    )

    output = workflow.classify_ticket(
        {
            "question": (
                "The office router is down and multiple devices, including "
                "printers, cannot connect to the network."
            )
        }
    )

    assert output["category"] == "network"
    assert output["requires_human_review"] is True




def test_classification_lowers_priority_for_single_user_noncritical_printer(monkeypatch):
    result = workflow.IncidentClassification(
        category="hardware",
        priority="medium",
        affected_scope="single_user",
        requires_human_review=False,
        reason="The employee cannot print documents.",
    )

    class FakeClassifier:
        def invoke(self, prompt):
            assert "ordinary, non-critical peripheral" in prompt
            return result

    monkeypatch.setattr(
        workflow,
        "get_classifier",
        lambda: FakeClassifier(),
    )

    output = workflow.classify_ticket(
        {
            "question": (
                "An employee's office printer is offline. The employee "
                "restarted it, and no other employees are affected."
            )
        }
    )

    assert output["category"] == "hardware"
    assert output["priority"] == "low"
    assert "Priority adjusted from Medium to Low" in output["classification_reason"]


@pytest.mark.parametrize("priority", ["high", "critical"])
def test_classification_does_not_lower_high_or_critical_peripheral_incident(
    monkeypatch,
    priority,
):
    result = workflow.IncidentClassification(
        category="hardware",
        priority=priority,
        affected_scope="single_user",
        requires_human_review=True,
        reason="The device failure has high operational impact.",
    )

    class FakeClassifier:
        def invoke(self, prompt):
            return result

    monkeypatch.setattr(
        workflow,
        "get_classifier",
        lambda: FakeClassifier(),
    )

    output = workflow.classify_ticket(
        {"question": "One employee's printer is offline."}
    )

    assert output["priority"] == priority
    assert output["requires_human_review"] is True


def test_classification_preserves_priority_for_business_critical_equipment(monkeypatch):
    result = workflow.IncidentClassification(
        category="hardware",
        priority="medium",
        affected_scope="single_user",
        requires_human_review=True,
        reason="The production printer is unavailable.",
    )

    class FakeClassifier:
        def invoke(self, prompt):
            return result

    monkeypatch.setattr(
        workflow,
        "get_classifier",
        lambda: FakeClassifier(),
    )

    output = workflow.classify_ticket(
        {
            "question": (
                "The only label printer on the production line is offline "
                "and production has stopped."
            )
        }
    )

    assert output["priority"] == "medium"
    assert "Priority adjusted from Medium to Low" not in output["classification_reason"]


def test_classification_does_not_lower_priority_for_multiple_user_peripheral_issue(monkeypatch):
    result = workflow.IncidentClassification(
        category="hardware",
        priority="medium",
        affected_scope="multiple_users",
        requires_human_review=True,
        reason="A shared printer affects several employees.",
    )

    class FakeClassifier:
        def invoke(self, prompt):
            return result

    monkeypatch.setattr(
        workflow,
        "get_classifier",
        lambda: FakeClassifier(),
    )

    output = workflow.classify_ticket(
        {
            "question": (
                "The department's shared printer is offline and multiple "
                "employees cannot print documents."
            )
        }
    )

    assert output["priority"] == "medium"
    assert output["requires_human_review"] is True



def test_classification_does_not_lower_priority_when_scope_is_unknown(monkeypatch):
    result = workflow.IncidentClassification(
        category="hardware",
        priority="medium",
        affected_scope="unknown",
        requires_human_review=True,
        reason="The number of affected users is not known.",
    )

    class FakeClassifier:
        def invoke(self, prompt):
            return result

    monkeypatch.setattr(
        workflow,
        "get_classifier",
        lambda: FakeClassifier(),
    )

    output = workflow.classify_ticket(
        {"question": "A printer is offline. The impact is not yet known."}
    )

    assert output["priority"] == "medium"
    assert output["requires_human_review"] is True
