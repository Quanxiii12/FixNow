
import json
import sqlite3
import uuid

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_PATH = PROJECT_ROOT / "data" / "fixnow.db"

# Retry delays in minutes: 1, 5, 15, 30, 60, 180, 360.
RETRY_DELAYS_MINUTES = [1, 5, 15, 30, 60, 180, 360]


def get_connection() -> sqlite3.Connection:
    """Create a connection to the SQLite database."""

    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=10,
    )

    connection.row_factory = sqlite3.Row

    return connection


def initialize_database() -> None:
    """Create tables and safely update the existing schema."""

    connection = get_connection()

    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (
                telegram_user_id INTEGER PRIMARY KEY,
                chat_id INTEGER NOT NULL,
                request_id TEXT,
                messages_json TEXT NOT NULL,
                clarification_count INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_question_at TEXT,
                last_analysis_json TEXT
            )
            """
        )

        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(conversations)"
            ).fetchall()
        }

        if "last_question_at" not in columns:
            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN last_question_at TEXT
                """
            )

        if "request_id" not in columns:
            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN request_id TEXT
                """
            )

        if "last_analysis_json" not in columns:
            connection.execute(
                """
                ALTER TABLE conversations
                ADD COLUMN last_analysis_json TEXT
                """
            )

        # Assign IDs to conversations created before this migration.
        rows_without_id = connection.execute(
            """
            SELECT telegram_user_id
            FROM conversations
            WHERE request_id IS NULL OR request_id = ''
            """
        ).fetchall()

        for row in rows_without_id:
            connection.execute(
                """
                UPDATE conversations
                SET request_id = ?
                WHERE telegram_user_id = ?
                """,
                (
                    str(uuid.uuid4()),
                    row["telegram_user_id"],
                ),
            )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
            idx_conversations_last_question_at
            ON conversations(last_question_at)
            """
        )

        connection.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_conversations_request_id
            ON conversations(request_id)
            """
        )

        # Durable outgoing request queue.
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS outbox (
                request_id TEXT PRIMARY KEY,
                telegram_user_id INTEGER NOT NULL,
                chat_id INTEGER NOT NULL,
                payload_json TEXT NOT NULL,
                customer_message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                attempt_count INTEGER NOT NULL DEFAULT 0,
                next_attempt_at TEXT NOT NULL,
                last_error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                delivered_at TEXT,
                CHECK (status IN ('pending', 'delivered'))
            )
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
            idx_outbox_pending
            ON outbox(status, next_attempt_at)
            """
        )

        connection.commit()

    finally:
        connection.close()


def save_conversation(
    telegram_user_id: int,
    chat_id: int,
    messages: list[dict[str, str]],
    clarification_count: int,
    last_question_at: str | None = None,
    request_id: str | None = None,
    last_analysis: dict[str, Any] | None = None,
) -> str:
    """Save or update a conversation and its latest AI analysis."""

    if not isinstance(telegram_user_id, int) or isinstance(telegram_user_id, bool):
        raise ValueError("telegram_user_id must be an integer.")

    if not isinstance(chat_id, int) or isinstance(chat_id, bool):
        raise ValueError("chat_id must be an integer.")

    if (
        not isinstance(clarification_count, int)
        or isinstance(clarification_count, bool)
        or clarification_count < 0
    ):
        raise ValueError(
            "clarification_count must be a non-negative integer."
        )

    if not isinstance(messages, list):
        raise ValueError("messages must be a list.")

    if (
        last_question_at is not None
        and not isinstance(last_question_at, str)
    ):
        raise ValueError(
            "last_question_at must be a string or None."
        )

    if request_id is not None and (
        not isinstance(request_id, str) or not request_id.strip()
    ):
        raise ValueError(
            "request_id must be a non-empty string or None."
        )

    if last_analysis is not None and not isinstance(last_analysis, dict):
        raise ValueError(
            "last_analysis must be a dictionary or None."
        )

    messages_json = json.dumps(
        messages,
        ensure_ascii=False,
    )

    last_analysis_json = (
        json.dumps(last_analysis, ensure_ascii=False)
        if last_analysis is not None
        else None
    )

    now = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    connection = get_connection()

    try:
        existing = connection.execute(
            """
            SELECT request_id
            FROM conversations
            WHERE telegram_user_id = ?
            """,
            (telegram_user_id,),
        ).fetchone()

        # Keep the existing ID throughout the conversation.
        if request_id is None and existing is not None:
            request_id = existing["request_id"]

        # Create an ID only for a genuinely new request.
        if request_id is None:
            request_id = str(uuid.uuid4())

        connection.execute(
            """
            INSERT INTO conversations (
                telegram_user_id,
                chat_id,
                request_id,
                messages_json,
                clarification_count,
                created_at,
                updated_at,
                last_question_at,
                last_analysis_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)

            ON CONFLICT(telegram_user_id)
            DO UPDATE SET
                chat_id = excluded.chat_id,
                request_id = excluded.request_id,
                messages_json = excluded.messages_json,
                clarification_count = excluded.clarification_count,
                updated_at = excluded.updated_at,
                last_question_at = COALESCE(
                    excluded.last_question_at,
                    conversations.last_question_at
                ),
                last_analysis_json = COALESCE(
                    excluded.last_analysis_json,
                    conversations.last_analysis_json
                )
            """,
            (
                telegram_user_id,
                chat_id,
                request_id,
                messages_json,
                clarification_count,
                now,
                now,
                last_question_at,
                last_analysis_json,
            ),
        )

        connection.commit()

        return request_id

    finally:
        connection.close()


