
from app.ai_processor import process_message
from app.business_rules import requires_human_review


MAX_CLARIFICATION_QUESTIONS = 2


def normalize_question(question: str) -> str:
    """Normalize a question for duplicate comparison."""

    return " ".join(
        question.lower().strip(" ?.!").split()
    )


def get_single_question(
    question: str | None,
) -> str | None:
    """Keep only the first question from the AI response."""

    if not question or not question.strip():
        return None

    question = " ".join(question.strip().split())

    if "?" in question:
        question = question.split("?", 1)[0].strip() + "?"
    else:
        question = question.rstrip(".! ") + "?"

    return question


def build_clarification_question(
    analysis,
    conversation: str | list[dict[str, str]],
    clarification_count: int,
) -> str | None:
    """Build one relevant question without repeating previous questions."""

    if isinstance(conversation, str):
        history = [
            {
                "role": "user",
                "content": conversation,
            }
        ]
    else:
        history = conversation

    previous_questions = {
        normalize_question(message["content"])
        for message in history
        if message.get("role") == "assistant"
        and isinstance(message.get("content"), str)
    }

    # First question for a repair request.
    if analysis.request_category == "Repair Request":

        if not analysis.appliance_type:
            if clarification_count == 0:
                return "Which appliance needs repair?"

            question = get_single_question(
                analysis.clarification_question
            )

            if (
                question
                and normalize_question(question)
                not in previous_questions
            ):
                return question

            return "Could you identify the appliance you need repaired?"

        # Use a simple initial question.
        if clarification_count == 0:
            return (
                f"What happens when you try to use "
                f"your {analysis.appliance_type}?"
            )

        # For the second question, prefer the AI's
        # context-aware clarification.
        question = get_single_question(
            analysis.clarification_question
        )

        if (
            question
            and normalize_question(question)
            not in previous_questions
        ):
            return question

        # Fallback if AI repeats an earlier question.
        return "When during normal use do you notice the problem?"

    # Other categories use the AI-generated question.
    question = get_single_question(
        analysis.clarification_question
    )

    if (
        question
        and normalize_question(question)
        not in previous_questions
    ):
        return question

    return "Could you provide one more detail about your request?"


def process_request(
    conversation: str | list[dict[str, str]],
    clarification_count: int = 0,
) -> dict:
    """Process a customer conversation and decide the next action."""

    if (
        not isinstance(clarification_count, int)
        or isinstance(clarification_count, bool)
    ):
        raise ValueError(
            "clarification_count must be an integer."
        )

    if not 0 <= clarification_count <= MAX_CLARIFICATION_QUESTIONS:
        raise ValueError(
            f"clarification_count must be between 0 and "
            f"{MAX_CLARIFICATION_QUESTIONS}."
        )

    # Step 1: Analyze the complete conversation.
    analysis = process_message(conversation)

    # Step 2: Build a clarification question.
    clarification_question = build_clarification_question(
        analysis,
        conversation,
        clarification_count,
    )

    # Step 3: Determine whether another question is allowed.
    can_ask_clarification = (
        analysis.clarification_needed is True
        and bool(clarification_question)
        and clarification_count < MAX_CLARIFICATION_QUESTIONS
        and not requires_human_review(analysis)
    )

    if can_ask_clarification:
        return {
            "analysis": analysis,
            "next_action": "ask_clarification",
            "clarification_required": True,
            "clarification_question": clarification_question,
            "human_review_required": False,
        }

    # Step 4: Determine whether the clarification limit is exhausted.
    clarification_exhausted = (
        analysis.clarification_needed is True
        and clarification_count >= MAX_CLARIFICATION_QUESTIONS
    )

    human_review = requires_human_review(
        analysis,
        clarification_exhausted=clarification_exhausted,
    )

    # Step 5: Return the final decision.
    return {
        "analysis": analysis,
        "next_action": "submit_request",
        "clarification_required": False,
        "clarification_question": None,
        "human_review_required": human_review,
    }
