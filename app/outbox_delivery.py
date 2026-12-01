
import asyncio
import httpx

from app.config import N8N_WEBHOOK_URL, N8N_WEBHOOK_TOKEN
from app.storage import (
    get_pending_outbox,
    mark_outbox_failed,
    mark_outbox_delivered,
)


async def process_pending_outbox(
    context,
    limit: int = 20,
) -> None:
    """Send pending requests to n8n and schedule retries on failure."""

    if not N8N_WEBHOOK_URL or not N8N_WEBHOOK_TOKEN:
        print("OUTBOX ERROR: Webhook URL or token is not configured.")
        return

    items = await asyncio.to_thread(
        get_pending_outbox,
        limit,
    )

    for item in items:
        request_id = item["request_id"]

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    N8N_WEBHOOK_URL,
                    json=item["payload"],
                    headers={
                        "X-FixNow-Token": N8N_WEBHOOK_TOKEN,
                    },
                )
                response.raise_for_status()

            delivered = await asyncio.to_thread(
                mark_outbox_delivered,
                request_id,
            )

            if not delivered:
                continue

            print("OUTBOX DELIVERED:", request_id)

            # Notify the customer after successful delivery.
            try:
                await context.bot.send_message(
                    chat_id=item["chat_id"],
                    text=item["customer_message"],
                )
            except Exception as notification_error:
                print(
                    "CUSTOMER NOTIFICATION ERROR:",
                    notification_error,
                )

        except httpx.HTTPStatusError as error:
            error_message = (
                f"HTTP {error.response.status_code}: "
                f"{error.response.text[:500]}"
            )

            await asyncio.to_thread(
                mark_outbox_failed,
                request_id,
                error_message,
            )

            print("OUTBOX HTTP ERROR:", request_id, error_message)

        except httpx.HTTPError as error:
            await asyncio.to_thread(
                mark_outbox_failed,
                request_id,
                str(error),
            )

            print("OUTBOX CONNECTION ERROR:", request_id, error)

        except Exception as error:
            await asyncio.to_thread(
                mark_outbox_failed,
                request_id,
                str(error),
            )

            print("OUTBOX PROCESSING ERROR:", request_id, error)
