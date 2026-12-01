
import json
import tempfile
import unittest

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from app import storage


class TestStorage(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temp_dir.name) / "test.db"

        self.database_patcher = patch.object(
            storage,
            "DATABASE_PATH",
            self.database_path,
        )
        self.database_patcher.start()

        storage.initialize_database()

    def tearDown(self):
        self.database_patcher.stop()
        self.temp_dir.cleanup()

    def save_conversation(
        self,
        user_id=1001,
        request_id=None,
        messages=None,
        last_question_at=None,
        last_analysis=None,
    ):
        return storage.save_conversation(
            telegram_user_id=user_id,
            chat_id=2001,
            messages=messages or [
                {"role": "user", "content": "My washing machine leaks."}
            ],
            clarification_count=0,
            last_question_at=last_question_at,
            request_id=request_id,
            last_analysis=last_analysis,
        )

    def enqueue_request(
        self,
        request_id="request-001",
        payload=None,
        user_id=1001,
    ):
        return storage.enqueue_outbox(
            request_id=request_id,
            telegram_user_id=user_id,
            chat_id=2001,
            payload=payload or {
                "request_id": request_id,
                "request_category": "Repair Request",
            },
            customer_message="Your request has been delivered.",
        )

    def test_new_conversation_gets_stable_request_id(self):
        request_id = self.save_conversation()

        self.assertIsInstance(request_id, str)
        self.assertTrue(request_id)

        conversation = storage.load_conversation(1001)

        self.assertIsNotNone(conversation)
        self.assertEqual(conversation["request_id"], request_id)

        updated_id = self.save_conversation(
            messages=[
                {"role": "user", "content": "Additional details"}
            ]
        )

        self.assertEqual(updated_id, request_id)

    def test_conversation_persists_analysis_snapshot(self):
        analysis = {
            "request_category": "Repair Request",
            "priority": "High",
            "confidence": 0.9,
        }

        self.save_conversation(last_analysis=analysis)

        conversation = storage.load_conversation(1001)

        self.assertEqual(
            conversation["last_analysis"],
            analysis,
        )

    def test_delete_conversation(self):
        self.save_conversation()

        self.assertTrue(
            storage.delete_conversation(1001)
        )

        self.assertIsNone(
            storage.load_conversation(1001)
        )

        self.assertFalse(
            storage.delete_conversation(1001)
        )

    def test_expired_conversations_require_unanswered_question(self):
        old_timestamp = (
            datetime.now(timezone.utc) - timedelta(hours=25)
        ).isoformat(timespec="seconds")

        self.save_conversation(
            user_id=1001,
            last_question_at=old_timestamp,
            messages=[
                {"role": "user", "content": "My washing machine leaks."},
                {"role": "assistant", "content": "When does it happen?"},
            ],
        )

        self.save_conversation(
            user_id=1002,
            last_question_at=old_timestamp,
            messages=[
                {"role": "user", "content": "It leaks during washing."},
            ],
        )

        expired = storage.get_expired_conversations(hours=24)

        expired_user_ids = {
            item["telegram_user_id"]
            for item in expired
        }

        self.assertEqual(expired_user_ids, {1001})

    def test_invalid_expiration_period_is_rejected(self):
        for hours in (0, -1, True):
            with self.subTest(hours=hours):
                with self.assertRaises(ValueError):
                    storage.get_expired_conversations(hours=hours)

    def test_outbox_enqueue_and_retrieve(self):
        self.assertTrue(
            self.enqueue_request()
        )

        item = storage.get_outbox_item("request-001")

        self.assertIsNotNone(item)
        self.assertEqual(item["status"], "pending")
        self.assertEqual(item["attempt_count"], 0)
        self.assertEqual(
            item["payload"]["request_category"],
            "Repair Request",
        )

    def test_duplicate_outbox_request_does_not_overwrite_original(self):
        original_payload = {
            "request_id": "request-001",
            "problem_description": "Water leakage",
        }

        changed_payload = {
            "request_id": "request-001",
            "problem_description": "Different problem",
        }

        self.assertTrue(
            self.enqueue_request(payload=original_payload)
        )

        self.assertFalse(
            self.enqueue_request(payload=changed_payload)
        )

        item = storage.get_outbox_item("request-001")

        self.assertEqual(
            item["payload"],
            original_payload,
        )

        self.assertEqual(item["attempt_count"], 0)

    def test_pending_outbox_returns_saved_requests(self):
        self.enqueue_request("request-001")
        self.enqueue_request("request-002")
        self.enqueue_request("request-003")

        pending = storage.get_pending_outbox(limit=2)

        self.assertLessEqual(len(pending), 2)
        self.assertTrue(
            all(item["status"] == "pending" for item in pending)
        )

    def test_invalid_outbox_limit_is_rejected(self):
        for limit in (0, -1, True):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    storage.get_pending_outbox(limit=limit)

    def test_failed_delivery_increments_attempt_and_schedules_retry(self):
        self.enqueue_request()

        before = datetime.now(timezone.utc)

        result = storage.mark_outbox_failed(
            "request-001",
            "Temporary connection error",
        )

        after = datetime.now(timezone.utc)

        self.assertTrue(result)

        item = storage.get_outbox_item("request-001")

        self.assertEqual(item["status"], "pending")
        self.assertEqual(item["attempt_count"], 1)
        self.assertEqual(
            item["last_error"],
            "Temporary connection error",
        )

        next_attempt = datetime.fromisoformat(
            item["next_attempt_at"]
        )

        self.assertGreater(
            next_attempt,
            before + timedelta(seconds=50),
        )

        self.assertLess(
            next_attempt,
            after + timedelta(minutes=2),
        )

    def test_long_error_message_is_truncated(self):
        self.enqueue_request()

        long_error = "E" * 1500

        storage.mark_outbox_failed(
            "request-001",
            long_error,
        )

        item = storage.get_outbox_item("request-001")

        self.assertEqual(len(item["last_error"]), 1000)

    def test_unknown_request_cannot_be_marked_failed(self):
        result = storage.mark_outbox_failed(
            "missing-request",
            "Connection error",
        )

        self.assertFalse(result)

    def test_successful_delivery_marks_outbox_and_deletes_conversation(self):
        request_id = self.save_conversation()

        self.enqueue_request(request_id=request_id)

        result = storage.mark_outbox_delivered(request_id)

        self.assertTrue(result)

        item = storage.get_outbox_item(request_id)

        self.assertEqual(item["status"], "delivered")
        self.assertIsNotNone(item["delivered_at"])
        self.assertIsNone(item["last_error"])

        self.assertIsNone(
            storage.load_conversation(1001)
        )

    def test_delivered_request_cannot_be_delivered_twice(self):
        self.enqueue_request()

        self.assertTrue(
            storage.mark_outbox_delivered("request-001")
        )

        self.assertFalse(
            storage.mark_outbox_delivered("request-001")
        )

    def test_unknown_request_cannot_be_marked_delivered(self):
        result = storage.mark_outbox_delivered(
            "missing-request"
        )

        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
