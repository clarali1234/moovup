from __future__ import annotations

import os
import time
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from rate_limiter.core import RateLimiter, allow_request, create_rate_limiter, get_bucket_state

DEFAULT_CAPACITY = 5.0
DEFAULT_LEAK_RATE = 1.0


class AllowRequestBody(BaseModel):
    user_id: str = Field(min_length=1)
    timestamp: float | None = None


class AllowResponse(BaseModel):
    allowed: bool
    user_id: str
    timestamp: float


def _load_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    return float(raw)


def create_app(
    *,
    capacity: float | None = None,
    leak_rate: float | None = None,
    initial_limiter: RateLimiter | None = None,
) -> FastAPI:
    app = FastAPI(title="Leaky Bucket Rate Limiter")
    app.state.limiter = initial_limiter or create_rate_limiter(
        capacity=capacity if capacity is not None else _load_float("RATE_LIMITER_CAPACITY", DEFAULT_CAPACITY),
        leak_rate=leak_rate if leak_rate is not None else _load_float("RATE_LIMITER_LEAK_RATE", DEFAULT_LEAK_RATE),
    )

    @app.post("/request", response_model=AllowResponse)
    def check_request(body: AllowRequestBody) -> AllowResponse:
        timestamp = body.timestamp if body.timestamp is not None else time.time()
        allowed, app.state.limiter = allow_request(app.state.limiter, body.user_id, timestamp)
        return AllowResponse(allowed=allowed, user_id=body.user_id, timestamp=timestamp)

    @app.get("/users/{user_id}/bucket")
    def bucket_state(
        user_id: str,
        timestamp: Annotated[float | None, Query(description="Optional time to leak bucket state to")] = None,
    ) -> dict:
        state = get_bucket_state(app.state.limiter, user_id, timestamp)
        if state is None:
            raise HTTPException(status_code=404, detail="User bucket not found")

        return state

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
