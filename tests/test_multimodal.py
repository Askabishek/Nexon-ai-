from io import BytesIO
from types import SimpleNamespace
import unittest

from utils.multimodal import get_file_context


class MultimodalTests(unittest.TestCase):
    def test_non_utf8_text_file_is_decoded_with_replacement(self):
        uploaded_file = SimpleNamespace(
            type="text/plain",
            read=BytesIO(b"valid text \xff more text").read,
        )

        self.assertEqual(
            get_file_context(uploaded_file), "valid text \ufffd more text"
        )
