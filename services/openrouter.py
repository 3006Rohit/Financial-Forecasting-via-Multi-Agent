"""Backend client for OpenRouter's free hosted models."""

import re

import requests

from config.config import settings


NEMOTRON_MODEL = "nvidia/nemotron-3.5-super-vl:free"


def generate_text(
    prompt: str,
    *,
    model: str,
    temperature: float,
    max_tokens: int,
    timeout: int,
    json_output: bool = False,
    json_schema: dict | None = None,
) -> str:
    key = settings.openrouter_api_key.get_secret_value().strip()
    if not key:
        raise RuntimeError("OpenRouter requires OPENROUTER_API_KEY in the backend environment.")
    if not re.fullmatch(r"[~\w.-]+/[\w.-]+:free", model):
        raise ValueError("OpenRouter requires an explicit model ID ending in :free.")

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if model == NEMOTRON_MODEL:
        payload["reasoning"] = {"enabled": False}
    if json_schema is not None:
        payload["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "agent_response", "strict": True, "schema": json_schema},
        }
    elif json_output:
        payload["response_format"] = {"type": "json_object"}
    if json_output or json_schema is not None:
        payload["provider"] = {"require_parameters": True}

    try:
        response = requests.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=timeout,
            allow_redirects=False,
        )
    except requests.RequestException as exc:
        raise RuntimeError("Could not reach OpenRouter.") from exc

    if response.status_code == 429:
        raise RuntimeError("OpenRouter free-model usage limit reached. Try again later.")
    if response.status_code in (401, 403):
        raise RuntimeError("OpenRouter denied access. Check the backend API key and model availability.")
    if response.status_code in (402, 404):
        raise RuntimeError("The requested free OpenRouter model is unavailable. Choose another :free model.")
    if response.status_code != 200:
        raise RuntimeError(f"OpenRouter returned HTTP {response.status_code}.")

    choices = response.json().get("choices") or []
    text = choices[0].get("message", {}).get("content") if choices else None
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("OpenRouter returned no usable text.")
    return text
