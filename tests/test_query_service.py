from types import SimpleNamespace
import unittest
from unittest.mock import patch

from core.query_service import execute_query


def _successful_agent():
    return SimpleNamespace(
        run=lambda query, context: {
            "agent": "Career",
            "recommendation": "A useful answer",
            "confidence": 0.9,
            "reason": "Relevant",
            "risk": "",
            "status": "success",
        }
    )


class QueryServiceTests(unittest.TestCase):
    def test_failed_agent_is_not_cached(self):
        failed_agent = SimpleNamespace(
            run=lambda query, context: {"status": "error", "agent": "Career"}
        )

        with patch("core.query_service.save_response") as save_response:
            with self.assertRaisesRegex(RuntimeError, "agents failed"):
                execute_query("query", "", {}, ["career"], {"career": failed_agent})

        save_response.assert_not_called()

    def test_failed_synthesis_is_not_cached(self):
        with patch(
            "core.query_service.synthesize", side_effect=RuntimeError("synthesis failed")
        ), patch("core.query_service.save_response") as save_response:
            with self.assertRaisesRegex(RuntimeError, "synthesis failed"):
                execute_query(
                    "query", "", {}, ["career"], {"career": _successful_agent()}
                )

        save_response.assert_not_called()

    def test_successful_query_is_cached_after_synthesis(self):
        synthesized = SimpleNamespace(final_response="Final answer", responses=[])
        with patch("core.query_service.synthesize", return_value=synthesized), patch(
            "core.query_service.save_response"
        ) as save_response:
            result = execute_query(
                "query", "", {}, ["career"], {"career": _successful_agent()}
            )

        self.assertEqual(result["final_response"], "Final answer")
        save_response.assert_called_once_with(
            "query",
            "",
            {
                "query": "query",
                "agent_results": [result["agent_results"][0]],
                "final_response": "Final answer",
                "elapsed": result["elapsed"],
                "routed": ["career"],
            },
        )
