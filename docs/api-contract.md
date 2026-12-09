# API contracts

## `GET /feed` (implemented in Week 4, `learned` added in Week 5)

The personal feed of a user. Implemented in `app/api/feed.py`; it uses
`app/services/feed_service.py` and the pure ranking function in `app/feed/ranking.py`.

### Request

```text
GET /feed?user_id=<int>&limit=<1..50>&strategy=for_you|chronological|learned
```

| Parameter  | Type    | Rules                                                              |
|------------|---------|--------------------------------------------------------------------|
| `user_id`  | integer | Required. Must belong to an existing user.                         |
| `limit`    | integer | Optional, default `20`. Between `1` and `50` (inclusive).          |
| `strategy` | string  | Optional, default `for_you`. One of `for_you`, `chronological`, `learned`. |

Example: `GET /feed?user_id=1&limit=2`

### Successful response

`200 OK`

```json
{
  "user_id": 1,
  "strategy": "for_you",
  "posts": [
    {
      "post_id": 6,
      "user_id": 5,
      "content": "red-team week is going to be brutal, good luck everyone",
      "created_at": "2026-09-27T16:36:37",
      "score": 2.29
    },
    {
      "post_id": 9,
      "user_id": 2,
      "content": "just shipped a cosine similarity search, feels great",
      "created_at": "2026-10-26T17:30:38",
      "score": 1.58
    }
  ]
}
```

- `posts` has at most `limit` items (fewer if there are fewer candidates).
- Candidates: all posts except the user's own posts and the posts the user already liked.
- `for_you`: every post has a `score = 1.5 * freshness + 1.0 * affinity + 2.0 * popularity`
  (see README, "Feed"). Posts are ordered by `score` descending; equal scores by `post_id` ascending.
- `chronological`: posts have no `score`. They are ordered by `created_at` (newest first); equal
  times by `post_id` ascending.
- A user who follows nobody still gets a feed (ordered by freshness and popularity only).
- `learned`: every post has a `score` between 0 and 1, the probability of a like predicted by the
  Week 5 network (`models/like_model.npz`) from six signals (see README, "strategy=learned").
  Ordered by `score` descending; equal scores by `post_id` ascending.

### Validation and error cases

| Status | When                                            | Example body (`detail` shortened)                                    |
|--------|-------------------------------------------------|----------------------------------------------------------------------|
| `404`  | No user exists with the given `user_id`         | `{"detail": "user not found"}`                                       |
| `422`  | `user_id` is missing or not a number            | `{"detail": [{"loc": ["query", "user_id"], "msg": "Field required"}]}` |
| `422`  | `limit` is below 1, above 50 or not a number    | `{"detail": [{"loc": ["query", "limit"], "msg": "Input should be less than or equal to 50"}]}` |
| `422`  | `strategy` is not `for_you`, `chronological` or `learned` | `{"detail": [{"loc": ["query", "strategy"], "msg": "Input should be 'for_you', 'chronological' or 'learned'"}]}` |
| `503`  | `strategy=learned` but `models/like_model.npz` was missing at startup | `{"detail": "learned model not available"}` |

---

## `GET /search` (implemented in Week 3)

Semantic search over the posts stored in the database. Implemented in
`app/api/search.py`; it uses the in-memory index from
`app/services/search_service.py`.

### Request

```text
GET /search?q=<non-empty query>&limit=<1..20>
```

| Parameter | Type    | Rules                                                              |
|-----------|---------|--------------------------------------------------------------------|
| `q`       | string  | Required. Must not be empty or only spaces.                        |
| `limit`   | integer | Optional, default `5`. Between `1` and `20` (inclusive).           |

Example: `GET /search?q=cosine%20search&limit=3`

### Successful response

`200 OK`

```json
{
  "query": "cosine search",
  "results": [
    {
      "post_id": 3,
      "user_id": 2,
      "content": "just shipped a cosine similarity search, feels great",
      "score": 0.67
    }
  ]
}
```

