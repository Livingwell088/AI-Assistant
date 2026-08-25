import os
import asyncio
import logging
import time
import traceback
from collections.abc import Callable, Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from threading import Lock
from typing import Any
from uuid import uuid4

from chromadb.errors import ChromaError
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from openai import OpenAIError
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from .assistant import MingHouseAssistant
from .client import create_client

from fastapi.middleware.cors import CORSMiddleware


logger = logging.getLogger(__name__)

LOCAL_CORS_ORIGINS = (
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def cors_origins() -> list[str]:
    """Return explicit browser origins allowed to call the API."""

    configured = os.getenv("CORS_ORIGINS")
    if configured is None:
        return list(LOCAL_CORS_ORIGINS)

    origins = [origin.strip().rstrip("/") for origin in configured.split(",")]
    origins = [origin for origin in origins if origin]
    if not origins:
        raise ValueError("CORS_ORIGINS must contain at least one origin")
    if "*" in origins:
        raise ValueError("CORS_ORIGINS must not use a wildcard")
    return origins


def configure_logging() -> str:
    """Configure privacy-safe process logging to stdout/stderr."""

    level_name = os.getenv("LOG_LEVEL", "INFO").upper()
    if level_name not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ValueError("LOG_LEVEL must be a valid Python logging level")

    logging.basicConfig(
        level=getattr(logging, level_name),
        format="%(asctime)s level=%(levelname)s logger=%(name)s %(message)s",
    )
    logger.setLevel(getattr(logging, level_name))
    return level_name


LOG_LEVEL = configure_logging()


@asynccontextmanager
async def lifespan(application: FastAPI):
    del application
    logger.info("application_start worker_mode=single log_level=%s", LOG_LEVEL)
    try:
        yield
    finally:
        logger.info("application_stop")


app = FastAPI(
    title="Ming House AI Assistant API",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
    # version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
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


def request_timeout_setting() -> float:
    """Read an API deadline capped at thirty seconds."""

    raw_value = os.getenv("REQUEST_TIMEOUT_SECONDS", "30")
    try:
        value = float(raw_value)
    except ValueError as error:
        raise ValueError(
            "REQUEST_TIMEOUT_SECONDS must be between 0 and 30"
        ) from error

    if not 0 < value <= 30:
        raise ValueError("REQUEST_TIMEOUT_SECONDS must be between 0 and 30")

    return value


@dataclass
class ChatSession:
    assistant: Any
    last_accessed: float
    lock: Lock = field(default_factory=Lock)
    active_requests: int = 0


class SessionCapacityError(RuntimeError):
    """Raised when every stored session is currently active."""


class RequestDeadlineExceeded(RuntimeError):
    """Raised when an API operation exceeds its customer-facing deadline."""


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
        if expired_ids:
            logger.info(
                "sessions_expired count=%d active_sessions=%d",
                len(expired_ids),
                len(self._sessions),
            )

    def _make_room(self) -> None:
        if len(self._sessions) < self._max_sessions:
            return

        inactive_sessions = [
            (session_id, session)
            for session_id, session in self._sessions.items()
            if session.active_requests == 0
        ]
        if not inactive_sessions:
            logger.warning(
                "session_capacity_rejected active_sessions=%d",
                len(self._sessions),
            )
            raise SessionCapacityError("All chat sessions are currently active")

        oldest_id, _ = min(
            inactive_sessions,
            key=lambda item: item[1].last_accessed,
        )
        del self._sessions[oldest_id]
        logger.info(
            "session_evicted reason=capacity active_sessions=%d",
            len(self._sessions),
        )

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
                logger.info(
                    "session_created active_sessions=%d",
                    len(self._sessions),
                )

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
REQUEST_TIMEOUT_SECONDS = request_timeout_setting()


def error_response(
    status_code: int,
    detail: str,
    *,
    error_id: str | None = None,
) -> JSONResponse:
    """Return a customer-safe error with an opaque support identifier."""

    return JSONResponse(
        status_code=status_code,
        content={"detail": detail, "error_id": error_id or str(uuid4())},
    )


def log_unexpected_error(
    request: Request,
    error: Exception,
    error_id: str,
) -> None:
    """Log trace locations without request data or raw exception messages."""

    frames = " | ".join(
        f"{frame.filename}:{frame.lineno} in {frame.name}"
        for frame in traceback.extract_tb(error.__traceback__)
    )
    logger.error(
        "Unhandled backend error error_id=%s method=%s path=%s "
        "exception_type=%s traceback=%s",
        error_id,
        request.method,
        request.url.path,
        type(error).__name__,
        frames,
    )


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(
    request: Request,
    error: RequestValidationError,
) -> JSONResponse:
    del request, error
    return error_response(422, "Invalid request.")


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    error: StarletteHTTPException,
) -> JSONResponse:
    del request
    safe_details = {
        400: "Invalid request.",
        404: "Session not found.",
        503: "The assistant is temporarily unavailable. Please try again.",
    }
    detail = safe_details.get(error.status_code, "The request could not be completed.")
    return error_response(error.status_code, detail)


@app.exception_handler(SessionCapacityError)
async def session_capacity_exception_handler(
    request: Request,
    error: SessionCapacityError,
) -> JSONResponse:
    del request, error
    return error_response(
        503,
        "The assistant is currently at capacity. Please try again.",
    )


@app.exception_handler(RequestDeadlineExceeded)
async def request_deadline_exception_handler(
    request: Request,
    error: RequestDeadlineExceeded,
) -> JSONResponse:
    del error
    error_id = str(uuid4())
    logger.warning(
        "request_timeout error_id=%s method=%s path=%s timeout_seconds=%s",
        error_id,
        request.method,
        request.url.path,
        REQUEST_TIMEOUT_SECONDS,
    )
    return error_response(
        504,
        "The assistant took too long to respond. Please try again.",
        error_id=error_id,
    )


@app.exception_handler(OpenAIError)
@app.exception_handler(ChromaError)
async def dependency_exception_handler(
    request: Request,
    error: Exception,
) -> JSONResponse:
    error_id = str(uuid4())
    logger.warning(
        "Backend dependency unavailable error_id=%s method=%s path=%s "
        "exception_type=%s",
        error_id,
        request.method,
        request.url.path,
        type(error).__name__,
    )
    return JSONResponse(
        status_code=503,
        content={
            "detail": "The assistant is temporarily unavailable. Please try again.",
            "error_id": error_id,
        },
    )


@app.exception_handler(Exception)
async def unexpected_exception_handler(
    request: Request,
    error: Exception,
) -> JSONResponse:
    error_id = str(uuid4())
    log_unexpected_error(request, error, error_id)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "The assistant could not process the request.",
            "error_id": error_id,
        },
    )


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Log request metadata and duration without bodies or identifiers."""

    started_at = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = round((time.perf_counter() - started_at) * 1_000)
        logger.error(
            "request_failed method=%s path=%s duration_ms=%d",
            request.method,
            request.url.path,
            duration_ms,
        )
        raise

    duration_ms = round((time.perf_counter() - started_at) * 1_000)
    logger.info(
        "request_complete method=%s path=%s status=%d duration_ms=%d",
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


@app.api_route("/health", methods=["GET", "HEAD"])
def health_check() -> dict[str, str]:
    return {
        "status": "ok"
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    """Send a message to the Ming House AI Assistant"""

    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    def process_chat() -> tuple[str, str]:
        with session_store.use(request.session_id, create=True) as (
            session_id,
            assistant,
        ):
            return session_id, assistant.ask(message)

    try:
        session_id, answer = await asyncio.wait_for(
            asyncio.to_thread(process_chat),
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except TimeoutError as error:
        raise RequestDeadlineExceeded from error

    return ChatResponse(
        session_id=session_id,
        answer=answer
    )


@app.post("/chat/reset")
async def reset_chat(request: ResetRequest) -> dict[str, str]:
    """Reset one conversation session"""

    def process_reset() -> None:
        with session_store.use(request.session_id, create=False) as (
            _,
            assistant,
        ):
            assistant.clear_history()

    try:
        await asyncio.wait_for(
            asyncio.to_thread(process_reset),
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except TimeoutError as error:
        raise RequestDeadlineExceeded from error
    except KeyError:
        raise HTTPException(
            status_code=404,
            detail="Session not found."
        )

    logger.info("session_reset")

    return {
        "session_id": request.session_id,
        "status": "reset"
    }


