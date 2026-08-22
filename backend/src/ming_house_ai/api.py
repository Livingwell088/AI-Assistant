import os
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from threading import Lock
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .assistant import MingHouseAssistant
from .client import create_client

from fastapi.middleware.cors import CORSMiddleware


app = FastAPI(
    title="Ming House AI Assistant API",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    # version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5174",
        "http://127.0.0.1:5174",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    """Incoming chat message"""

    message: str = Field(
        min_length=1,
        max_length=2_000,
    )

    session_id: str | None = Field(default=None, max_length=64)


class ChatResponse(BaseModel):
    """Outgoing chat message (Assistant's response)"""

    session_id: str
    answer: str


class ResetRequest(BaseModel):
    """Request to reset the conversation"""

    session_id: str = Field(min_length=1, max_length=64)


def positive_int_setting(name: str, default: int) -> int:
    """Read a positive integer setting or fail during application startup."""

    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as error:
        raise ValueError(f"{name} must be a positive integer") from error

    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")

    return value


@dataclass
class ChatSession:
    assistant: Any
    last_accessed: float
    lock: Lock = field(default_factory=Lock)
    active_requests: int = 0


class SessionCapacityError(RuntimeError):
    """Raised when every stored session is currently active."""


class SessionStore:
    """Thread-safe, bounded storage for process-local chat sessions."""

    def __init__(
        self,
        assistant_factory: Callable[[], Any],
        *,
        ttl_seconds: float,
        max_sessions: int,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if ttl_seconds <= 0 or max_sessions <= 0:
            raise ValueError("Session TTL and capacity must be positive")

        self._assistant_factory = assistant_factory
        self._ttl_seconds = ttl_seconds
        self._max_sessions = max_sessions
        self._clock = clock
        self._sessions: dict[str, ChatSession] = {}
        self._lock = Lock()

    def _remove_expired(self, now: float) -> None:
        expired_ids = [
            session_id
            for session_id, session in self._sessions.items()
            if (
                session.active_requests == 0
                and now - session.last_accessed >= self._ttl_seconds
            )
        ]
        for session_id in expired_ids:
            del self._sessions[session_id]

    def _make_room(self) -> None:
        if len(self._sessions) < self._max_sessions:
            return

        inactive_sessions = [
            (session_id, session)
            for session_id, session in self._sessions.items()
            if session.active_requests == 0
        ]
        if not inactive_sessions:
            raise SessionCapacityError("All chat sessions are currently active")

        oldest_id, _ = min(
            inactive_sessions,
            key=lambda item: item[1].last_accessed,
        )
        del self._sessions[oldest_id]

    @contextmanager
    def use(
        self,
        session_id: str | None,
        *,
        create: bool,
    ) -> Iterator[tuple[str, Any]]:
        """Lock and yield one session without blocking unrelated sessions."""

        now = self._clock()
        with self._lock:
            self._remove_expired(now)
            session = self._sessions.get(session_id) if session_id else None

            if session is None:
                if not create:
                    raise KeyError(session_id)

                self._make_room()
                session_id = str(uuid4())
                session = ChatSession(
                    assistant=self._assistant_factory(),
                    last_accessed=now,
                )
                self._sessions[session_id] = session

            session.active_requests += 1

        try:
            with session.lock:
                yield session_id, session.assistant
        finally:
            with self._lock:
                session.active_requests -= 1
                session.last_accessed = self._clock()

    def __len__(self) -> int:
        with self._lock:
            return len(self._sessions)


client = create_client()

session_store = SessionStore(
    lambda: MingHouseAssistant(client),
    ttl_seconds=positive_int_setting("SESSION_TTL_MINUTES", 60) * 60,
    max_sessions=positive_int_setting("MAX_SESSIONS", 1_000),
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {
        "status": "ok"
    }


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """Send a message to the Ming House AI Assistant"""

    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    try:
        with session_store.use(request.session_id, create=True) as (
            session_id,
            assistant,
        ):
            answer = assistant.ask(message)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        ) from error

    except SessionCapacityError as error:
        raise HTTPException(
            status_code=503,
            detail="The assistant is currently at capacity. Please try again."
        ) from error
    
    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail="The assistant could not process the message."
        ) from error

    return ChatResponse(
        session_id=session_id,
        answer=answer
    )


@app.post("/chat/reset")
def reset_chat(request: ResetRequest) -> dict[str, str]:
    """Reset one conversation session"""

    try:
        with session_store.use(request.session_id, create=False) as (
            _,
            assistant,
        ):
            assistant.clear_history()
    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="Session not found."
        )

    return {
        "session_id": request.session_id,
        "status": "reset"
    }


