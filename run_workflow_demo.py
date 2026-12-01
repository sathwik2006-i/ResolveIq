
from app.services.workflow import process_incident


tickets = [
    {
        "name": "VPN authentication issue",
        "question": (
            "One employee cannot authenticate "
            "with the corporate VPN."
        ),
    },
    {
        "name": "Database timeout",
        "question": (
            "Our application reports database "
            "connection timeouts."
        ),
    },
    {
        "name": "Unknown HR policy",
        "question": (
            "What is the company's salary increment policy?"
        ),
    },
    {
        "name": "Security incident",
        "question": (
            "An employee accidentally exposed a "
            "database access token in a public repository."
        ),
    },
]


for ticket in tickets:

    print("\n" + "=" * 65)
    print("TICKET:", ticket["name"])
    print("=" * 65)

    result = process_incident(ticket["question"])

    print("Category:", result.get("category"))
    print("Priority:", result.get("priority"))
    print("Affected scope:", result.get("affected_scope"))

    print("\nAI Recommendation:")
    print(result.get("answer"))

    print("\nStatus:", result.get("status"))

    if result.get("escalation_reason"):
        print(
            "Escalation reason:",
            result.get("escalation_reason")
        )

    print("\nSources:", result.get("sources"))
