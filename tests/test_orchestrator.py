import unittest
from unittest.mock import patch

from core.orchestrator import detect_intent


class IntentDetectionTests(unittest.TestCase):
    def test_intent_detection_matches_keywords_as_whole_words(self):
        with patch(
            "core.orchestrator._llm_intent_fallback",
            return_value={
                "career": 0.0,
                "government": 0.0,
                "education": 0.0,
                "health": 0.0,
            },
        ) as fallback:
            scores = detect_intent("I am jobless")

        self.assertEqual(scores["career"], 0.0)
        fallback.assert_called_once()

    def test_intent_detection_matches_plural_keywords(self):
        with patch("core.orchestrator._llm_intent_fallback") as fallback:
            scores = detect_intent("I am comparing jobs, careers, and interviews")

        self.assertEqual(scores["career"], 1.0)
        fallback.assert_not_called()
