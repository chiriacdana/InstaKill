"""Adapter for a local OpenAI-compatible chat completions server (LM Studio, Ollama)."""
from typing import Protocol

import httpx

from app import config


class LLMUnavailableError(Exception):
    """The server is unreachable, too slow, or answered with an HTTP error."""


class ChatClient(Protocol):
    model: str

    def complete(self, payload: dict) -> dict:
        """Send one chat completions request and return the decoded JSON response."""


class HttpChatClient:
    def __init__(self, url: str, model: str, timeout_seconds: float):
        self.url = url
        self.model = model
        self.timeout_seconds = timeout_seconds

    def complete(self, payload: dict) -> dict:
        try:
            response = httpx.post(self.url, json={"model": self.model, **payload},
                                  timeout=self.timeout_seconds)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise LLMUnavailableError(str(error)) from error


def client_from_env() -> HttpChatClient:
    return HttpChatClient(config.llm_url(), config.llm_model(), config.llm_timeout_seconds())