- `results` has at most `limit` items (fewer if there are fewer posts).
- `score` is the cosine similarity between the query and the post embedding (between -1 and 1).
- Results are ordered by `score` descending; equal scores are ordered by `post_id` ascending.

### Validation and error cases

| Status | When                                     | Example body (`detail` shortened)                                   |
|--------|------------------------------------------|---------------------------------------------------------------------|
| `422`  | `q` is missing                           | `{"detail": [{"loc": ["query", "q"], "msg": "Field required"}]}`    |
| `422`  | `q` is empty (`q=`)                      | `{"detail": [{"loc": ["query", "q"], "msg": "String should have at least 1 character"}]}` |
| `422`  | `q` contains only spaces                 | `{"detail": "q must not be empty"}`                                 |
| `422`  | `limit` is below 1, above 20 or not a number | `{"detail": [{"loc": ["query", "limit"], "msg": "Input should be less than or equal to 20"}]}` |

---

## `POST /posts` (planned in Week 2, implemented in Week 5)

Implemented in `app/api/posts.py`; it uses `prepare_new_post` and `create_post` from
`app/services/post_service.py`.

### Request

`POST /posts` with a JSON body:

```json
{
  "user_id": 1,
  "content": "My first InstaKill post"
}
```

| Field     | Type    | Rules                                                     |
|-----------|---------|-----------------------------------------------------------|
| `user_id` | integer | Required. Positive. Must belong to an existing user.     |
| `content` | string  | Required. Not empty after trimming spaces. Max 280 chars. |

### Successful response

`201 Created`

```json
{
  "id": 42,
  "user_id": 1,
  "content": "My first InstaKill post",
  "genres": [],
  "created_at": "2026-12-06T20:00:00",
  "spam_status": "ok"
}
```

### Validation and error cases

| Status | When                                                    | Example body                                                   |
|--------|---------------------------------------------------------|----------------------------------------------------------------|
| `422`  | `user_id` or `content` is missing or has the wrong type | `{"detail": "user_id: field required"}`                        |
| `422`  | `content` is empty or only spaces                       | `{"detail": "content must not be empty"}`                      |
| `422`  | `content` is longer than 280 characters                 | `{"detail": "content must be at most 280 characters"}`         |
| `422`  | `user_id` is zero or negative                           | `{"detail": "user_id must be a positive integer"}`             |
| `404`  | No user exists with the given `user_id`                 | `{"detail": "user not found"}`                                 |

---

## CRUD endpoints (implemented in Week 5)

Implemented in `app/api/users.py`, `app/api/posts.py` and `app/api/social.py`. Bodies are JSON.
A user is returned as `{"id", "username", "created_at"}`, a post as
`{"id", "user_id", "content", "genres", "created_at", "spam_status"}`.

### Users

| Request | Success | Errors |
|---|---|---|
| `POST /users` `{"username": "ana"}` | `201` the new user | `422` empty username or longer than 30 characters; `409` username already taken |
| `GET /users/{id}` | `200` the user | `404` user not found |
| `GET /users?limit=<1..100>&offset=<0..>` | `200` list ordered by `id` (default `limit` 20, `offset` 0) | `422` bad `limit`/`offset` |
| `PATCH /users/{id}` `{"username": "ana_m"}` | `200` the changed user | `404`, `409`, `422` as above |
| `DELETE /users/{id}` | `204`; also deletes the user's posts, follows and likes | `404` user not found |

### Posts

| Request | Success | Errors |
|---|---|---|
| `POST /posts` `{"user_id": 1, "content": "..."}` | `201` the new post (see the contract above) | see the table above |
| `GET /posts/{id}` | `200` the post | `404` post not found |
| `GET /posts?limit=<1..100>&offset=<0..>&user_id=<int>` | `200` list ordered by `id`; `user_id` keeps only that author's posts | `422` bad `limit`/`offset` |
| `PATCH /posts/{id}` `{"content": "..."}` | `200` the changed post (same content rules as `POST`) | `404` post not found; `422` empty or longer than 280 characters |
| `DELETE /posts/{id}` | `204`; also deletes the post's likes | `404` post not found |

