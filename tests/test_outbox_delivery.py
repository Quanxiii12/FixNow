
import unittest
from unittest.mock import AsyncMock, Mock, patch

import httpx

from app.outbox_delivery import process_pending_outbox


REQUEST_ID = "test-request-001"

TEST_ITEM = {
    "request_id": REQUEST_ID,
    "chat_id": 12345,
    "payload": {
        "request_id": REQUEST_ID,
        "request_category": "Repair Request",
    },
    "customer_message": "Your request has been delivered.",
}


class FakeAsyncClient:

    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.post_calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        return False

    async def post(self, url, json, headers):
        self.post_calls.append({
            "url": url,
            "json": json,
            "headers": headers,
        })

        if self.error:
            raise self.error

        return self.response


class TestOutboxDelivery(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        self.context = Mock()
        self.context.bot.send_message = AsyncMock()

        self.request = httpx.Request(
            "POST",
            "https://example.test/webhook",
        )

    async def fake_to_thread(self, function, *args):
        return function(*args)

    @patch("app.outbox_delivery.mark_outbox_failed")
    @patch("app.outbox_delivery.mark_outbox_delivered", return_value=True)
    @patch("app.outbox_delivery.get_pending_outbox", return_value=[TEST_ITEM])
    @patch("app.outbox_delivery.asyncio.to_thread")
    @patch("app.outbox_delivery.httpx.AsyncClient")
    async def test_successful_delivery(
        self,
        mock_client,
        mock_to_thread,
        mock_get_pending,
        mock_mark_delivered,
        mock_mark_failed,
    ):
        response = httpx.Response(
            200,
            request=self.request,
            json={"status": "saved"},
        )

        fake_client = FakeAsyncClient(response=response)
        mock_client.return_value = fake_client
        mock_to_thread.side_effect = self.fake_to_thread

        with patch(
            "app.outbox_delivery.N8N_WEBHOOK_URL",
            "https://example.test/webhook",
        ), patch(
            "app.outbox_delivery.N8N_WEBHOOK_TOKEN",
            "test-token",
        ):
            await process_pending_outbox(self.context)

        mock_get_pending.assert_called_once_with(20)
        mock_mark_delivered.assert_called_once_with(REQUEST_ID)
        mock_mark_failed.assert_not_called()

        self.context.bot.send_message.assert_awaited_once_with(
            chat_id=12345,
            text="Your request has been delivered.",
        )

        self.assertEqual(len(fake_client.post_calls), 1)
        self.assertEqual(
            fake_client.post_calls[0]["headers"]["X-FixNow-Token"],
            "test-token",
        )

    @patch("app.outbox_delivery.mark_outbox_failed")
    @patch("app.outbox_delivery.mark_outbox_delivered")
    @patch("app.outbox_delivery.get_pending_outbox", return_value=[TEST_ITEM])
    @patch("app.outbox_delivery.asyncio.to_thread")
    @patch("app.outbox_delivery.httpx.AsyncClient")
    async def test_http_error_keeps_request_pending(
        self,
        mock_client,
        mock_to_thread,
        mock_get_pending,
        mock_mark_delivered,
        mock_mark_failed,
    ):
        response = httpx.Response(
            400,
            request=self.request,
            text="Invalid request",
        )

        fake_client = FakeAsyncClient(response=response)
        mock_client.return_value = fake_client
        mock_to_thread.side_effect = self.fake_to_thread

        with patch(
            "app.outbox_delivery.N8N_WEBHOOK_URL",
            "https://example.test/webhook",
        ), patch(
            "app.outbox_delivery.N8N_WEBHOOK_TOKEN",
            "test-token",
        ):
            await process_pending_outbox(self.context)

        mock_mark_failed.assert_called_once()
        mock_mark_delivered.assert_not_called()
        self.context.bot.send_message.assert_not_awaited()

        error_message = mock_mark_failed.call_args.args[1]
        self.assertIn("HTTP 400", error_message)
        self.assertIn("Invalid request", error_message)

    @patch("app.outbox_delivery.mark_outbox_failed")
    @patch("app.outbox_delivery.mark_outbox_delivered")
    @patch("app.outbox_delivery.get_pending_outbox", return_value=[TEST_ITEM])
    @patch("app.outbox_delivery.asyncio.to_thread")
    @patch("app.outbox_delivery.httpx.AsyncClient")
    async def test_connection_error_keeps_request_pending(
        self,
        mock_client,
        mock_to_thread,
        mock_get_pending,
        mock_mark_delivered,
        mock_mark_failed,
    ):
        error = httpx.ConnectError(
            "Connection unavailable",
            request=self.request,
        )

        fake_client = FakeAsyncClient(error=error)
        mock_client.return_value = fake_client
        mock_to_thread.side_effect = self.fake_to_thread

        with patch(
            "app.outbox_delivery.N8N_WEBHOOK_URL",
            "https://example.test/webhook",
        ), patch(
            "app.outbox_delivery.N8N_WEBHOOK_TOKEN",
            "test-token",
        ):
            await process_pending_outbox(self.context)

        mock_mark_failed.assert_called_once()
        mock_mark_delivered.assert_not_called()
        self.context.bot.send_message.assert_not_awaited()

        self.assertIn(
            "Connection unavailable",
            mock_mark_failed.call_args.args[1],
        )

    @patch("app.outbox_delivery.mark_outbox_failed")
    @patch("app.outbox_delivery.mark_outbox_delivered", return_value=True)
    @patch("app.outbox_delivery.get_pending_outbox", return_value=[TEST_ITEM])
    @patch("app.outbox_delivery.asyncio.to_thread")
    @patch("app.outbox_delivery.httpx.AsyncClient")
    async def test_customer_notification_failure_does_not_reverse_delivery(
        self,
        mock_client,
        mock_to_thread,
        mock_get_pending,
        mock_mark_delivered,
        mock_mark_failed,
    ):
        response = httpx.Response(
            200,
            request=self.request,
            json={"status": "saved"},
        )

        fake_client = FakeAsyncClient(response=response)
        mock_client.return_value = fake_client
        mock_to_thread.side_effect = self.fake_to_thread

        self.context.bot.send_message.side_effect = RuntimeError(
            "Telegram notification unavailable"
        )

        with patch(
            "app.outbox_delivery.N8N_WEBHOOK_URL",
            "https://example.test/webhook",
        ), patch(
            "app.outbox_delivery.N8N_WEBHOOK_TOKEN",
            "test-token",
        ):
            await process_pending_outbox(self.context)

        mock_mark_delivered.assert_called_once_with(REQUEST_ID)
        mock_mark_failed.assert_not_called()
        self.context.bot.send_message.assert_awaited_once()

    @patch("app.outbox_delivery.get_pending_outbox")
    @patch("app.outbox_delivery.httpx.AsyncClient")
    async def test_missing_configuration_stops_delivery(
        self,
        mock_client,
        mock_get_pending,
    ):
        with patch(
            "app.outbox_delivery.N8N_WEBHOOK_URL",
            "",
        ), patch(
            "app.outbox_delivery.N8N_WEBHOOK_TOKEN",
            "test-token",
        ):
            await process_pending_outbox(self.context)

        mock_get_pending.assert_not_called()
        mock_client.assert_not_called()
        self.context.bot.send_message.assert_not_awaited()

    @patch("app.outbox_delivery.httpx.AsyncClient")
    @patch("app.outbox_delivery.get_pending_outbox", return_value=[])
    @patch("app.outbox_delivery.asyncio.to_thread")
    async def test_empty_outbox_does_not_make_http_request(
        self,
        mock_to_thread,
        mock_get_pending,
        mock_client,
    ):
        mock_to_thread.side_effect = self.fake_to_thread

        with patch(
            "app.outbox_delivery.N8N_WEBHOOK_URL",
            "https://example.test/webhook",
        ), patch(
            "app.outbox_delivery.N8N_WEBHOOK_TOKEN",
            "test-token",
        ):
            await process_pending_outbox(self.context)

        mock_get_pending.assert_called_once()
        mock_client.assert_not_called()
        self.context.bot.send_message.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
