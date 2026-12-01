
import unittest

from pydantic import ValidationError

from app.schemas import RequestAnalysis


class TestRequestAnalysis(unittest.TestCase):

    def test_valid_request_analysis(self):
        analysis = RequestAnalysis(
            request_category="Repair Request",
            priority="High",
            appliance_type="Washing Machine",
            problem_description="Water leakage",
            confidence=0.9,
            risk_detected=False,
            clarification_needed=False,
        )

        self.assertEqual(
            analysis.request_category,
            "Repair Request",
        )
        self.assertEqual(analysis.priority, "High")
        self.assertEqual(analysis.confidence, 0.9)

    def test_optional_fields_can_be_empty(self):
        analysis = RequestAnalysis(
            request_category="General Inquiry"
        )

        self.assertIsNone(analysis.customer_name)
        self.assertIsNone(analysis.contact_information)
        self.assertIsNone(analysis.priority)
        self.assertIsNone(analysis.appliance_type)

    def test_invalid_category_is_rejected(self):
        with self.assertRaises(ValidationError):
            RequestAnalysis(
                request_category="Unknown Category"
            )

    def test_invalid_priority_is_rejected(self):
        with self.assertRaises(ValidationError):
            RequestAnalysis(
                request_category="Repair Request",
                priority="Urgent",
            )

    def test_confidence_out_of_range_is_rejected(self):
        for value in (-0.1, 1.1):
            with self.subTest(confidence=value):
                with self.assertRaises(ValidationError):
                    RequestAnalysis(
                        request_category="Repair Request",
                        confidence=value,
                    )

    def test_confidence_boundary_values_are_valid(self):
        for value in (0.0, 1.0):
            with self.subTest(confidence=value):
                analysis = RequestAnalysis(
                    request_category="Repair Request",
                    confidence=value,
                )
                self.assertEqual(analysis.confidence, value)

    def test_missing_request_category_is_rejected(self):
        with self.assertRaises(ValidationError):
            RequestAnalysis(
                confidence=0.9
            )


if __name__ == "__main__":
    unittest.main()
