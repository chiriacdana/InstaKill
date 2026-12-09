"""HTTP edge for POST /funnyfy: a suggestion only, nothing is saved."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, StringConstraints

from app.api.deps import get_chat_client
from app.llm.client import ChatClient, LLMUnavailableError
from app.llm.funnyfy import NoValidToolCallError, funnyfy

router = APIRouter(tags=["funnyfy"])


class FunnyfyRequest(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class FunnyfyResponse(BaseModel):
    original: str
    rewritten: str
    style: Literal["pun", "sarcasm", "absurd"]
    model: str


@router.post("/funnyfy", response_model=FunnyfyResponse)
def make_it_funnier(body: FunnyfyRequest,
                    client: ChatClient = Depends(get_chat_client)) -> FunnyfyResponse:
    try:
        proposal = funnyfy(body.text, client)
    except LLMUnavailableError:
        raise HTTPException(503, "the language model is unreachable or too slow")
    except NoValidToolCallError:
        raise HTTPException(502, "the language model did not return a valid rewrite")
    return FunnyfyResponse(original=body.text, rewritten=proposal.rewritten_text,
                           style=proposal.style, model=client.model)
