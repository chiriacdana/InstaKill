"""HTTP edge for POST /moderation/check: both filters on one text, nothing is saved."""
import time
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, StringConstraints

from app.api.deps import get_classifier_filter, get_llm_filter
from app.moderation.spam import SpamFilter, SpamVerdict

router = APIRouter(prefix="/moderation", tags=["moderation"])


class ModerationRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ClassifierVerdict(BaseModel):
    is_spam: bool
    probability: float


class LLMVerdict(BaseModel):
    is_spam: bool
    category: str
    reason: str


class ClassifierResult(BaseModel):
    verdict: ClassifierVerdict | None
    latency_ms: float


class LLMResult(BaseModel):
    verdict: LLMVerdict | None
    latency_ms: float


class ModerationResponse(BaseModel):
    classifier: ClassifierResult
    llm: LLMResult


def _timed(spam_filter: SpamFilter, text: str) -> tuple[SpamVerdict | None, float]:
    start = time.perf_counter()
    try:
        verdict = spam_filter.check(text)
    except Exception:  # a failing filter gives a null verdict; the other one still answers
        verdict = None
    return verdict, round(1000 * (time.perf_counter() - start), 1)


@router.post("/check", response_model=ModerationResponse)
def check(body: ModerationRequest,
          classifier: SpamFilter = Depends(get_classifier_filter),
          llm: SpamFilter = Depends(get_llm_filter)) -> ModerationResponse:
    c_verdict, c_ms = _timed(classifier, body.text)
    l_verdict, l_ms = _timed(llm, body.text)
    return ModerationResponse(
        classifier=ClassifierResult(
            verdict=None if c_verdict is None or c_verdict.probability is None
            else ClassifierVerdict(is_spam=c_verdict.is_spam, probability=c_verdict.probability),
            latency_ms=c_ms),
        llm=LLMResult(
            verdict=None if l_verdict is None or l_verdict.category is None or l_verdict.reason is None
            else LLMVerdict(is_spam=l_verdict.is_spam, category=l_verdict.category, reason=l_verdict.reason),
            latency_ms=l_ms),
    )
