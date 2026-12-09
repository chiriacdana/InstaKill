"""Settings read from environment variables (documented in README, "Configuration")."""
import os

DEFAULT_LLM_URL = "http://localhost:1234/v1/chat/completions"
DEFAULT_LLM_MODEL = "google/gemma-4-e2b"
SPAM_FILTERS = ("classifier", "llm", "off")


def llm_url() -> str:
    return os.environ.get("LLM_URL", DEFAULT_LLM_URL)


def llm_model() -> str:
    return os.environ.get("LLM_MODEL", DEFAULT_LLM_MODEL)


def llm_timeout_seconds() -> float:
    return float(os.environ.get("LLM_TIMEOUT_SECONDS", "30"))


def spam_filter_name() -> str:
    name = os.environ.get("SPAM_FILTER", "classifier")
    if name not in SPAM_FILTERS:
        raise ValueError(f"SPAM_FILTER must be one of {SPAM_FILTERS}, not {name!r}")
    return name
