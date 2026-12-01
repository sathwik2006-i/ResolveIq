
"""
ResolveIQ - SQLite Incident Storage.

Responsibilities:
1. Initialize the SQLite database.
2. Persist incident classification and recommendations.
3. Store retrieved source references.
4. Retrieve individual incidents.
5. List and filter incidents.
6. Update incident status.
"""

import json
import sqlite3

from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Iterator
from uuid import uuid4


# ==================================================
# 1. DATABASE CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATABASE_PATH = PROJECT_ROOT / "data" / "resolveiq.db"


VALID_STATUSES = {
    "awaiting_human_review",
    "recommendation_ready",
    "in_progress",
    "resolved",
    "closed",
}


# ==================================================
# 2. UTILITY FUNCTIONS
# ==================================================

def get_current_timestamp() -> str:
    """Return the current UTC timestamp."""

    return datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )


def generate_incident_id() -> str:
    """Generate a unique human-readable incident ID."""

    date_part = datetime.now(timezone.utc).strftime("%Y%m%d")

    unique_part = uuid4().hex[:8].upper()

    return f"INC-{date_part}-{unique_part}"


# ==================================================
# 3. DATABASE CONNECTION
# ==================================================

@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    """
    Create a database connection.

    Automatically commits successful operations
    and rolls back failed operations.
    """

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=10,
    )

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 10000")

    try:
        yield connection
        connection.commit()

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


# ==================================================
# 4. INITIALIZE DATABASE
# ==================================================

def initialize_database() -> None:
    """Create the incidents table and indexes if absent."""

    with get_connection() as connection:

        connection.execute("PRAGMA journal_mode = WAL")

        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS incidents (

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

                resolution_note TEXT NOT NULL DEFAULT '',

                resolution_verified INTEGER NOT NULL DEFAULT 0,

                resolved_at TEXT NOT NULL DEFAULT '',

                similarity_indexed INTEGER NOT NULL DEFAULT 0,

                similar_incidents_json TEXT NOT NULL DEFAULT '[]',

                created_at TEXT NOT NULL,

                updated_at TEXT NOT NULL

            );


            CREATE INDEX IF NOT EXISTS
            idx_incidents_status
            ON incidents(status);


            CREATE INDEX IF NOT EXISTS
            idx_incidents_priority
            ON incidents(priority);


            CREATE INDEX IF NOT EXISTS
            idx_incidents_category
            ON incidents(category);


            CREATE INDEX IF NOT EXISTS
            idx_incidents_created_at
            ON incidents(created_at);

            """
        )

        # Migrate databases created by earlier ResolveIQ versions.
        existing_columns = {
            row["name"]
            for row in connection.execute("PRAGMA table_info(incidents)").fetchall()
        }
        migrations = {
            "resolution_note": "TEXT NOT NULL DEFAULT ''",
            "resolution_verified": "INTEGER NOT NULL DEFAULT 0",
            "resolved_at": "TEXT NOT NULL DEFAULT ''",
            "similarity_indexed": "INTEGER NOT NULL DEFAULT 0",
            "similar_incidents_json": "TEXT NOT NULL DEFAULT '[]'",
        }
        for column_name, column_definition in migrations.items():
            if column_name not in existing_columns:
                connection.execute(
                    f"ALTER TABLE incidents ADD COLUMN {column_name} {column_definition}"
                )

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS faq_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                faq_id TEXT NOT NULL,
                helpful INTEGER NOT NULL CHECK (helpful IN (0, 1)),
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_faq_feedback_faq_id ON faq_feedback(faq_id)"
        )


# ==================================================
# 5. CONVERT DATABASE ROW TO PYTHON DICTIONARY
# ==================================================

def row_to_dict(row: sqlite3.Row | None):

    if row is None:
        return None

    result = dict(row)

    try:
        result["sources"] = json.loads(
            result.pop("sources_json", "[]")
        )

    except (TypeError, json.JSONDecodeError):
        result["sources"] = []

    result["used_context"] = bool(
        result["used_context"]
    )

    try:
        result["similar_incidents"] = json.loads(
            result.pop("similar_incidents_json", "[]")
        )
    except (TypeError, json.JSONDecodeError):
        result["similar_incidents"] = []

    result["resolution_verified"] = bool(
        result.get("resolution_verified", 0)
    )
    result["similarity_indexed"] = bool(
        result.get("similarity_indexed", 0)
    )

    return result


# ==================================================
# 6. CREATE INCIDENT
# ==================================================

def create_incident(
    description: str,
    result: dict,
) -> dict:
    """
    Store a completed LangGraph incident result.

    The database stores classification, recommendation,
    source references and final workflow status.
    """

    incident_id = generate_incident_id()

    current_time = get_current_timestamp()

    sources = result.get("sources", [])

    sources_json = json.dumps(
        sources,
        ensure_ascii=False,
    )

    with get_connection() as connection:

        connection.execute(
            """
            INSERT INTO incidents (

                incident_id,
                description,
                category,
                priority,
                affected_scope,
                classification_reason,
                recommendation,
                sources_json,
                used_context,
                status,
                escalation_reason,
                similar_incidents_json,
                created_at,
                updated_at

            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,

            (
                incident_id,
                description,
                result.get("category", "other"),
                result.get("priority", "medium"),
                result.get("affected_scope", "unknown"),
                result.get("classification_reason", ""),
                result.get("answer", ""),
                sources_json,
                int(bool(result.get("used_context", False))),
                result.get("status", "awaiting_human_review"),
                result.get("escalation_reason", ""),
                json.dumps(result.get("similar_incidents", []), ensure_ascii=False),
                current_time,
                current_time,
            ),
        )

        row = connection.execute(
            """
            SELECT *
            FROM incidents
            WHERE incident_id = ?
            """,
            (incident_id,),
        ).fetchone()

        return row_to_dict(row)


