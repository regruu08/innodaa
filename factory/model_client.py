"""Authorized model credential resolution and optional LLM adapter."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class GeneratorBackend:
    """Resolved generation backend and declared model identifier."""

    mode: str
    model_id: str
    api_key_env: str | None = None


def resolve_backend(
    requested_provider: str = "local", requested_model: str | None = None
) -> GeneratorBackend:
    """Select an authorized backend using environment variables only."""
    provider = requested_provider.lower().strip()

    if provider == "local":
        return GeneratorBackend(mode="local-ast", model_id="none (local AST synthesizer)")

    gemini_env = (
        "GEMINI_API_KEY"
        if os.environ.get("GEMINI_API_KEY")
        else ("GOOGLE_API_KEY" if os.environ.get("GOOGLE_API_KEY") else None)
    )
    openai_env = "OPENAI_API_KEY" if os.environ.get("OPENAI_API_KEY") else None

    if provider == "gemini":
        if not gemini_env:
            raise RuntimeError(
                "Requested --provider gemini but neither GEMINI_API_KEY nor GOOGLE_API_KEY is set."
            )
        return GeneratorBackend(
            mode="gemini",
            model_id=requested_model or "gemini-2.5-flash",
            api_key_env=gemini_env,
        )

    if provider == "openai":
        if not openai_env:
            raise RuntimeError("Requested --provider openai but OPENAI_API_KEY is not set.")
        return GeneratorBackend(
            mode="openai",
            model_id=requested_model or "gpt-4.1-mini",
            api_key_env=openai_env,
        )

    if provider == "auto":
        if gemini_env:
            return GeneratorBackend(
                mode="gemini",
                model_id=requested_model or "gemini-2.5-flash",
                api_key_env=gemini_env,
            )
        if openai_env:
            return GeneratorBackend(
                mode="openai",
                model_id=requested_model or "gpt-4.1-mini",
                api_key_env=openai_env,
            )
        return GeneratorBackend(mode="local-ast", model_id="none (no API key in env)")

    raise ValueError(
        f"Unsupported provider {requested_provider!r}; expected auto, local, gemini, or openai."
    )


def _post_json(url: str, payload: bytes, headers: dict[str, str]) -> dict[str, object]:
    """Send an HTTPS JSON POST request and decode the JSON response."""
    if not url.startswith("https://"):
        raise ValueError(f"Refusing non-HTTPS outbound URL: {url}")
    req = urllib.request.Request(  # noqa: S310 - scheme validated above
        url, data=payload, method="POST"
    )
    # Credentials are scoped to the first request even if a provider redirects.
    for name, value in headers.items():
        req.add_unredirected_header(name, value)
    with urllib.request.urlopen(req, timeout=45) as resp:  # noqa: S310 - scheme validated above
        data = json.loads(resp.read().decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object response from model backend.")
    return data


def optional_llm_review(backend: GeneratorBackend, prompt: str) -> str | None:
    """Query the configured model API if an authorized key env var is active."""
    if backend.mode == "local-ast" or not backend.api_key_env:
        return None
    api_key = os.environ.get(backend.api_key_env, "")
    if not api_key:
        return None

    if backend.mode == "gemini":
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{backend.model_id}:generateContent"
        )
        payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
        body = _post_json(
            url,
            payload,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
        )
        candidates = body.get("candidates", [])
        if isinstance(candidates, list) and candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            return "".join(str(p.get("text", "")) for p in parts)
        return None

    if backend.mode == "openai":
        url = "https://api.openai.com/v1/chat/completions"
        payload = json.dumps(
            {
                "model": backend.model_id,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.2,
            }
        ).encode("utf-8")
        body = _post_json(
            url,
            payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        choices = body.get("choices", [])
        if isinstance(choices, list) and choices:
            return str(choices[0].get("message", {}).get("content", ""))
        return None

    return None
