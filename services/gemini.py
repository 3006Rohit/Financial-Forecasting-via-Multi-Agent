"""Backend-only client for Gemini's generateContent API."""

import re

import requests

from config.config import settings


def generate_text(
    prompt: str,
    *,
    model: str,
    temperature: float,
    max_tokens: int,
    timeout: int,
    json_output: bool = False,
) -> str:
    key = settings.gemini_api_key.get_secret_value().strip()
    if not key:
        raise RuntimeError("Gemini requires GEMINI_API_KEY in the backend environment.")
    if not re.fullmatch(r"gemini-[a-zA-Z0-9][a-zA-Z0-9._-]*", model):
        raise ValueError("Enter a Gemini model ID, such as gemini-2.5-flash.")

    generation_config = {"temperature": temperature, "maxOutputTokens": max_tokens}
    if json_output:
        generation_config["responseMimeType"] = "application/json"

    try:
        response = requests.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            headers={"x-goog-api-key": key},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": generation_config,
            },
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise RuntimeError("Could not reach the Gemini API.") from exc

    if response.status_code == 429:
        raise RuntimeError("Gemini rate limit or quota reached. Try again later or use fewer rounds.")
    if response.status_code in (401, 403):
        raise RuntimeError("Gemini denied access. Check the backend API key and model permissions.")
    if not response.ok:
        raise RuntimeError(f"Gemini returned HTTP {response.status_code} for {model}.")

    candidates = response.json().get("candidates") or []
    if not candidates:
        raise RuntimeError("Gemini returned no response.")
    parts = candidates[0].get("content", {}).get("parts", [])
    text = "".join(part.get("text", "") for part in parts if not part.get("thought"))
    if not text.strip():
        raise RuntimeError("Gemini returned no usable text.")
    return text
