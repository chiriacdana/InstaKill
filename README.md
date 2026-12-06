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

## Feed (Week 4)

`GET /feed?user_id=<int>&limit=<1..50>&strategy=for_you|chronological` returns the posts a user should see. Contract: `docs/api-contract.md`.

How the code is split:

- `app/feed/ranking.py`: the pure function `rank_feed(candidates, signals, now, weights, limit)`. It scores every candidate and keeps the best `limit` with a heap (`heapq.nsmallest`, key `(-score, post_id)`). It receives `now` as an argument, does no I/O and does not change its inputs.
- `app/db/feed_repository.py`: repository that reads users, follows and likes from SQLite (posts come from `app/db/post_repository.py`).
- `app/services/feed_service.py`: picks the candidates, builds the signals and calls `rank_feed` (or orders by time for `chronological`).
- `app/api/feed.py`: HTTP edge. It validates `user_id` / `limit` / `strategy`, returns 404 for an unknown user and formats the JSON.
- Data: the `follow` and `like` tables are created by `init_db()` in `app/db/database.py`. `scripts/seed_db.py` seeds 8 follows and 11 likes.

**Candidates:** every post except the user's own posts and the posts the user already liked. Posts of followed authors are not the only candidates; they get a higher score through the affinity signal.

**Cold start:** a user who follows nobody (in the seed: erin, user 5) still gets a feed. Affinity is 0 for every post, so the order comes only from freshness and popularity: the newest and most liked posts first.

**Signals** (each between 0 and 1):

- `freshness = 0.5 ** (age_hours / 720)`: 1.0 for a brand-new post, 0.5 after 30 days. The 30-day half-life fits the seeded data, whose posts are days or weeks apart.
- `affinity = 1.0` if the user follows the post's author, otherwise `0.0`.
- `popularity = likes of the post / likes of the most liked candidate` (0 if no candidate has likes).

**Formula and default weights:**

```text
score = 1.5 * freshness + 1.0 * affinity + 2.0 * popularity
```

Why these weights: they are the weights I tuned in the Week 4 lab (MovieLens). There the ablation showed that popularity is the most important signal (without it NDCG@10 on val dropped from 0.172 to 0.031), freshness is second (0.136 without it), and affinity alone changed little. With `(1.5, 1.0, 2.0)` the lab feed beat the default `(1, 1, 1)` and both baselines on val (0.192 vs 0.172) and on test (0.205 vs 0.196). Affinity keeps weight 1 because following an author is an explicit choice of the user. The Week 2 lab ranker was not used.

`strategy=chronological` uses the same candidates, ordered by newest `created_at` and then ascending `post_id`; it has no score. It exists so the feed can be compared with a baseline in Week 7.

**Complexity of one `GET /feed` request** (C = number of candidates, k = `limit`): reading the posts, follows and likes and building the signals is O(C), scoring every candidate is O(C), and the heap keeps only the best k, so it is O(C log k). In total one request is **O(C log k)** (sorting everything would be O(C log C)). The first thing I would precompute is the number of likes per post (popularity): today every request counts all likes with a `GROUP BY`; a stored counter per post would make that a lookup.

## Milestones (see masterplan.md for full details)

W1 Repo+API → W3 CRUD+DB → W4 Feed v0 → W7 Baseline+eval plan → W9 ML+pretrained feature → W11 Profile+optimize → W13 Feature freeze+E2E → W14 Red-team+Demo Day.

At the end of each week: a demonstrable commit/tag.
