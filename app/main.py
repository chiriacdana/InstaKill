from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.feed import router as feed_router
from app.api.funnyfy import router as funnyfy_router
from app.api.moderation import router as moderation_router
from app.api.posts import router as posts_router
from app.api.search import router as search_router
from app.api.social import router as social_router
from app.api.users import router as users_router
from app.db.database import init_db
from app.db.post_repository import list_posts
from app.feed.learned import load_model
from app.search.encoder import SentenceTransformerEncoder
from app.services.search_service import SearchIndex


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    # Build the in-memory search index once, at startup, from the seeded posts.
    app.state.search_index = SearchIndex(list_posts(), SentenceTransformerEncoder())
    # Load the Week 5 model once. If models/like_model.npz is missing, only strategy=learned fails (503).
    app.state.like_model = load_model()
    yield


app = FastAPI(title="InstaKill", lifespan=lifespan)
app.include_router(search_router)
app.include_router(feed_router)
app.include_router(users_router)
app.include_router(posts_router)
app.include_router(social_router)
app.include_router(funnyfy_router)
app.include_router(moderation_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
