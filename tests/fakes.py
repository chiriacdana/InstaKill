"""Fake LLM server and fake filters for the Week 9 tests: no network, no model download."""
import json

from app.llm.client import LLMUnavailableError
from app.moderation.spam import SpamVerdict


def message(content=None, tool_calls=None) -> dict:
    msg = {"role": "assistant", "content": content}
    if tool_calls is not None:
        msg["tool_calls"] = tool_calls
    return {"choices": [{"message": msg}]}


def tool_call(arguments, name="propose_rewrite") -> dict:
    arguments = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return message(tool_calls=[{"id": "call_1", "type": "function",
                                "function": {"name": name, "arguments": arguments}}])


class FakeChatClient:
    """Replays the given responses; an exception in the list is raised instead."""

    model = "fake-model"

    def __init__(self, *responses):
        self.responses = list(responses)
        self.payloads = []

    def complete(self, payload: dict) -> dict:
        self.payloads.append(payload)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class TimeoutChatClient(FakeChatClient):
    def complete(self, payload: dict) -> dict:
        self.payloads.append(payload)
        raise LLMUnavailableError("timed out")


class FakeSpamFilter:
    """Flags every text that contains one of the given words."""

    def __init__(self, *spam_words):
        self.spam_words = spam_words
        self.texts = []

    def check(self, text: str) -> SpamVerdict:
        self.texts.append(text)
        is_spam = any(word in text.lower() for word in self.spam_words)
        return SpamVerdict(is_spam=is_spam, probability=0.99 if is_spam else 0.01)


class FailingSpamFilter:
    def check(self, text: str):
        raise RuntimeError("model missing")
