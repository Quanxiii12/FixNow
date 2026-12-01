
from app.schemas import RequestAnalysis


MIN_AI_CONFIDENCE = 0.65


def requires_human_review(
    analysis: RequestAnalysis,
    clarification_exhausted: bool = False,
) -> bool:
    """
    Determine whether a customer request needs human review.
    """

    # Complaints require immediate human review.
    if analysis.request_category == "Complaint":
        return True

    # Potential safety risks require immediate human review.
    if analysis.risk_detected is not False:
        return True

    # Missing clarification assessment requires human review.
    if analysis.clarification_needed is None:
        return True

    # Allow clarification before escalating incomplete requests.
    if analysis.clarification_needed is True:

        if clarification_exhausted:
            return True

        if not analysis.clarification_question:
            return True

        return False

    # Unknown requests require human review if clarification
    # did not resolve the uncertainty.
    if analysis.request_category == "Other / Unknown":
        return True

    # A repair request needs a problem description.
    if (
        analysis.request_category == "Repair Request"
        and not analysis.problem_description
    ):
        return True

    # Missing or low confidence requires human review.
    if analysis.confidence is None:
        return True

    if analysis.confidence < MIN_AI_CONFIDENCE:
        return True

    return False
