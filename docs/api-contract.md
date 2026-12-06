# API contracts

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

## `POST /posts` (planned in Week 2, not implemented)

Written contract for a future endpoint. It is **not implemented yet**.
The endpoint will use `prepare_new_post` from `app/services/post_service.py`.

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
  "created_at": "2026-12-06T20:00:00"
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