# ==================================================
# 7. GET INCIDENT BY ID
# ==================================================

def get_incident(incident_id: str):
    """Retrieve one incident using its incident ID."""

    with get_connection() as connection:

        row = connection.execute(
            """
            SELECT *
            FROM incidents
            WHERE incident_id = ?
            """,
            (incident_id,),
        ).fetchone()

        return row_to_dict(row)


# ==================================================
# 8. LIST AND FILTER INCIDENTS
# ==================================================

def list_incidents(
    status: str | None = None,
    priority: str | None = None,
    category: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    """Return incidents with optional filters and pagination."""

    limit = max(1, min(int(limit), 100))
    offset = max(0, int(offset))

    query = "SELECT * FROM incidents WHERE 1=1"

    parameters = []

    if status is not None:
        query += " AND status = ?"
        parameters.append(status)

    if priority is not None:
        query += " AND priority = ?"
        parameters.append(priority)

    if category is not None:
        query += " AND category = ?"
        parameters.append(category)

    query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"

    parameters.extend([limit, offset])

    with get_connection() as connection:

        rows = connection.execute(
            query,
            parameters,
        ).fetchall()

        return [
            row_to_dict(row)
            for row in rows
        ]


# ==================================================
# 9. UPDATE INCIDENT STATUS
# ==================================================

def update_incident_status(
    incident_id: str,
    new_status: str,
    resolution_note: str | None = None,
):
    """Update status; a resolved incident needs a human-entered resolution note."""

    if new_status not in VALID_STATUSES:
        raise ValueError(
            f"Invalid status. Allowed values: "
            f"{', '.join(sorted(VALID_STATUSES))}"
        )

    current_time = get_current_timestamp()
    clean_note = (resolution_note or "").strip()

    with get_connection() as connection:
        existing = connection.execute(
            "SELECT incident_id FROM incidents WHERE incident_id = ?",
            (incident_id,),
        ).fetchone()
        if existing is None:
            return None

        if new_status == "resolved":
            if len(clean_note) < 10:
                raise ValueError(
                    "Enter at least 10 characters describing the verified resolution before marking an incident resolved."
                )

            connection.execute(
                """
                UPDATE incidents
                SET status = ?, resolution_note = ?, resolution_verified = 1,
                    resolved_at = ?, similarity_indexed = 0, updated_at = ?
                WHERE incident_id = ?
                """,
                (new_status, clean_note, current_time, current_time, incident_id),
            )
        elif new_status == "closed":
            # Preserve a previously verified resolution when an engineer closes it.
            connection.execute(
                """
                UPDATE incidents
                SET status = ?, updated_at = ?
                WHERE incident_id = ?
                """,
                (new_status, current_time, incident_id),
            )
        else:
            # Reopened or re-triaged incidents must not remain searchable as resolved cases.
            connection.execute(
                """
                UPDATE incidents
                SET status = ?, resolution_note = '', resolution_verified = 0,
                    similarity_indexed = 0, resolved_at = '', updated_at = ?
                WHERE incident_id = ?
                """,
                (new_status, current_time, incident_id),
            )

        row = connection.execute(
            "SELECT * FROM incidents WHERE incident_id = ?",
            (incident_id,),
        ).fetchone()

        return row_to_dict(row)


def list_verified_resolutions(only_unindexed: bool = False) -> list[dict]:
    """Return human-recorded resolutions eligible for semantic retrieval."""
    query = (
        "SELECT * FROM incidents "
        "WHERE resolution_verified = 1 AND status IN ('resolved', 'closed') "
        "AND length(trim(resolution_note)) >= 10 "
    )
    if only_unindexed:
        query += "AND similarity_indexed = 0 "
    query += "ORDER BY resolved_at DESC"

    with get_connection() as connection:
        rows = connection.execute(query).fetchall()
        return [row_to_dict(row) for row in rows]


def mark_incident_similarity_indexed(incident_id: str) -> bool:
    """Mark a verified resolution as available in the Chroma similarity index."""
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE incidents
            SET similarity_indexed = 1, updated_at = ?
            WHERE incident_id = ? AND resolution_verified = 1
            """,
            (get_current_timestamp(), incident_id),
        )
        return cursor.rowcount > 0


def record_faq_feedback(faq_id: str, helpful: bool) -> dict[str, int]:
    """Record an FAQ helpfulness vote and return aggregate totals."""
    if not isinstance(helpful, bool):
        raise ValueError("helpful must be a boolean.")

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO faq_feedback (faq_id, helpful, created_at)
            VALUES (?, ?, ?)
            """,
            (faq_id, int(helpful), get_current_timestamp()),
        )
        rows = connection.execute(
            """
            SELECT helpful, COUNT(*) AS total
            FROM faq_feedback
            WHERE faq_id = ?
            GROUP BY helpful
            """,
            (faq_id,),
        ).fetchall()

    counts = {0: 0, 1: 0}
    for row in rows:
        counts[int(row["helpful"])] = int(row["total"])
    return {
        "helpful_count": counts[1],
        "not_helpful_count": counts[0],
    }


