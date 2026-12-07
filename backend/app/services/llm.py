"""The one place that talks to the model server.

Works with any server that speaks the OpenAI Chat Completions API (Ollama, LM Studio, vLLM,
OpenAI...). Configured only by LLM_BASE_URL, LLM_MODEL and LLM_API_KEY.

Prompts and answers contain work notes, so they are never logged: failures are logged by
status code only.
"""

import logging
import re

import httpx

from ..config import settings
from .errors import Unavailable

log = logging.getLogger(__name__)

# Local models on a laptop can take a while to answer; connecting should be quick.
TIMEOUT = httpx.Timeout(120.0, connect=5.0)
# Reasoning models (Qwen 3, DeepSeek R1...) may put their thinking in the answer.
_THINKING = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def complete(system: str, user: str) -> str:
    """Send one system and one user message; return the model's answer as plain text."""
    payload = {
        "model": settings.llm_model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0.2,  # stick to the facts given
    }
    response = _post(payload)
    if response.status_code == 400 and "temperature" in response.text.lower():
        # Some models accept only the default temperature.
        payload.pop("temperature")
        response = _post(payload)
    _raise_for_status(response)

    try:
        text = response.json()["choices"][0]["message"]["content"] or ""
    except (ValueError, KeyError, IndexError, TypeError):
        log.warning("Model server sent an answer in an unexpected format")
        raise Unavailable("The AI model server sent an answer the app couldn't read.") from None
    text = _THINKING.sub("", text).strip()
    if not text:
        raise Unavailable("The AI returned an empty answer. Try again.")
    return text


def _post(payload: dict) -> httpx.Response:
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    try:
        return httpx.post(url, json=payload, headers=headers, timeout=TIMEOUT)
    except httpx.TimeoutException:
        log.warning("Model server timed out")
        raise Unavailable("The AI took too long to answer. Try again in a minute.") from None
    except httpx.HTTPError:
        log.warning("Model server unreachable")
        raise Unavailable("The AI isn't available right now: the app can't reach the model server. Everything else still works.") from None


def _raise_for_status(response: httpx.Response) -> None:
    if response.is_success:
        return
    log.warning("Model server returned HTTP %s", response.status_code)
    if response.status_code in (401, 403):
        raise Unavailable("The AI model server refused the app's API key (LLM_API_KEY).")
    if response.status_code == 404:
        raise Unavailable(f"The AI model “{settings.llm_model}” isn't available on the model server (LLM_MODEL).")
    raise Unavailable("The AI model server returned an error. Try again in a minute.")
