"""Text generation with a local Ollama server."""
import json
from collections.abc import AsyncIterator

import httpx

from ..config import settings


class LLMError(Exception):
    """Message is safe to show to the user."""


def _unreachable() -> LLMError:
    return LLMError("Can't reach Ollama. Make sure it is installed and running.")


async def stream_chat(
    messages: list[dict], model: str = "", temperature: float = 0.7
) -> AsyncIterator[str]:
    model = model or settings.ollama_model
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "options": {"temperature": temperature},
    }
    # Long read timeout: the first request waits while Ollama loads the model.
    timeout = httpx.Timeout(300, connect=5)
    try:
        async with httpx.AsyncClient(base_url=settings.ollama_url, timeout=timeout) as client:
            async with client.stream("POST", "/api/chat", json=payload) as response:
                if response.status_code == 404:
                    raise LLMError(f"Model '{model}' is not installed. Run: ollama pull {model}")
                if response.status_code != 200:
                    raise LLMError(f"Ollama returned an error ({response.status_code}).")
                async for line in response.aiter_lines():
                    if not line:
                        continue
                    chunk = json.loads(line)
                    if "error" in chunk:
                        raise LLMError(f"Ollama error: {chunk['error']}")
                    if text := chunk.get("message", {}).get("content"):
                        yield text
                    if chunk.get("done"):
                        return
    except httpx.ConnectError:
        raise _unreachable() from None
    except httpx.TimeoutException:
        raise LLMError("The model took too long to respond.") from None
    except httpx.HTTPError:
        raise LLMError("Lost the connection to Ollama.") from None


async def complete_json(messages: list[dict], schema: dict, model: str = "") -> dict:
    """One-shot completion constrained to a JSON schema."""
    payload = {
        "model": model or settings.ollama_model,
        "messages": messages,
        "stream": False,
        "format": schema,
        "options": {"temperature": 0},
    }
    async with httpx.AsyncClient(base_url=settings.ollama_url, timeout=120) as client:
        response = await client.post("/api/chat", json=payload)
        response.raise_for_status()
        return json.loads(response.json()["message"]["content"])


async def list_models() -> list[str]:
    try:
        async with httpx.AsyncClient(base_url=settings.ollama_url, timeout=3) as client:
            response = await client.get("/api/tags")
            response.raise_for_status()
            return sorted(m["name"] for m in response.json()["models"])
    except httpx.HTTPError:
        raise _unreachable() from None
