import time
from collections.abc import Sequence
from typing import Any

import httpx

from app.services.runtime_metrics import runtime_metrics

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


class GroqClientError(Exception):
    """Raised when Groq cannot provide a usable completion response."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class GroqContentRefused(GroqClientError):
    """Raised when the provider refuses to classify the submitted content."""


class GroqClient:
    """Small HTTPX wrapper for Groq chat completions."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        timeout_seconds: float = 5.0,
        max_retries: int = 1,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.transport = transport

    def create_chat_completion(
        self,
        messages: Sequence[dict[str, str]],
        *,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        started = time.perf_counter()
        try:
            return self._create_chat_completion(messages, response_format=response_format)
        finally:
            runtime_metrics.record_ai_call((time.perf_counter() - started) * 1000)

    def _create_chat_completion(
        self,
        messages: Sequence[dict[str, str]],
        *,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        if not self.api_key:
            raise GroqClientError(
                "Groq API key is not configured (HTTP 503)",
                status_code=503,
            )

        request_body: dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "temperature": 0,
            "max_tokens": 120,
            "response_format": response_format or {"type": "json_object"},
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            with httpx.Client(timeout=self.timeout_seconds, transport=self.transport) as client:
                for attempt in range(self.max_retries + 1):
                    try:
                        response = client.post(
                            GROQ_CHAT_COMPLETIONS_URL,
                            headers=headers,
                            json=request_body,
                        )
                    except httpx.TimeoutException as exc:
                        if attempt < self.max_retries:
                            time.sleep(0.1 * (attempt + 1))
                            continue
                        raise GroqClientError(
                            "Groq request timed out (HTTP 504)",
                            status_code=504,
                        ) from exc
                    except httpx.NetworkError as exc:
                        if attempt < self.max_retries:
                            time.sleep(0.1 * (attempt + 1))
                            continue
                        raise GroqClientError(
                            "Groq network request failed (HTTP 502)",
                            status_code=502,
                        ) from exc

                    if response.status_code == 429:
                        raise GroqClientError(
                            "Groq rate limit reached (HTTP 429)",
                            status_code=429,
                        )
                    if response.status_code >= 500:
                        if attempt < self.max_retries:
                            time.sleep(0.1 * (attempt + 1))
                            continue
                        raise GroqClientError(
                            f"Groq service is unavailable (HTTP {response.status_code})",
                            status_code=response.status_code,
                        )
                    if response.is_error:
                        provider_detail = ""
                        try:
                            error_data = response.json().get("error", {})
                            if isinstance(error_data, dict) and isinstance(
                                error_data.get("message"), str
                            ):
                                provider_detail = error_data["message"][:160]
                        except (AttributeError, ValueError):
                            pass
                        if response.status_code == 400 and provider_detail.startswith(
                            "Failed to validate JSON"
                        ):
                            raise GroqContentRefused(
                                "Groq could not safely classify the submitted message (HTTP 400)",
                                status_code=400,
                            )
                        suffix = f": {provider_detail}" if provider_detail else ""
                        raise GroqClientError(
                            f"Groq request failed (HTTP {response.status_code}){suffix}",
                            status_code=response.status_code,
                        )

                    try:
                        message = response.json()["choices"][0]["message"]
                    except (KeyError, IndexError, TypeError, ValueError) as exc:
                        raise GroqClientError(
                            "Groq returned an invalid response (HTTP 502)",
                            status_code=502,
                        ) from exc
                    if not isinstance(message, dict):
                        raise GroqClientError(
                            "Groq returned an invalid response (HTTP 502)",
                            status_code=502,
                        )
                    if isinstance(message.get("refusal"), str) and message["refusal"].strip():
                        raise GroqContentRefused(
                            "Groq refused to process the message",
                            status_code=response.status_code,
                        )
                    content = message.get("content")
                    if not isinstance(content, str):
                        raise GroqClientError(
                            "Groq returned an invalid response (HTTP 502)",
                            status_code=502,
                        )
                    return content
        except httpx.HTTPError as exc:
            raise GroqClientError("Groq request failed (HTTP 502)", status_code=502) from exc

        raise GroqClientError("Groq request failed (HTTP 502)", status_code=502)
