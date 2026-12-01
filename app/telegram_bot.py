
import asyncio
import httpx

from datetime import datetime, timezone
from typing import Any

from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

from app.config import (
    TELEGRAM_BOT_TOKEN,
    N8N_WEBHOOK_URL,
)

from app.processor import process_request
from app.ai_processor import process_message
from app.schemas import RequestAnalysis

from app.storage import (
    initialize_database,
    save_conversation,
    load_conversation,
    delete_conversation,
    get_expired_conversations,
    enqueue_outbox,
    get_outbox_item,
)

from app.outbox_delivery import process_pending_outbox


CONVERSATION_TIMEOUT_HOURS = 24
EXPIRATION_CHECK_INTERVAL = 300


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """Handle the /start command."""

    if update.message is None:
        return

    user = update.effective_user

    if user is None:
        return

    existing = await asyncio.to_thread(
        load_conversation,
        user.id,
    )

    if existing is not None:
        await update.message.reply_text(
            "Welcome back! You have an unfinished request.\n"
            "Please continue our conversation."
        )
        return

    await update.message.reply_text(
        "Welcome to FixNow Appliance Repair!\n\n"
        "Please describe your appliance problem, "
        "and our team will help you."
    )


async def cancel(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """Cancel an unfinished customer conversation."""

    if update.message is None:
        return

    user = update.effective_user

    if user is None:
        return

    deleted = await asyncio.to_thread(
        delete_conversation,
        user.id,
    )

    if deleted:
        await update.message.reply_text(
            "Your unfinished request has been cancelled."
        )
    else:
        await update.message.reply_text(
            "There is no unfinished request to cancel."
        )


async def get_chat_id(
    update: Update,
    _context: ContextTypes.DEFAULT_TYPE,
):
    """Return the current chat ID."""

    if update.message is None:
        return

    chat = update.effective_chat

    if chat is None:
        return

    await update.message.reply_text(
        f"Chat ID: {chat.id}"
    )


def build_n8n_payload(
    result: dict[str, Any],
    telegram_user_id: int,
    request_id: str,
) -> dict[str, Any]:
    """Build the payload that will be delivered to n8n."""

    if not N8N_WEBHOOK_URL:
        raise ValueError(
            "N8N_WEBHOOK_URL is not configured."
        )

    if not request_id:
        raise ValueError(
            "Request ID is missing."
        )

    analysis = result["analysis"]

    payload = analysis.model_dump(mode="json")

    payload["telegram_user_id"] = str(telegram_user_id)
    payload["request_id"] = request_id

    payload["human_review_required"] = (
        result["human_review_required"]
    )

    return payload


async def check_expired_conversations(
    context: ContextTypes.DEFAULT_TYPE,
):
    """Forward unanswered conversations older than 24 hours."""

    expired = await asyncio.to_thread(
        get_expired_conversations,
        CONVERSATION_TIMEOUT_HOURS,
    )

    if not expired:
        return

    print(
        "EXPIRED CONVERSATIONS FOUND:",
        len(expired),
    )

    for expired_conversation in expired:

        user_id = expired_conversation["telegram_user_id"]

        try:
            # Reload the latest database state.
            current = await asyncio.to_thread(
                load_conversation,
                user_id,
            )

            if current is None:
                continue

            # Make sure this is still the same unanswered question.
            if (
                current["last_question_at"]
                != expired_conversation["last_question_at"]
            ):
                continue

            if (
                current["request_id"]
                != expired_conversation["request_id"]
            ):
                continue

            messages = current["messages"]

            if not messages:
                continue

            if messages[-1].get("role") != "assistant":
                continue

            # Restore the previously validated AI result.
            analysis_data = current["last_analysis"]

            if analysis_data is not None:
                analysis = RequestAnalysis.model_validate(
                    analysis_data
                )

            else:
                # Compatibility fallback for conversations created
                # before AI analysis snapshots were introduced.
                analysis = await asyncio.to_thread(
                    process_message,
                    messages,
                )

                # Save the result so future delivery attempts
                # will not need to run the AI again.
                await asyncio.to_thread(
                    save_conversation,
                    user_id,
                    current["chat_id"],
                    messages,
                    current["clarification_count"],
                    current["last_question_at"],
                    current["request_id"],
                    analysis.model_dump(mode="json"),
                )

            # Incomplete requests always require human review.
            # Incomplete requests always require human review.
            result = {
                "analysis": analysis,
                "human_review_required": True,
            }

            # Prepare the payload for reliable delivery.
            payload = build_n8n_payload(
                result,
                user_id,
                current["request_id"],
            )

            # Save the request in the local outgoing queue.
            queued = await asyncio.to_thread(
                enqueue_outbox,
                current["request_id"],
                user_id,
                current["chat_id"],
                payload,
                (
                    "We haven't received your reply. "
                    "Your request has been forwarded "
                    "to our service team. "
                    "They can contact you here on Telegram."
                ),
            )

            if queued:
                print(
                    "EXPIRED REQUEST QUEUED:",
                    current["request_id"],
                )
            else:
                print(
                    "EXPIRED REQUEST ALREADY QUEUED:",
                    current["request_id"],
                )

        except httpx.HTTPStatusError as error:
            print(
                "EXPIRED REQUEST HTTP ERROR:",
                user_id,
                error.response.text,
            )

        except httpx.HTTPError as error:
            print(
                "EXPIRED REQUEST CONNECTION ERROR:",
                user_id,
                error,
            )

        except Exception as error:
            print(
                "EXPIRED REQUEST PROCESSING ERROR:",
                user_id,
                error,
            )


async def handle_message(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    """Handle incoming customer messages and conversations."""

    if update.message is None:
        return

    message = update.message.text

    if not message:
        return

    user = update.effective_user
    chat = update.effective_chat

    if user is None or chat is None:
        await update.message.reply_text(
            "Sorry, we could not identify your Telegram account."
        )
        return

    try:
        # Step 1: Load the previous conversation.
        saved = await asyncio.to_thread(
            load_conversation,
            user.id,
        )

        if saved is not None:
            conversation = saved["messages"]
            clarification_count = saved["clarification_count"]
            request_id = saved["request_id"]

        else:
            conversation = []
            clarification_count = 0
            request_id = None

        # Step 2: Add the customer's message.
        conversation.append(
            {
                "role": "user",
                "content": message,
            }
        )

        # Step 3: Save and obtain the stable request ID.
        request_id = await asyncio.to_thread(
            save_conversation,
            user.id,
            chat.id,
            conversation,
            clarification_count,
            None,
            request_id,
        )

        # Step 4: Analyze the complete conversation.
        result = await asyncio.to_thread(
            process_request,
            conversation,
            clarification_count,
        )

        # Step 5: Save the latest validated AI analysis.
        analysis_snapshot = result["analysis"].model_dump(
            mode="json"
        )

        await asyncio.to_thread(
            save_conversation,
            user.id,
            chat.id,
            conversation,
            clarification_count,
            request_id=request_id,
            last_analysis=analysis_snapshot,
        )

        # Step 6: Ask a clarification question if required.
        if result["next_action"] == "ask_clarification":

            question = result["clarification_question"]

            conversation.append(
                {
                    "role": "assistant",
                    "content": question,
                }
            )

            new_count = clarification_count + 1

            question_time = datetime.now(
                timezone.utc
            ).isoformat(timespec="seconds")

            await asyncio.to_thread(
                save_conversation,
                user.id,
                chat.id,
                conversation,
                new_count,
                question_time,
                request_id,
            )

            await update.message.reply_text(question)

            print(
                "CLARIFICATION QUESTION:",
                new_count,
                question,
            )

            return


        # Step 7: Build the payload for reliable delivery.
        payload = build_n8n_payload(
            result,
            user.id,
            request_id,
        )

        customer_message = (
            "Your request has been successfully delivered "
            "to our service team. "
            "They will review it and contact you here on Telegram."
        )

        # Step 8: Save the completed request in the outbox.
        queued = await asyncio.to_thread(
            enqueue_outbox,
            request_id,
            user.id,
            chat.id,
            payload,
            customer_message,
        )

        # Step 9: Handle an existing outbox entry.
        if not queued:
            existing_outbox = await asyncio.to_thread(
                get_outbox_item,
                request_id,
            )

            if existing_outbox is None:
                raise RuntimeError(
                    "Request could not be saved to the outbox."
                )

            if existing_outbox["status"] == "delivered":
                await update.message.reply_text(
                    "This request has already been delivered "
                    "to our service team."
                )
                return

            await update.message.reply_text(
                "Your request is already saved and waiting "
                "for delivery. We will retry automatically."
            )
            return

        # Step 10: Confirm that the request is safely queued.
        await update.message.reply_text(
            "Thank you! Your request has been safely saved. "
            "We are forwarding it to our service team and "
            "will confirm once it is delivered."
        )

        print("NEW REQUEST QUEUED:", request_id)

        if result["human_review_required"]:
            print("MANAGER REVIEW REQUIRED")


    except httpx.HTTPStatusError as error:
        print("N8N HTTP ERROR:", error)
        print("N8N RESPONSE:", error.response.text)

        await update.message.reply_text(
            "Sorry, we could not save your request right now. "
            "Your conversation has been preserved. "
            "Please try again later."
        )

    except httpx.HTTPError as error:
        print("N8N CONNECTION ERROR:", error)

        await update.message.reply_text(
            "Sorry, we could not connect to our processing service. "
            "Your conversation has been preserved. "
            "Please try again later."
        )

    except Exception as error:
        print("PROCESSING ERROR:", error)

        await update.message.reply_text(
            "Sorry, something went wrong while processing "
            "your request. Your conversation has been preserved."
        )


def main():
    """Start the Telegram bot."""

    if not TELEGRAM_BOT_TOKEN:
        raise ValueError(
            "TELEGRAM_BOT_TOKEN is not configured."
        )

    if not N8N_WEBHOOK_URL:
        raise ValueError(
            "N8N_WEBHOOK_URL is not configured."
        )

    initialize_database()

    application = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .build()
    )

    application.add_handler(
        CommandHandler("start", start)
    )

    application.add_handler(
        CommandHandler("cancel", cancel)
    )

    application.add_handler(
        CommandHandler("chatid", get_chat_id)
    )

    application.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message,
        )
    )

    job_queue = application.job_queue

    if job_queue is None:
        raise RuntimeError(
            "JobQueue is unavailable. "
            "Install python-telegram-bot[job-queue]."
        )

    job_queue.run_repeating(
        check_expired_conversations,
        interval=EXPIRATION_CHECK_INTERVAL,
        first=EXPIRATION_CHECK_INTERVAL,
        name="check_expired_conversations",
    )

    job_queue.run_repeating(
        process_pending_outbox,
        interval=60,
        first=10,
        name="process_pending_outbox",
    )
    print(
        "Overdue conversation checker scheduled: every 5 minutes."
    )

    print("FixNow Telegram bot is running...")

    application.run_polling()


if __name__ == "__main__":
    main()
