from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.feed import router as feed_router
from app.api.search import router as search_router
from app.db.database import init_db
from app.db.post_repository import list_posts
from app.search.encoder import SentenceTransformerEncoder
from app.services.search_service import SearchIndex


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # Build the in-memory search index once, at startup, from the seeded posts.
    app.state.search_index = SearchIndex(list_posts(), SentenceTransformerEncoder())
    yield


app = FastAPI(title="InstaKill", lifespan=lifespan)
app.include_router(search_router)
app.include_router(feed_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
