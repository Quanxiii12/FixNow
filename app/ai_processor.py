
import re
import json
from pathlib import Path

from ollama import Client
from pydantic import ValidationError

from app.config import OLLAMA_HOST, OLLAMA_MODEL
from app.schemas import RequestAnalysis


client = Client(host=OLLAMA_HOST)

PROMPT_PATH = (
    Path(__file__).parent
    / "prompts"
    / "request_analysis.txt"
)


def normalize_ai_response(data: dict) -> dict:
    """Normalize AI response keys and null values."""

    normalized = {}

    for key, value in data.items():
        normalized_key = re.sub(
            r"[\s-]+",
            "_",
            key.strip().lower()
        )

        if (
            isinstance(value, str)
            and value.strip().lower() in {"null", "none", ""}
        ):
            value = None

        normalized[normalized_key] = value

    return normalized


def prepare_conversation(
    conversation: str | list[dict[str, str]]
) -> list[dict[str, str]]:
    """Prepare conversation messages for Ollama."""

    if isinstance(conversation, str):
        conversation = [
            {
                "role": "user",
                "content": conversation,
            }
        ]

    if not conversation:
        raise ValueError("Conversation cannot be empty.")

    prepared_messages = []

    for message in conversation:
        role = message.get("role")
        content = message.get("content")

        if role not in {"user", "assistant"}:
            raise ValueError(
                f"Unsupported conversation role: {role}"
            )

        if not isinstance(content, str) or not content.strip():
            raise ValueError(
                "Conversation messages must contain text."
            )

        prepared_messages.append(
            {
                "role": role,
                "content": content,
            }
        )

    return prepared_messages


def process_message(
    conversation: str | list[dict[str, str]]
) -> RequestAnalysis:
    """Analyze a customer message or full conversation."""

    system_prompt = PROMPT_PATH.read_text(
        encoding="utf-8"
    )

    conversation_messages = prepare_conversation(
        conversation
    )

    response = client.chat(
        model=OLLAMA_MODEL,
        messages=[
            {
                "role": "system",
                "content": system_prompt,
            },
            *conversation_messages,
        ],
        think=False,
        format="json",
    )

    try:
        result = json.loads(response.message.content)

        if not isinstance(result, dict):
            raise ValueError(
                "AI response must be a JSON object."
            )

        normalized_result = normalize_ai_response(
            result
        )

        analysis = RequestAnalysis.model_validate(
            normalized_result
        )

    except (json.JSONDecodeError, ValidationError) as error:
        raise ValueError(
            f"Invalid AI response: {error}"
        ) from error

    return analysis
