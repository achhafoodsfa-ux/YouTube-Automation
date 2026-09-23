"""
Shared Gemini client for the YouTube Automation Agent.

One production integration:
- stable API v1
- Interactions API preferred when supported by the installed SDK
- generateContent fallback for compatibility
- configurable model fallback chain
- no hard-coded API keys
"""

from __future__ import annotations

import json
import os
from typing import Any

from google import genai

try:
    from .config_loader import CONFIG
except ImportError:
    from config_loader import CONFIG

class GeminiError(RuntimeError):
    """Raised when all configured Gemini calls fail."""

def _api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        raise GeminiError("GEMINI_API_KEY is missing.")
    return key

def _text_from_response(response: Any) -> str:
    text = getattr(response, "output_text", None)
    if text:
        return str(text).strip()
    text = getattr(response, "text", None)
    if text:
        return str(text).strip()
    output = getattr(response, "output", None)
    if isinstance(output, str):
        return output.strip()
    if isinstance(output, list):
        chunks: list[str] = []
        for item in output:
            item_text = getattr(item, "text", None)
            if item_text:
                chunks.append(str(item_text))
        if chunks:
            return "\n".join(chunks).strip()
    return ""

def _client():
    return genai.Client(
        api_key=_api_key(),
        http_options={"api_version": CONFIG["ai"].get("api_version", "v1")},
    )

def generate(prompt: str, *, model: str | None = None, system_instruction: str | None = None) -> str:
    client = _client()
    candidates = [model] if model else list(CONFIG["ai"]["preferred_models"])
    errors: list[str] = []
    for candidate in candidates:
        try:
            if CONFIG["ai"].get("prefer_interactions_api", True):
                interactions = getattr(client, "interactions", None)
                create = getattr(interactions, "create", None) if interactions else None
                if callable(create):
                    input_value: Any = prompt
                    if system_instruction:
                        input_value = [
                            {"role": "system", "content": system_instruction},
                            {"role": "user", "content": prompt},
                        ]
                    response = create(model=candidate, input=input_value)
                    text = _text_from_response(response)
                    if text:
                        return text
            kwargs: dict[str, Any] = {"model": candidate, "contents": prompt}
            if system_instruction:
                kwargs["config"] = {"system_instruction": system_instruction}
            response = client.models.generate_content(**kwargs)
            text = _text_from_response(response)
            if text:
                return text
            errors.append(f"{candidate}: empty response")
        except Exception as exc:
            errors.append(f"{candidate}: {exc}")
    raise GeminiError("All configured Gemini models failed: " + " | ".join(errors))

def generate_json(prompt: str, *, model: str | None = None, system_instruction: str | None = None) -> dict[str, Any]:
    raw = generate(prompt, model=model, system_instruction=system_instruction).strip()
    cleaned = raw.replace("```json", "").replace("```", "").strip()
    try:
        value = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise GeminiError(f"Gemini returned non-JSON output: {raw[:1000]}") from exc
    if not isinstance(value, dict):
        raise GeminiError("Gemini JSON response is not an object.")
    return value