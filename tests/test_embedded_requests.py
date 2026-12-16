# Identity Theft - GNU GPL v3; see LICENSE and NOTICE.
"""The desktop app dispatches UI and API requests without opening an HTTP listener."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engine"))
import app  # noqa: E402
from embedded import dispatch, encode_api_response, encode_html_response  # noqa: E402


class EmbeddedRequestTests(unittest.TestCase):
    def test_ui_is_served_through_the_existing_handler_in_memory(self):
        response = dispatch(app.H, "GET", "/")

        self.assertEqual(response.status, 200)
        self.assertIn(b"Identity Theft", response.body)
        self.assertTrue(dict(response.headers)["Content-Type"].startswith("text/html"))
        rendered = encode_html_response(response)
        self.assertIn(b'http-equiv="Content-Security-Policy"', rendered)
        self.assertIn(b"script-src", rendered)
        self.assertNotIn(b"frame-ancestors", rendered)

    def test_api_status_and_headers_survive_the_custom_scheme(self):
        response = dispatch(app.H, "GET", "/api/wardrobe-check")

        self.assertIn(response.status, (200, 404))
        wrapped = encode_api_response(response)
        self.assertEqual(wrapped[:4], b"ITR1")
        metadata_size = int.from_bytes(wrapped[4:8], "big")
        metadata = json.loads(wrapped[8:8 + metadata_size])
        self.assertEqual(metadata["status"], response.status)
        self.assertEqual(wrapped[8 + metadata_size:], response.body)

    def test_unsupported_method_and_invalid_target_are_rejected(self):
        self.assertEqual(dispatch(app.H, "PUT", "/api/state").status, 405)
        self.assertEqual(dispatch(app.H, "GET", "http://127.0.0.1/").status, 400)
        self.assertEqual(dispatch(app.H, "GET", "/bad\r\nHost: example.com").status, 400)


if __name__ == "__main__":
    unittest.main()
