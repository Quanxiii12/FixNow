
import unittest

from app.schemas import RequestAnalysis
from app.business_rules import requires_human_review


class TestBusinessRules(unittest.TestCase):

    def make_analysis(self, **overrides):
        data = {
            "request_category": "Repair Request",
            "priority": "Medium",
            "appliance_type": "Washing Machine",
            "problem_description": "Water leakage",
            "confidence": 0.9,
            "risk_detected": False,
            "clarification_needed": False,
            "clarification_question": None,
        }

        data.update(overrides)
        return RequestAnalysis(**data)

    def test_valid_request_does_not_require_review(self):
        analysis = self.make_analysis()

        self.assertFalse(
            requires_human_review(analysis)
        )

    def test_complaint_requires_review(self):
        analysis = self.make_analysis(
            request_category="Complaint"
        )

        self.assertTrue(
            requires_human_review(analysis)
        )

    def test_detected_risk_requires_review(self):
        analysis = self.make_analysis(
            risk_detected=True
        )

        self.assertTrue(
            requires_human_review(analysis)
        )

    def test_missing_risk_assessment_requires_review(self):
        analysis = self.make_analysis(
            risk_detected=None
        )

        self.assertTrue(
            requires_human_review(analysis)
        )

    def test_missing_clarification_assessment_requires_review(self):
        analysis = self.make_analysis(
            clarification_needed=None
        )

        self.assertTrue(
            requires_human_review(analysis)
        )

    def test_valid_clarification_does_not_require_review_yet(self):
        analysis = self.make_analysis(
            clarification_needed=True,
            clarification_question="What brand is the appliance?",
        )

        self.assertFalse(
            requires_human_review(analysis)
        )

    def test_exhausted_clarification_requires_review(self):
        analysis = self.make_analysis(
            clarification_needed=True,
            clarification_question="What brand is the appliance?",
        )

        self.assertTrue(
            requires_human_review(
                analysis,
                clarification_exhausted=True,
            )
        )

    def test_missing_clarification_question_requires_review(self):
        analysis = self.make_analysis(
            clarification_needed=True,
            clarification_question=None,
        )

        self.assertTrue(
            requires_human_review(analysis)
        )

    def test_unknown_category_requires_review(self):
        analysis = self.make_analysis(
            request_category="Other / Unknown"
        )

        self.assertTrue(
            requires_human_review(analysis)
        )

    def test_repair_without_problem_description_requires_review(self):
        analysis = self.make_analysis(
            problem_description=None
        )

        self.assertTrue(
            requires_human_review(analysis)
        )

    def test_missing_confidence_requires_review(self):
        analysis = self.make_analysis(
            confidence=None
        )

        self.assertTrue(
            requires_human_review(analysis)
        )

    def test_low_confidence_requires_review(self):
        analysis = self.make_analysis(
            confidence=0.5
        )

        self.assertTrue(
            requires_human_review(analysis)
        )

    def test_confidence_at_threshold_does_not_require_review(self):
        analysis = self.make_analysis(
            confidence=0.65
        )

        self.assertFalse(
            requires_human_review(analysis)
        )


if __name__ == "__main__":
    unittest.main()
