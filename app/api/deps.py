"""FastAPI dependencies for the LLM client and the spam filters (tests override them with fakes)."""
from functools import lru_cache

from app import config
from app.llm.client import ChatClient, client_from_env
from app.moderation.spam import ClassifierSpamFilter, LLMSpamFilter, OffSpamFilter, SpamFilter


def get_chat_client() -> ChatClient:
    return client_from_env()


@lru_cache
def _classifier() -> ClassifierSpamFilter:
    return ClassifierSpamFilter()  # one instance, so the model is loaded once


def get_classifier_filter() -> SpamFilter:
    return _classifier()


def get_llm_filter() -> SpamFilter:
    return LLMSpamFilter(client_from_env())


def get_spam_filter() -> SpamFilter:
    """The filter chosen by SPAM_FILTER. The endpoints only see the SpamFilter interface."""
    name = config.spam_filter_name()
    if name == "classifier":
        return get_classifier_filter()
    if name == "llm":
        return get_llm_filter()
    return OffSpamFilter()