def get_faq_feedback_summary(faq_id: str | None = None) -> dict[str, int]:
    """Return helpfulness totals for one FAQ (or all FAQs when omitted)."""
    query = (
        "SELECT helpful, COUNT(*) AS total FROM faq_feedback "
        "WHERE faq_id = ? GROUP BY helpful"
        if faq_id is not None
        else "SELECT helpful, COUNT(*) AS total FROM faq_feedback GROUP BY helpful"
    )
    parameters = (faq_id,) if faq_id is not None else ()

    with get_connection() as connection:
        rows = connection.execute(query, parameters).fetchall()

    counts = {0: 0, 1: 0}
    for row in rows:
        counts[int(row["helpful"])] = int(row["total"])
    return {
        "helpful_count": counts[1],
        "not_helpful_count": counts[0],
    }


# ==================================================
# 10. INCIDENT ANALYTICS
# ==================================================

def get_incident_analytics(days: int = 7) -> dict:
    """
    Generate dashboard analytics directly from SQLite.

    Returns:
        - Total incident count
        - Status distribution
        - Priority distribution
        - Category distribution
        - Daily incident counts
    """

    if isinstance(days, bool) or not isinstance(days, int):
        raise ValueError("days must be an integer.")

    if not 1 <= days <= 30:
        raise ValueError("days must be between 1 and 30.")

    # Calculate the beginning of the requested UTC period.
    today = datetime.now(timezone.utc).date()
    start_date = (today - timedelta(days=days - 1)).isoformat()

    # Include zero-count categories in dashboard results.
    status_counts = {
        "awaiting_human_review": 0,
        "recommendation_ready": 0,
        "in_progress": 0,
        "resolved": 0,
        "closed": 0,
    }

    priority_counts = {
        "critical": 0,
        "high": 0,
        "medium": 0,
        "low": 0,
    }

    category_counts = {
        "network": 0,
        "database": 0,
        "application": 0,
        "access": 0,
        "security": 0,
        "hardware": 0,
        "other": 0,
    }

    with get_connection() as connection:

        # ------------------------------------------
        # TOTAL INCIDENTS
        # ------------------------------------------

        total = connection.execute(
            "SELECT COUNT(*) FROM incidents"
        ).fetchone()[0]

        # ------------------------------------------
        # STATUS DISTRIBUTION
        # ------------------------------------------

        rows = connection.execute(
            """
            SELECT status, COUNT(*) AS total
            FROM incidents
            GROUP BY status
            """
        ).fetchall()

        for row in rows:
            if row["status"] in status_counts:
                status_counts[row["status"]] = row["total"]

        # ------------------------------------------
        # PRIORITY DISTRIBUTION
        # ------------------------------------------

        rows = connection.execute(
            """
            SELECT priority, COUNT(*) AS total
            FROM incidents
            GROUP BY priority
            """
        ).fetchall()

        for row in rows:
            if row["priority"] in priority_counts:
                priority_counts[row["priority"]] = row["total"]

        # ------------------------------------------
        # CATEGORY DISTRIBUTION
        # ------------------------------------------

        rows = connection.execute(
            """
            SELECT category, COUNT(*) AS total
            FROM incidents
            GROUP BY category
            """
        ).fetchall()

        for row in rows:
            if row["category"] in category_counts:
                category_counts[row["category"]] = row["total"]

        # ------------------------------------------
        # DAILY INCIDENT TREND
        # ------------------------------------------

        rows = connection.execute(
            """
            SELECT
                date(created_at) AS incident_date,
                COUNT(*) AS total
            FROM incidents
            WHERE date(created_at) >= ?
            GROUP BY date(created_at)
            ORDER BY incident_date ASC
            """,
            (start_date,),
        ).fetchall()

        daily_lookup = {
            row["incident_date"]: row["total"]
            for row in rows
            if row["incident_date"]
        }

        daily_counts = []

        for offset in range(days):
            current_day = (
                datetime.combine(today, datetime.min.time())
                - timedelta(days=days - 1 - offset)
            ).date()

            date_key = current_day.isoformat()

            daily_counts.append({
                "date": date_key,
                "count": daily_lookup.get(date_key, 0),
            })

    # ------------------------------------------
    # CALCULATED METRICS
    # ------------------------------------------

    awaiting_review = status_counts["awaiting_human_review"]

    high_priority = (
        priority_counts["high"]
        + priority_counts["critical"]
    )

    resolved_or_closed = (
        status_counts["resolved"]
        + status_counts["closed"]
    )

    return {
        "total_incidents": total,

        "awaiting_review": awaiting_review,

        "high_priority": high_priority,

        "resolved_or_closed": resolved_or_closed,

        "status_counts": status_counts,

        "priority_counts": priority_counts,

        "category_counts": category_counts,

        "daily_counts": daily_counts,

        "period_days": days,
    }

