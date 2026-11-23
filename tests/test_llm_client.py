"""
Unit tests for Dual-Mode LLM Client (tests/test_llm_client.py)
Verifies live Gemini API invocation, exception handling (HTTP 429, 503, timeouts),
and graceful fallback to deterministic synthesis.
"""

import io
import json
import os
import unittest
from unittest.mock import MagicMock, patch
import urllib.error

from src.agents.llm_client import LLMClient, get_default_llm_invoker


class TestLLMClient(unittest.TestCase):
    def test_client_init_without_key(self):
        with patch.dict(os.environ, {}, clear=True):
            client = LLMClient()
            self.assertFalse(client.is_live)
            with self.assertRaises(RuntimeError) as ctx:
                client.invoke("sys", "user")
            self.assertIn("Falling back to deterministic synthesizer", str(ctx.exception))

    def test_client_init_with_explicit_key(self):
        client = LLMClient(api_key="TEST_API_KEY_123")
        self.assertTrue(client.is_live)
        self.assertEqual(client.model, "gemini-1.5-flash")

    def test_successful_invocation(self):
        client = LLMClient(api_key="TEST_KEY")
        mock_response = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"text": json.dumps({"plan": "OPT-1", "status": "READY"})}
                        ]
                    }
                }
            ]
        }
        mock_resp_bytes = json.dumps(mock_response).encode("utf-8")

        mock_cm = MagicMock()
        mock_cm.__enter__.return_value.read.return_value = mock_resp_bytes

        with patch("urllib.request.urlopen", return_value=mock_cm):
            result = client.invoke("System prompt", "User prompt")
            parsed = json.loads(result)
            self.assertEqual(parsed["plan"], "OPT-1")
            self.assertEqual(parsed["status"], "READY")

    def test_empty_candidates_response(self):
        client = LLMClient(api_key="TEST_KEY")
        mock_response = {"candidates": []}
        mock_resp_bytes = json.dumps(mock_response).encode("utf-8")

        mock_cm = MagicMock()
        mock_cm.__enter__.return_value.read.return_value = mock_resp_bytes

        with patch("urllib.request.urlopen", return_value=mock_cm):
            with self.assertRaises(RuntimeError) as ctx:
                client.invoke("System", "User")
            self.assertIn("Empty response received from Gemini API", str(ctx.exception))

    def test_http_429_rate_limit(self):
        client = LLMClient(api_key="TEST_KEY")
        fp = io.BytesIO(b'{"error": {"code": 429, "message": "Resource exhausted"}}')
        err = urllib.error.HTTPError("https://api.example.com", 429, "Too Many Requests", {}, fp)

        with patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(RuntimeError) as ctx:
                client.invoke("System", "User")
            self.assertIn("rate limit exceeded (HTTP 429)", str(ctx.exception))
            self.assertIn("Triggering deterministic fallback", str(ctx.exception))

    def test_http_503_service_unavailable(self):
        client = LLMClient(api_key="TEST_KEY")
        fp = io.BytesIO(b'{"error": {"code": 503, "message": "Service Unavailable"}}')
        err = urllib.error.HTTPError("https://api.example.com", 503, "Service Unavailable", {}, fp)

        with patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(RuntimeError) as ctx:
                client.invoke("System", "User")
            self.assertIn("service unavailable (HTTP 503)", str(ctx.exception))
            self.assertIn("Triggering deterministic fallback", str(ctx.exception))

    def test_network_timeout_error(self):
        client = LLMClient(api_key="TEST_KEY")
        err = urllib.error.URLError("Connection timed out")

        with patch("urllib.request.urlopen", side_effect=err):
            with self.assertRaises(RuntimeError) as ctx:
                client.invoke("System", "User")
            self.assertIn("network/timeout error", str(ctx.exception))
            self.assertIn("Triggering deterministic fallback", str(ctx.exception))

    def test_get_default_llm_invoker(self):
        with patch.dict(os.environ, {}, clear=True):
            invoker = get_default_llm_invoker()
            self.assertIsNone(invoker)

        with patch.dict(os.environ, {"GEMINI_API_KEY": "KEY_MOCK_ENV"}):
            invoker = get_default_llm_invoker()
            self.assertTrue(callable(invoker))


if __name__ == "__main__":
    unittest.main()
