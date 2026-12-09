"""Every test runs offline: the LLM client and the spam filters are fakes unless a test injects others."""
import pytest

from app.api import deps
from app.main import app
from app.moderation.spam import OffSpamFilter
from tests.fakes import TimeoutChatClient


@pytest.fixture(autouse=True)
def offline_models():
    app.dependency_overrides[deps.get_chat_client] = TimeoutChatClient
    app.dependency_overrides[deps.get_spam_filter] = OffSpamFilter
    app.dependency_overrides[deps.get_classifier_filter] = OffSpamFilter
    app.dependency_overrides[deps.get_llm_filter] = OffSpamFilter
    yield
    app.dependency_overrides.clear()
