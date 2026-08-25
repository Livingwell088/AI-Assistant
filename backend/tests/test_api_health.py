from fastapi.testclient import TestClient

from ming_house_ai.api import app


def test_health_supports_get_and_head() -> None:
    client = TestClient(app)

    get_response = client.get("/health")
    head_response = client.head("/health")

    assert get_response.status_code == 200
    assert get_response.json() == {"status": "ok"}
    assert head_response.status_code == 200
    assert head_response.content == b""
