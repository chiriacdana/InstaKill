# InstaKill — Starter Repo

Mini social-media platform. Mandatory backend: Python + FastAPI + SQLite (default) / PostgreSQL (allowed). See the full brief and grading rubric in `masterplan.md` (course root).

What the instructor provides (this starter):

- `app/main.py` — FastAPI hello-world with `GET /health`
- `app/db/database.py` — SQLite bootstrap (creates tables on startup)
- `app/domain/models.py` — `User` / `Post` schema
- `scripts/seed_db.py` — 5-10 synthetic users/posts
- `tests/test_health.py` — test skeleton

What it does **not** provide: the feed, ranking, ML models, search. Those are the team's work, in the following weeks.

## Running it

```bash
pip install -e .
uvicorn app.main:app --reload
# other terminal:
curl localhost:8000/health

python scripts/seed_db.py
pytest
```

## Semantic search (Week 3)

`GET /search?q=<text>&limit=<1..20>` returns the posts closest in meaning to `q`. Contract: `docs/api-contract.md`.

How the code is split:

- `app/search/retrieval.py` — pure NumPy functions: cosine similarity and deterministic top-k (score descending, then `post_id` ascending). They receive vectors and return ordered results; no I/O.
- `app/search/encoder.py` — adapter that loads the pretrained `all-MiniLM-L6-v2` model (CPU) and turns text into vectors.
- `app/db/post_repository.py` — repository that reads posts from SQLite.
- `app/services/search_service.py` — `SearchIndex`: encodes all posts once and answers queries using the retrieval functions.
- `app/api/search.py` — HTTP edge: validates `q` / `limit` and formats the JSON response.

**Where the index is built:** in the `lifespan` startup hook in `app/main.py`. When the app starts it reads all posts through the repository, encodes them with the adapter, and keeps the vectors in memory (`app.state.search_index`). Run `python scripts/seed_db.py` before starting the server so there are posts to search. The first start downloads the model (~90 MB).

**How a new post would refresh it (not implemented yet):** today the index only knows the posts that existed at startup. When a `POST /posts` endpoint exists, after saving a post it would encode just that post's content with the same adapter and append its vector and id to the index (an `add(post)` method on `SearchIndex`); restarting the app also rebuilds the whole index.

## Milestones (see masterplan.md for full details)

W1 Repo+API → W3 CRUD+DB → W4 Feed v0 → W7 Baseline+eval plan → W9 ML+pretrained feature → W11 Profile+optimize → W13 Feature freeze+E2E → W14 Red-team+Demo Day.

At the end of each week: a demonstrable commit/tag.
