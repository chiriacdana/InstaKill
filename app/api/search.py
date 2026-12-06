"""HTTP edge for search: parses query parameters and formats the response."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

router = APIRouter()

MAX_LIMIT = 20


class SearchResultOut(BaseModel):
    post_id: int
    user_id: int
    content: str
    score: float


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResultOut]


@router.get("/search", response_model=SearchResponse)
def search(
    request: Request,
    q: Annotated[str, Query(min_length=1, description="Non-empty search text")],
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = 5,
) -> SearchResponse:
    if not q.strip():
        raise HTTPException(status_code=422, detail="q must not be empty")
    index = request.app.state.search_index
    hits = index.search(q, limit)
    return SearchResponse(
        query=q,
        results=[
            SearchResultOut(
                post_id=hit.post_id,
                user_id=hit.user_id,
                content=hit.content,
                score=hit.score,
            )
            for hit in hits
        ],
    )
