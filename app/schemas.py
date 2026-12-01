
from typing import Literal

from pydantic import BaseModel, Field


class RequestAnalysis(BaseModel):
    customer_name: str | None = None
    contact_information: str | None = None

    request_category: Literal[
        "Repair Request",
        "Repair Status",
        "Pricing Inquiry",
        "General Inquiry",
        "Complaint",
        "Other / Unknown",
    ]

    priority: Literal["High", "Medium", "Low"] | None = None

    appliance_type: str | None = None
    problem_description: str | None = None
    priority_reason: str | None = None

    confidence: float | None = Field(
        default=None,
        ge=0,
        le=1,
    )

    risk_detected: bool | None = None

    clarification_needed: bool | None = None
    clarification_question: str | None = None
