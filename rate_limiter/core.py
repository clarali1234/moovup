from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Bucket:
    level: float
    last_updated: float


@dataclass(frozen=True)
class RateLimiter:
    capacity: float
    leak_rate: float
    buckets: dict[str, Bucket]


def create_rate_limiter(capacity: float, leak_rate: float) -> RateLimiter:
    if capacity <= 0:
        raise ValueError("capacity must be positive")
    if leak_rate <= 0:
        raise ValueError("leak_rate must be positive")

    return RateLimiter(capacity=capacity, leak_rate=leak_rate, buckets={})


def _leak_bucket(bucket: Bucket, timestamp: float, leak_rate: float) -> Bucket:
    elapsed = timestamp - bucket.last_updated
    if elapsed <= 0:
        return bucket

    leaked_level = max(0.0, bucket.level - leak_rate * elapsed)
    return Bucket(level=leaked_level, last_updated=timestamp)


def allow_request(
    limiter: RateLimiter, user_id: str, timestamp: float
) -> tuple[bool, RateLimiter]:
    if user_id in limiter.buckets:
        bucket = _leak_bucket(limiter.buckets[user_id], timestamp, limiter.leak_rate)
    else:
        bucket = Bucket(level=0.0, last_updated=timestamp)

    if bucket.level + 1.0 > limiter.capacity:
        new_buckets = dict(limiter.buckets)
        new_buckets[user_id] = bucket
        return False, RateLimiter(limiter.capacity, limiter.leak_rate, new_buckets)

    new_bucket = Bucket(level=bucket.level + 1.0, last_updated=timestamp)
    new_buckets = dict(limiter.buckets)
    new_buckets[user_id] = new_bucket
    return True, RateLimiter(limiter.capacity, limiter.leak_rate, new_buckets)


def get_bucket_state(
    limiter: RateLimiter, user_id: str, timestamp: float | None = None
) -> dict[str, Any] | None:
    bucket = limiter.buckets.get(user_id)
    if bucket is None:
        return None

    if timestamp is not None:
        bucket = _leak_bucket(bucket, timestamp, limiter.leak_rate)

    return {
        "user_id": user_id,
        "level": bucket.level,
        "capacity": limiter.capacity,
        "leak_rate": limiter.leak_rate,
        "last_updated": bucket.last_updated,
    }
