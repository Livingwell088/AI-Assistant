from threading import Lock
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

    session_id: str | None = None


class ChatResponse(BaseModel):
    """Outgoing chat message (Assistant's response)"""

    session_id: str
    answer: str


class ResetRequest(BaseModel):
    """Request to reset the conversation"""

    session_id: str


client = create_client()

sessions: dict[str, MingHouseAssistant] = {}
sessions_lock = Lock()

def get_or_create_assistant(
        session_id: str | None
) -> tuple[str, MingHouseAssistant]:
    """Return the assistant for the given session_id"""

    resolved_session_id = session_id or str(uuid4())

    with sessions_lock:
        assistant = sessions.get(resolved_session_id)

        if assistant is None:
            assistant = MingHouseAssistant(client)
            sessions[resolved_session_id] = assistant

    return resolved_session_id, assistant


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

    session_id, assistant = get_or_create_assistant(request.session_id)

    try:
        answer = assistant.ask(message)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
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

    with sessions_lock:
        assistant = sessions.get(request.session_id)

    if assistant is None:
        raise HTTPException(
            status_code=404,
            detail="Session not found."
        )

    assistant.clear_history()

    return {
        "session_id": request.session_id,
        "status": "reset"
    }


