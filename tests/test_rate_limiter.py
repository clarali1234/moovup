import pytest

from rate_limiter.core import allow_request, create_rate_limiter, get_bucket_state


class TestBasicFunctionality:
    def test_first_request_allowed(self):
        limiter = create_rate_limiter(capacity=5, leak_rate=1.0)
        allowed, limiter = allow_request(limiter, "user1", timestamp=0)
        assert allowed is True
        state = get_bucket_state(limiter, "user1")
        assert state is not None
        assert state["level"] == 1.0
        assert state["last_updated"] == 0

    def test_second_request_after_one_second(self):
        limiter = create_rate_limiter(capacity=5, leak_rate=1.0)
        allowed1, limiter = allow_request(limiter, "user1", timestamp=0)
        allowed2, limiter = allow_request(limiter, "user1", timestamp=1)

        assert allowed1 is True
        assert allowed2 is True
        state = get_bucket_state(limiter, "user1")
        assert state["level"] == 1.0


class TestBurstHandling:
    def test_allows_up_to_capacity(self):
        limiter = create_rate_limiter(capacity=5, leak_rate=1.0)
        for _ in range(5):
            allowed, limiter = allow_request(limiter, "user1", timestamp=0)
            assert allowed is True

        state = get_bucket_state(limiter, "user1")
        assert state["level"] == 5.0

    def test_rejects_overflow(self):
        limiter = create_rate_limiter(capacity=5, leak_rate=1.0)
        for _ in range(5):
            _, limiter = allow_request(limiter, "user1", timestamp=0)

        allowed, limiter = allow_request(limiter, "user1", timestamp=0)
        assert allowed is False
        state = get_bucket_state(limiter, "user1")
        assert state["level"] == 5.0


class TestTimeBasedLeaking:
    def test_bucket_drains_over_time(self):
        limiter = create_rate_limiter(capacity=5, leak_rate=1.0)
        for _ in range(5):
            allowed, limiter = allow_request(limiter, "user1", timestamp=0)
            assert allowed is True

        allowed, limiter = allow_request(limiter, "user1", timestamp=5)
        assert allowed is True
        state = get_bucket_state(limiter, "user1")
        assert state["level"] == 1.0

    def test_partial_leak_allows_more_requests(self):
        limiter = create_rate_limiter(capacity=5, leak_rate=1.0)
        for _ in range(5):
            allowed, limiter = allow_request(limiter, "user1", timestamp=0)
            assert allowed is True

        allowed, limiter = allow_request(limiter, "user1", timestamp=2)
        assert allowed is True
        state = get_bucket_state(limiter, "user1")
        assert state["level"] == 4.0  # leaked to 3, then +1 for allowed request


class TestMultipleUsers:
    def test_independent_buckets(self):
        limiter = create_rate_limiter(capacity=5, leak_rate=1.0)
        for _ in range(5):
            allowed, limiter = allow_request(limiter, "user1", timestamp=0)
            assert allowed is True

        allowed_user1, limiter = allow_request(limiter, "user1", timestamp=0)
        allowed_user2, limiter = allow_request(limiter, "user2", timestamp=0)

        assert allowed_user1 is False
        assert allowed_user2 is True
        assert get_bucket_state(limiter, "user1")["level"] == 5.0
        assert get_bucket_state(limiter, "user2")["level"] == 1.0


class TestUnknownUser:
    def test_get_bucket_state_returns_none(self):
        limiter = create_rate_limiter(capacity=5, leak_rate=1.0)
        assert get_bucket_state(limiter, "unknown") is None


class TestRejectedRequestUpdatesLeak:
    def test_rejected_request_still_applies_leak(self):
        limiter = create_rate_limiter(capacity=5, leak_rate=1.0)
        for _ in range(5):
            allowed, limiter = allow_request(limiter, "user1", timestamp=0)
            assert allowed is True

        allowed, limiter = allow_request(limiter, "user1", timestamp=0.5)
        assert allowed is False
        state = get_bucket_state(limiter, "user1")
        assert state["level"] == 4.5  # leaked 0.5 units, request not added


class TestCreateRateLimiter:
    def test_rejects_invalid_capacity(self):
        with pytest.raises(ValueError):
            create_rate_limiter(capacity=0, leak_rate=1.0)

    def test_rejects_invalid_leak_rate(self):
        with pytest.raises(ValueError):
            create_rate_limiter(capacity=5, leak_rate=0)