def load_conversation(
    telegram_user_id: int,
) -> dict[str, Any] | None:
    """Load a customer's conversation from SQLite."""

    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM conversations
            WHERE telegram_user_id = ?
            """,
            (telegram_user_id,),
        ).fetchone()

        if row is None:
            return None

        return {
            "telegram_user_id": row["telegram_user_id"],
            "chat_id": row["chat_id"],
            "request_id": row["request_id"],
            "messages": json.loads(row["messages_json"]),
            "clarification_count": row["clarification_count"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "last_question_at": row["last_question_at"],
            "last_analysis": (
                json.loads(row["last_analysis_json"])
                if row["last_analysis_json"] is not None
                else None
            ),
        }

    finally:
        connection.close()


def get_expired_conversations(
    hours: int = 24,
) -> list[dict[str, Any]]:
    """Find conversations with unanswered questions older than the limit."""

    if (
        not isinstance(hours, int)
        or isinstance(hours, bool)
        or hours <= 0
    ):
        raise ValueError(
            "hours must be a positive integer."
        )

    cutoff = (
        datetime.now(timezone.utc) - timedelta(hours=hours)
    ).isoformat(timespec="seconds")

    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT *
            FROM conversations
            WHERE last_question_at IS NOT NULL
              AND last_question_at <= ?
            ORDER BY last_question_at ASC
            """,
            (cutoff,),
        ).fetchall()

        expired = []

        for row in rows:
            messages = json.loads(row["messages_json"])

            if not messages:
                continue

            # The last message must be from the bot.
            if messages[-1].get("role") != "assistant":
                continue

            expired.append(
                {
                    "telegram_user_id": row["telegram_user_id"],
                    "chat_id": row["chat_id"],
                    "request_id": row["request_id"],
                    "messages": messages,
                    "clarification_count": row["clarification_count"],
                    "created_at": row["created_at"],
                    "updated_at": row["updated_at"],
                    "last_question_at": row["last_question_at"],
                    "last_analysis": (
                        json.loads(row["last_analysis_json"])
                        if row["last_analysis_json"] is not None
                        else None
                    ),
                }
            )

        return expired

    finally:
        connection.close()


def delete_conversation(
    telegram_user_id: int,
) -> bool:
    """Delete a completed customer's conversation."""

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            DELETE FROM conversations
            WHERE telegram_user_id = ?
            """,
            (telegram_user_id,),
        )

        connection.commit()

        return cursor.rowcount > 0

    finally:
        connection.close()


def enqueue_outbox(
    request_id: str,
    telegram_user_id: int,
    chat_id: int,
    payload: dict[str, Any],
    customer_message: str,
) -> bool:
    """
    Save a completed request for reliable delivery.

    A request ID can only be added once. Repeated calls do not
    reset its retry schedule or replace its original payload.
    """

    if not isinstance(request_id, str) or not request_id.strip():
        raise ValueError("request_id must be a non-empty string.")

    if not isinstance(telegram_user_id, int) or isinstance(telegram_user_id, bool):
        raise ValueError("telegram_user_id must be an integer.")

    if not isinstance(chat_id, int) or isinstance(chat_id, bool):
        raise ValueError("chat_id must be an integer.")

    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary.")

    if not isinstance(customer_message, str) or not customer_message.strip():
        raise ValueError("customer_message must be a non-empty string.")

    payload_json = json.dumps(
        payload,
        ensure_ascii=False,
    )

    now = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            INSERT INTO outbox (
                request_id,
                telegram_user_id,
                chat_id,
                payload_json,
                customer_message,
                status,
                attempt_count,
                next_attempt_at,
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, 'pending', 0, ?, ?, ?)
            ON CONFLICT(request_id) DO NOTHING
            """,
            (
                request_id,
                telegram_user_id,
                chat_id,
                payload_json,
                customer_message,
                now,
                now,
                now,
            ),
        )

        connection.commit()

        return cursor.rowcount > 0

    finally:
        connection.close()


