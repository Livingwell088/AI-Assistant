import logging
import time

import httpx
from chromadb.errors import ChromaError
from fastapi.testclient import TestClient
from openai import APIConnectionError

from ming_house_ai import api
from ming_house_ai.api import SessionStore


class FailingAssistant:
    def __init__(self, error: Exception) -> None:
        self.error = error

    def ask(self, message: str) -> str:
        del message
        raise self.error


class SlowAssistant:
    def ask(self, message: str) -> str:
        del message
        time.sleep(0.2)
        return "late answer"


class EchoAssistant:
    def ask(self, message: str) -> str:
        return message


def client_for_error(monkeypatch, error: Exception) -> TestClient:
    store = SessionStore(
        lambda: FailingAssistant(error),
        ttl_seconds=60,
        max_sessions=10,
    )
    monkeypatch.setattr(api, "session_store", store)
    return TestClient(api.app, raise_server_exceptions=False)


def assert_safe_error(response, *, status_code: int) -> None:
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"detail", "error_id"}
    assert body["error_id"]


def test_unexpected_error_does_not_leak_response_or_logs(
    monkeypatch,
    caplog,
) -> None:
    secret = "internal-secret-error-message"
    client = client_for_error(monkeypatch, RuntimeError(secret))

    with caplog.at_level(logging.ERROR, logger=api.__name__):
        response = client.post("/chat", json={"message": "private question"})

    assert_safe_error(response, status_code=500)
    assert secret not in response.text
    assert "private question" not in response.text
    assert secret not in caplog.text
    assert "private question" not in caplog.text
    assert response.json()["error_id"] in caplog.text


def test_internal_value_error_is_not_returned_as_customer_input_error(
    monkeypatch,
) -> None:
    secret = "internal value details"
    client = client_for_error(monkeypatch, ValueError(secret))

    response = client.post("/chat", json={"message": "hello"})

    assert_safe_error(response, status_code=500)
    assert secret not in response.text


def test_chroma_failure_returns_safe_service_unavailable(monkeypatch) -> None:
    secret = "database topology details"
    client = client_for_error(monkeypatch, ChromaError(secret))

    response = client.post("/chat", json={"message": "hello"})

    assert_safe_error(response, status_code=503)
    assert secret not in response.text


def test_openai_failure_returns_safe_service_unavailable(monkeypatch) -> None:
    error = APIConnectionError(
        message="upstream network details",
        request=httpx.Request("POST", "https://example.invalid"),
    )
    client = client_for_error(monkeypatch, error)

    response = client.post("/chat", json={"message": "hello"})

    assert_safe_error(response, status_code=503)
    assert "upstream network details" not in response.text
    assert "example.invalid" not in response.text


def test_request_validation_does_not_echo_submitted_value() -> None:
    client = TestClient(api.app, raise_server_exceptions=False)
    submitted = "x" * 2_001

    response = client.post("/chat", json={"message": submitted})

    assert_safe_error(response, status_code=422)
    assert submitted not in response.text


def test_unknown_reset_has_safe_not_found_response(monkeypatch) -> None:
    monkeypatch.setattr(
        api,
        "session_store",
        SessionStore(lambda: object(), ttl_seconds=60, max_sessions=10),
    )
    client = TestClient(api.app, raise_server_exceptions=False)

    response = client.post("/chat/reset", json={"session_id": "unknown"})

    assert_safe_error(response, status_code=404)


def test_slow_chat_returns_safe_gateway_timeout(monkeypatch) -> None:
    monkeypatch.setattr(api, "REQUEST_TIMEOUT_SECONDS", 0.05)
    monkeypatch.setattr(
        api,
        "session_store",
        SessionStore(SlowAssistant, ttl_seconds=60, max_sessions=10),
    )
    client = TestClient(api.app, raise_server_exceptions=False)

    response = client.post("/chat", json={"message": "hello"})

    assert_safe_error(response, status_code=504)
    assert "late answer" not in response.text


def test_success_logging_excludes_message_and_session_id(
    monkeypatch,
    caplog,
) -> None:
    secret_message = "private customer message"
    secret_session_id = "private-session-id"
    monkeypatch.setattr(
        api,
        "session_store",
        SessionStore(EchoAssistant, ttl_seconds=60, max_sessions=10),
    )
    client = TestClient(api.app, raise_server_exceptions=False)

    with caplog.at_level(logging.INFO, logger=api.__name__):
        response = client.post(
            "/chat",
            json={
                "message": secret_message,
                "session_id": secret_session_id,
            },
        )

    assert response.status_code == 200
    assert "request_complete method=POST path=/chat status=200" in caplog.text
    assert secret_message not in caplog.text
    assert secret_session_id not in caplog.text
