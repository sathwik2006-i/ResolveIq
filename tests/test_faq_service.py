"""Tests for the FAQ catalog and user feedback persistence."""

from app.services import faq_service


def test_faq_catalog_returns_entries(isolated_database):
    result = faq_service.list_faqs()
    assert len(result) >= 8
    assert any(item["faq_id"] == "vpn-password-change" for item in result)
    assert all("answer" in item for item in result)


def test_faq_search_and_category_filter(isolated_database):
    vpn_results = faq_service.list_faqs(query="VPN password")
    assert vpn_results
    assert vpn_results[0]["faq_id"] == "vpn-password-change"

    access_results = faq_service.list_faqs(category="access")
    assert access_results
    assert all(item["category"] == "access" for item in access_results)


def test_faq_feedback_is_counted(isolated_database):
    first = faq_service.submit_faq_feedback("http-403", True)
    second = faq_service.submit_faq_feedback("http-403", False)

    assert first == {"helpful_count": 1, "not_helpful_count": 0}
    assert second == {"helpful_count": 1, "not_helpful_count": 1}

    faq = faq_service.get_faq("http-403")
    assert faq["helpful_count"] == 1
    assert faq["not_helpful_count"] == 1


def test_unknown_faq_feedback_is_rejected(isolated_database):
    try:
        faq_service.submit_faq_feedback("missing-faq", True)
    except ValueError as exc:
        assert "FAQ not found" in str(exc)
    else:
        raise AssertionError("Expected an unknown FAQ to be rejected")