def get_outbox_item(
    request_id: str,
) -> dict[str, Any] | None:
    """Load one outgoing request by its ID."""

    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT *
            FROM outbox
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        if row is None:
            return None

        return {
            "request_id": row["request_id"],
            "telegram_user_id": row["telegram_user_id"],
            "chat_id": row["chat_id"],
            "payload": json.loads(row["payload_json"]),
            "customer_message": row["customer_message"],
            "status": row["status"],
            "attempt_count": row["attempt_count"],
            "next_attempt_at": row["next_attempt_at"],
            "last_error": row["last_error"],
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "delivered_at": row["delivered_at"],
        }

    finally:
        connection.close()


def get_pending_outbox(
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Return outgoing requests whose retry time has arrived."""

    if (
        not isinstance(limit, int)
        or isinstance(limit, bool)
        or limit <= 0
    ):
        raise ValueError("limit must be a positive integer.")

    now = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    connection = get_connection()

    try:
        rows = connection.execute(
            """
            SELECT *
            FROM outbox
            WHERE status = 'pending'
              AND next_attempt_at <= ?
            ORDER BY created_at ASC
            LIMIT ?
            """,
            (now, limit),
        ).fetchall()

        return [
            {
                "request_id": row["request_id"],
                "telegram_user_id": row["telegram_user_id"],
                "chat_id": row["chat_id"],
                "payload": json.loads(row["payload_json"]),
                "customer_message": row["customer_message"],
                "status": row["status"],
                "attempt_count": row["attempt_count"],
                "next_attempt_at": row["next_attempt_at"],
                "last_error": row["last_error"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"],
                "delivered_at": row["delivered_at"],
            }
            for row in rows
        ]

    finally:
        connection.close()


def mark_outbox_failed(
    request_id: str,
    error_message: str,
) -> bool:
    """Schedule an automatic retry after a delivery failure."""

    if not isinstance(error_message, str):
        error_message = str(error_message)

    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT attempt_count, status
            FROM outbox
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        if row is None or row["status"] != "pending":
            return False

        attempt_count = row["attempt_count"]

        delay_index = min(
            attempt_count,
            len(RETRY_DELAYS_MINUTES) - 1,
        )

        delay_minutes = RETRY_DELAYS_MINUTES[delay_index]

        now = datetime.now(timezone.utc)

        next_attempt = (
            now + timedelta(minutes=delay_minutes)
        ).isoformat(timespec="seconds")

        cursor = connection.execute(
            """
            UPDATE outbox
            SET attempt_count = attempt_count + 1,
                next_attempt_at = ?,
                last_error = ?,
                updated_at = ?
            WHERE request_id = ?
              AND status = 'pending'
            """,
            (
                next_attempt,
                error_message[:1000],
                now.isoformat(timespec="seconds"),
                request_id,
            ),
        )

        connection.commit()

        return cursor.rowcount > 0

    finally:
        connection.close()


def mark_outbox_delivered(
    request_id: str,
) -> bool:
    """
    Mark an outgoing request as delivered and remove its conversation.

    Both changes are committed in the same SQLite transaction.
    """

    now = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    connection = get_connection()

    try:
        row = connection.execute(
            """
            SELECT status
            FROM outbox
            WHERE request_id = ?
            """,
            (request_id,),
        ).fetchone()

        if row is None or row["status"] != "pending":
            return False

        connection.execute(
            """
            UPDATE outbox
            SET status = 'delivered',
                delivered_at = ?,
                updated_at = ?,
                last_error = NULL
            WHERE request_id = ?
              AND status = 'pending'
            """,
            (
                now,
                now,
                request_id,
            ),
        )

        connection.execute(
            """
            DELETE FROM conversations
            WHERE request_id = ?
            """,
            (request_id,),
        )

        connection.commit()

        return True

    finally:
        connection.close()