### Follows

| Request | Success | Errors |
|---|---|---|
| `POST /follows` `{"follower_id": 1, "followee_id": 2}` | `201` `{"follower_id": 1, "followee_id": 2}`; `200` if it already existed | `404` user not found; `422` a user following themselves |
| `DELETE /follows/{follower_id}/{followee_id}` | `204` | `404` follow not found |
| `GET /users/{id}/following` | `200` list of `{"id", "username", "followed_at"}` ordered by `id` | `404` user not found |
| `GET /users/{id}/followers` | `200` same shape | `404` user not found |

### Likes

| Request | Success | Errors |
|---|---|---|
| `POST /likes` `{"user_id": 1, "post_id": 5}` | `201` `{"user_id", "post_id", "created_at"}`; `200` with the first like's `created_at` if it already existed | `404` user or post not found |
| `DELETE /likes/{user_id}/{post_id}` | `204` | `404` like not found |

---

## `spam_status` (Week 9)

Every post has a `spam_status`: `ok`, `spam` or `unchecked`.

- `POST /posts` and a `PATCH /posts/{id}` that changes the content run the active spam filter
  (`SPAM_FILTER`, see README) on the content and store the result. A spam post is **flagged, never
  rejected**: it is still created (`201`) or changed (`200`).
- `unchecked`: the filter failed (server down, model missing, invalid answer), `SPAM_FILTER=off`, or the
  post was seeded (the seeders never call a model).
- `GET /feed` and `GET /search` are unchanged.

---

## `POST /funnyfy` (Week 9)

Asks the local LLM for a funnier version of a text. It returns a **suggestion** and saves nothing.
Implemented in `app/api/funnyfy.py` and `app/llm/funnyfy.py`. The model must answer through the tool
`propose_rewrite(rewritten_text, style)`, whose parameters are generated from the Pydantic model
`ProposeRewrite` (`rewritten_text` 1..500 characters, `style` one of `pun`, `sarcasm`, `absurd`).

Request:

```json
{"text": "My code worked on the first try"}
```

`text`: required, 1..500 characters after trimming spaces.

`200 OK`:

```json
{
  "original": "My code worked on the first try",
  "rewritten": "My code worked on the first try. I have called an exorcist.",
  "style": "absurd",
  "model": "google/gemma-4-e2b"
}
```

| Status | When | Body |
|---|---|---|
| `422` | `text` missing, empty or longer than 500 characters | FastAPI validation error |
| `503` | the LLM server is unreachable, answers with an error, or is slower than `LLM_TIMEOUT_SECONDS` | `{"detail": "the language model is unreachable or too slow"}` |
| `502` | after one retry there is still no valid `propose_rewrite` call (plain text, another tool, invalid arguments) | `{"detail": "the language model did not return a valid rewrite"}` |

No response contains a stack trace.

---

## `POST /moderation/check` (Week 9)

Runs **both** spam filters on a text and returns each verdict with its latency. Saves nothing.
Implemented in `app/api/moderation.py`.

Request: `{"text": "..."}`, `text` 1..500 characters after trimming spaces (`422` otherwise).

`200 OK`:

```json
{
  "classifier": {"verdict": {"is_spam": true, "probability": 0.98}, "latency_ms": 41.2},
  "llm": {"verdict": {"is_spam": true, "category": "scam", "reason": "Asks for money."}, "latency_ms": 2310.5}
}
```

- `classifier` is `mshenoda/roberta-spam`, `llm` is the structured-output request from the Week 9 lab.
- `category` is one of `none`, `scam`, `promotion`, `engagement_bait`.
- A filter that fails returns `"verdict": null` (its `latency_ms` is still reported); the other one still answers.
