from types import SimpleNamespace
import unittest
from unittest.mock import patch

import utils.cache as cache


class CacheTests(unittest.TestCase):
    def test_cache_is_isolated_between_streamlit_sessions(self):
        first_session = {}
        second_session = {}

        with patch.object(cache, "st", SimpleNamespace(session_state=first_session)):
            cache.save_response("query", "", "first session response")
            self.assertEqual(
                cache.get_cached_response("query", ""), "first session response"
            )

        with patch.object(cache, "st", SimpleNamespace(session_state=second_session)):
            self.assertIsNone(cache.get_cached_response("query", ""))
            self.assertEqual(cache.cache_size(), 0)
            cache.save_response("query", "", "second session response")

        with patch.object(cache, "st", SimpleNamespace(session_state=first_session)):
            self.assertEqual(
                cache.get_cached_response("query", ""), "first session response"
            )

    def test_clear_cache_only_clears_the_current_session(self):
        first_session = {}
        second_session = {}

        with patch.object(cache, "st", SimpleNamespace(session_state=first_session)):
            cache.save_response("query", "", "first session response")

        with patch.object(cache, "st", SimpleNamespace(session_state=second_session)):
            cache.save_response("query", "", "second session response")
            cache.clear_cache()
            self.assertEqual(cache.cache_size(), 0)

        with patch.object(cache, "st", SimpleNamespace(session_state=first_session)):
            self.assertEqual(cache.cache_size(), 1)
