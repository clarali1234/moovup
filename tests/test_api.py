from fastapi.testclient import TestClient

from api.main import create_app
from rate_limiter.core import create_rate_limiter


def test_allow_request_endpoint():
    app = create_app(initial_limiter=create_rate_limiter(capacity=5, leak_rate=1.0))
    client = TestClient(app)

    response = client.post("/request", json={"user_id": "user1", "timestamp": 0})
    assert response.status_code == 200
    assert response.json() == {"allowed": True, "user_id": "user1", "timestamp": 0}


def test_bucket_state_endpoint():
    app = create_app(initial_limiter=create_rate_limiter(capacity=5, leak_rate=1.0))
    client = TestClient(app)

    client.post("/request", json={"user_id": "user1", "timestamp": 0})
    response = client.get("/users/user1/bucket")
    assert response.status_code == 200
    body = response.json()
    assert body["user_id"] == "user1"
    assert body["level"] == 1.0
    assert body["capacity"] == 5.0


def test_bucket_state_unknown_user_returns_404():
    app = create_app(initial_limiter=create_rate_limiter(capacity=5, leak_rate=1.0))
    client = TestClient(app)

    response = client.get("/users/unknown/bucket")
    assert response.status_code == 404
