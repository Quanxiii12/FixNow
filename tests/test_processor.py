
import unittest
from unittest.mock import patch

from app.processor import (
    MAX_CLARIFICATION_QUESTIONS,
    normalize_question,
    get_single_question,
    build_clarification_question,
    process_request,
)
from app.schemas import RequestAnalysis


class TestClarificationHelpers(unittest.TestCase):

    def make_analysis(self, **overrides):
        data = {
            "request_category": "Repair Request",
            "priority": "Medium",
            "appliance_type": "Washing Machine",
            "problem_description": "Water leakage",
            "confidence": 0.9,
            "risk_detected": False,
            "clarification_needed": True,
            "clarification_question": "When does the leak occur?",
        }
        data.update(overrides)
        return RequestAnalysis(**data)

    def test_normalize_question(self):
        result = normalize_question("  WHAT  is happening?!  ")
        self.assertEqual(result, "what is happening")

    def test_get_single_question_keeps_first_question(self):
        result = get_single_question(
            "When does it happen? Does it make noise?"
        )
        self.assertEqual(result, "When does it happen?")

    def test_get_single_question_adds_question_mark(self):
        result = get_single_question("What is the appliance model")
        self.assertEqual(result, "What is the appliance model?")

    def test_empty_question_returns_none(self):
        self.assertIsNone(get_single_question(None))
        self.assertIsNone(get_single_question("   "))

    def test_first_repair_question_asks_for_appliance(self):
        analysis = self.make_analysis(appliance_type=None)

        result = build_clarification_question(
            analysis, "My appliance is broken", 0
        )

        self.assertEqual(result, "Which appliance needs repair?")

    def test_first_repair_question_asks_about_problem(self):
        analysis = self.make_analysis(appliance_type="Dishwasher")

        result = build_clarification_question(
            analysis, "My dishwasher has a problem", 0
        )

        self.assertEqual(
            result,
            "What happens when you try to use your Dishwasher?",
        )

    def test_second_repair_question_uses_ai_question(self):
        analysis = self.make_analysis(
            clarification_question="When does the leaking start?"
        )

        conversation = [
            {"role": "user", "content": "My washing machine leaks."},
            {
                "role": "assistant",
                "content": "What happens when you try to use your Washing Machine?",
            },
        ]

        result = build_clarification_question(
            analysis, conversation, 1
        )

        self.assertEqual(
            result,
            "When does the leaking start?",
        )

    def test_repeated_ai_question_uses_fallback(self):
        analysis = self.make_analysis(
            clarification_question="What happens when you try to use your washing machine?"
        )

        conversation = [
            {
                "role": "assistant",
                "content": "What happens when you try to use your Washing Machine?",
            }
        ]

        result = build_clarification_question(
            analysis, conversation, 1
        )

        self.assertEqual(
            result,
            "When during normal use do you notice the problem?",
        )

    def test_other_category_uses_ai_question(self):
        analysis = self.make_analysis(
            request_category="Pricing Inquiry",
            clarification_question="Which service are you interested in?",
        )

        result = build_clarification_question(
            analysis, "How much does repair cost?", 0
        )

        self.assertEqual(
            result,
            "Which service are you interested in?",
        )

    def test_other_category_uses_fallback_for_repeated_question(self):
        analysis = self.make_analysis(
            request_category="General Inquiry",
            clarification_question="What service do you need?",
        )

        conversation = [
            {
                "role": "assistant",
                "content": "What service do you need?",
            }
        ]

        result = build_clarification_question(
            analysis, conversation, 1
        )

        self.assertEqual(
            result,
            "Could you provide one more detail about your request?",
        )


class TestRequestProcessing(unittest.TestCase):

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

    def test_maximum_clarification_questions_is_two(self):
        self.assertEqual(MAX_CLARIFICATION_QUESTIONS, 2)

    def test_invalid_clarification_count_is_rejected(self):
        invalid_values = (-1, 3, 1.5, True)

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    process_request("Test conversation", value)

    @patch("app.processor.process_message")
    def test_valid_clarification_returns_ask_action(self, mock_process):
        mock_process.return_value = self.make_analysis(
            clarification_needed=True,
            clarification_question="When does the leak occur?",
        )

        result = process_request("My washing machine leaks", 0)

        self.assertEqual(result["next_action"], "ask_clarification")
        self.assertTrue(result["clarification_required"])
        self.assertFalse(result["human_review_required"])
        self.assertEqual(
            result["clarification_question"],
            "What happens when you try to use your Washing Machine?",
        )
        mock_process.assert_called_once()

    @patch("app.processor.process_message")
    def test_complete_request_returns_submit_action(self, mock_process):
        mock_process.return_value = self.make_analysis()

        result = process_request("My washing machine leaks", 0)

        self.assertEqual(result["next_action"], "submit_request")
        self.assertFalse(result["clarification_required"])
        self.assertIsNone(result["clarification_question"])
        self.assertFalse(result["human_review_required"])

    @patch("app.processor.process_message")
    def test_exhausted_clarification_requires_human_review(self, mock_process):
        mock_process.return_value = self.make_analysis(
            clarification_needed=True,
            clarification_question="When does the leak occur?",
        )

        result = process_request("Still not sure", 2)

        self.assertEqual(result["next_action"], "submit_request")
        self.assertFalse(result["clarification_required"])
        self.assertTrue(result["human_review_required"])

    @patch("app.processor.process_message")
    def test_complaint_is_submitted_for_human_review(self, mock_process):
        mock_process.return_value = self.make_analysis(
            request_category="Complaint",
            clarification_needed=True,
            clarification_question="Can you explain what happened?",
        )

        result = process_request("I want to make a complaint", 0)

        self.assertEqual(result["next_action"], "submit_request")
        self.assertTrue(result["human_review_required"])


if __name__ == "__main__":
    unittest.main()
