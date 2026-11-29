"""
Dual-Mode LLM Client for EventRescue Maestro
Provides live Gemini API connectivity when GEMINI_API_KEY is available,
with automated seamless fallback to deterministic synthesis for offline execution.
"""

import json
import os
import re
from typing import Callable, Optional
import urllib.error
import urllib.request


class LLMClient:
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or os.environ.get("GEMINI_API_KEY")
        self.model = model or os.environ.get("EVENTRESCUE_LLM_MODEL", "gemini-1.5-flash")

    @property
    def is_live(self) -> bool:
        """Returns True if live API credentials are configured."""
        return bool(self.api_key)

    def invoke(self, system_prompt: str, user_prompt: str) -> str:
        """
        Invoke the live LLM API if credentials exist, otherwise raise RuntimeError
        to allow callers to invoke their deterministic synthesis fallback.
        """
        if not self.api_key:
            raise RuntimeError("GEMINI_API_KEY not configured. Falling back to deterministic synthesizer.")

        if not re.match(r"^[a-zA-Z0-9.\-_]+$", self.model):
            raise ValueError(f"Invalid model name format: {self.model}")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        payload = {
            "system_instruction": {
                "parts": [{"text": system_prompt}]
            },
            "contents": [
                {
                    "parts": [{"text": user_prompt}]
                }
            ],
            "generationConfig": {
                "response_mime_type": "application/json",
                "temperature": 0.1
            }
        }

        # Pass API key securely via x-goog-api-key header to avoid URL leakage
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            },
            method="POST"
        )

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    if parts:
                        return parts[0].get("text", "")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                raise RuntimeError(f"Gemini API rate limit exceeded (HTTP 429). Triggering deterministic fallback: {e}")
            elif e.code == 503:
                raise RuntimeError(f"Gemini API service unavailable (HTTP 503). Triggering deterministic fallback: {e}")
            raise RuntimeError(f"Gemini API HTTP {e.code} error: {e}")
        except (urllib.error.URLError, TimeoutError) as e:
            raise RuntimeError(f"Gemini API network/timeout error: {e}. Triggering deterministic fallback.")

        raise RuntimeError("Empty response received from Gemini API.")


def get_default_llm_invoker() -> Optional[Callable[[str, str], str]]:
    """Return invoker function if GEMINI_API_KEY exists, else None for deterministic mode."""
    client = LLMClient()
    if client.is_live:
        return client.invoke
    return None
