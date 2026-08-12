# Leaky Bucket Rate Limiter

A small REST API backed by a single global in-memory leaky bucket rate limiter. Each user gets an independent bucket with a fixed capacity; requests add one unit, the bucket leaks at a constant rate over time, and overflow requests are rejected.

## Quick Start

### Install dependencies

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Run the API

```bash
uvicorn api.main:app --reload
```

The server starts on `http://127.0.0.1:8000`.

Optional environment variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `RATE_LIMITER_CAPACITY` | `5` | Maximum bucket size |
| `RATE_LIMITER_LEAK_RATE` | `1.0` | Units leaked per second |

### Run tests

```bash
pytest
```

## API

### Check whether a request is allowed

```http
POST /request
Content-Type: application/json

{
  "user_id": "user1",
  "timestamp": 0
}
```

`timestamp` is optional and defaults to the current Unix time (seconds, float allowed).

Response:

```json
{
  "allowed": true,
  "user_id": "user1",
  "timestamp": 0
}
```

### Get bucket state

```http
GET /users/{user_id}/bucket
```

Optional query parameter `timestamp` leaks the bucket to that time before returning state.

Response:

```json
{
  "user_id": "user1",
  "level": 1.0,
  "capacity": 5.0,
  "leak_rate": 1.0,
  "last_updated": 0
}
```

Returns `404` if the user has never made a request.

## Core Interface

The REST layer delegates to three pure functions in `rate_limiter/core.py`:

```python
create_rate_limiter(capacity, leak_rate)
allow_request(limiter, user_id, timestamp)  # -> (allowed, new_limiter)
get_bucket_state(limiter, user_id)          # -> bucket_info | None
```

## Design Decisions

**Functional core, imperative shell.** The rate limiter uses immutable dataclasses (`RateLimiter`, `Bucket`). Each `allow_request` call returns a new limiter state instead of mutating shared buckets. The FastAPI app holds one global limiter in `app.state` and replaces it after each allowed check.

**Leaky bucket semantics.** On each request, elapsed time since the user's last update is applied first (`level -= leak_rate * elapsed`, floored at 0). If adding one unit would exceed capacity, the request is rejected but the leaked level is still persisted so later requests benefit from elapsed time.

**Per-user isolation.** Buckets live in a dictionary keyed by `user_id`. Users do not share state.

**Single-process assumption.** In-memory storage is appropriate for the stated single-threaded, non-distributed scope. A production deployment would need external storage and synchronization.

**Trade-offs.** Returning fresh limiter objects on every call allocates new dicts and dataclass instances. For this exercise's scale that keeps the logic easy to test and reason about. A mutable implementation would reduce allocations but complicate unit testing and concurrent access.

## Project Layout

```
rate_limiter/     Core leaky bucket implementation
api/              FastAPI application
tests/            Unit tests for core logic and API endpoints
```
