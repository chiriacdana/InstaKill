# API contract: `POST /posts`

Written contract for a future endpoint. It is **not implemented yet**.
The endpoint will use `prepare_new_post` from `app/services/post_service.py`.

## Request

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

## Successful response

`201 Created`

```json
{
  "id": 42,
  "user_id": 1,
  "content": "My first InstaKill post",
  "created_at": "2026-12-06T20:00:00"
}
```

## Validation and error cases

| Status | When                                                    | Example body                                                   |
|--------|---------------------------------------------------------|----------------------------------------------------------------|
| `422`  | `user_id` or `content` is missing or has the wrong type | `{"detail": "user_id: field required"}`                        |
| `422`  | `content` is empty or only spaces                       | `{"detail": "content must not be empty"}`                      |
| `422`  | `content` is longer than 280 characters                 | `{"detail": "content must be at most 280 characters"}`         |
| `422`  | `user_id` is zero or negative                           | `{"detail": "user_id must be a positive integer"}`             |
| `404`  | No user exists with the given `user_id`                 | `{"detail": "user not found"}`                                 |
