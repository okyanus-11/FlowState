"""Streaming client for local OpenAI-compatible inference servers."""
from __future__ import annotations
import json
from collections.abc import Iterator
import httpx


class InferenceError(RuntimeError):
    """A local inference request failed."""


class LocalLLMClient:
    def __init__(self, base_url: str, timeout: float = 300.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def complete_chat(self, model: str, messages: list[dict[str, str]],
                      temperature: float = 0.1, max_tokens: int = 4096) -> str:
        """Return one non-streaming assistant response for agent action protocols."""
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                json={"model": model, "messages": messages, "temperature": temperature,
                      "max_tokens": max_tokens, "stream": False},
                headers={"Authorization": "Bearer local-flowstate"},
                timeout=self.timeout,
            )
            response.raise_for_status()
            payload = response.json()
            content = payload["choices"][0]["message"].get("content")
            if not isinstance(content, str):
                raise InferenceError("Local model returned an empty or unsupported response.")
            return content
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise InferenceError(f"Local chat completion failed: {exc}") from exc

    def health(self) -> bool:
        """Check llama-server's lightweight health endpoint."""
        try:
            response = httpx.get(
                f"{self.base_url.rsplit('/v1', 1)[0]}/health", timeout=2.5
            )
            return response.is_success
        except httpx.HTTPError:
            return False

    def available_models(self) -> list[dict]:
        """Return model identifiers exposed by an OpenAI-compatible local server."""
        try:
            response = httpx.get(f"{self.base_url}/models", timeout=3.0)
            response.raise_for_status()
            payload = response.json()
            return payload.get("data", []) if isinstance(payload, dict) else []
        except (httpx.HTTPError, ValueError, TypeError):
            return []

    def stream_chat(self, model: str, messages: list[dict[str, str]],
                    temperature: float = 0.2, max_tokens: int = 4096) -> Iterator[str]:
        payload = {"model": model, "messages": messages, "temperature": temperature,
                   "max_tokens": max_tokens, "stream": True}
        try:
            with httpx.stream("POST", f"{self.base_url}/chat/completions", json=payload,
                              headers={"Authorization": "Bearer local-flowstate"},
                              timeout=self.timeout) as response:
                if response.is_error:
                    body = response.read().decode("utf-8", errors="replace")
                    raise InferenceError(f"Local server returned HTTP {response.status_code}: {body}")
                for line in response.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        content = json.loads(data)["choices"][0].get("delta", {}).get("content")
                        if isinstance(content, str) and content:
                            yield content
                    except (ValueError, KeyError, IndexError, TypeError):
                        continue
        except httpx.HTTPError as exc:
            raise InferenceError(
                f"Cannot reach local inference server at {self.base_url}: {exc}"
            ) from exc
