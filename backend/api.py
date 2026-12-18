"""REST API for chat sessions, under /api. Each route needs a login token. See /docs."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from openai import APIConnectionError, APIStatusError
from pydantic import BaseModel, ConfigDict, Field

from backend.auth_api import current_user
from backend.chat_store import chat_store
from backend.llm import assistant
from backend.providers import registry

router = APIRouter(prefix="/api", tags=["Chat Sessions"])
# The logged-in user of a request; 401 without a valid token.
CurrentUser = Annotated[str, Depends(current_user)]


class SessionSummary(BaseModel):
    """One chat in the list."""

    # Read the fields from ChatSession rows, not only from dicts.
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    updated_at: datetime


class SessionDetail(SessionSummary):
    """One chat with its messages."""

    session_started: datetime
    messages: list[dict]


class MessageIn(BaseModel):
    """A new user message, and optionally the provider and model to answer it."""

    message: str = Field(min_length=1, max_length=8000)
    # Empty: DEFAULT_PROVIDER and that provider's default model.
    provider: str | None = None
    model: str | None = None


class ProviderOut(BaseModel):
    """A provider the chat can use."""

    name: str
    default_model: str


class ReplyOut(BaseModel):
    """The assistant's reply."""

    reply: str


@router.get("/providers", response_model=list[ProviderOut])
def list_providers(user: CurrentUser):
    """
    List the LLM providers set up in .env, and each one's default model.

    Endpoint: GET /api/providers

    Parameters:
        user (str, required): Set by FastAPI from the login token.

    Returns:
        list[ProviderOut]: [{"name", "default_model"}]
    """
    return [ProviderOut(name=name, default_model=registry.get(name).default_model) for name in registry.names()]


@router.get("/sessions", response_model=list[SessionSummary])
def list_sessions(user: CurrentUser):
    """
    List the user's chat sessions, most recently used first.

    Endpoint: GET /api/sessions

    Parameters:
        user (str, required): Set by FastAPI from the login token.

    Returns:
        list[SessionSummary]: [{"id", "title", "updated_at"}]
    """
    return chat_store.list_sessions(user)


@router.post("/sessions", response_model=SessionDetail, status_code=201)
def create_session(user: CurrentUser):
    """
    Start a new chat: creates an empty record in chat_sessions.

    Endpoint: POST /api/sessions

    Parameters:
        user (str, required): Set by FastAPI from the login token.

    Returns:
        SessionDetail: The new chat, with no messages.
    """
    return __to_detail(chat_store.create_session(user))


@router.get("/sessions/{session_id}", response_model=SessionDetail)
def get_session(session_id: str, user: CurrentUser):
    """
    Open a chat with its full history, to continue where the user left off.

    Endpoint: GET /api/sessions/{session_id}

    Parameters:
        session_id (str, required): The chat id.
        user (str, required): Set by FastAPI from the login token.

    Returns:
        SessionDetail: The chat and its messages. 404 when it does not exist or
        belongs to another user.
    """
    return __to_detail(__get_or_404(session_id, user))


@router.post("/sessions/{session_id}/messages", response_model=ReplyOut)
def send_message(session_id: str, body: MessageIn, user: CurrentUser):
    """
    Send a message in a chat. The question and the reply are saved to the chat.

    Endpoint: POST /api/sessions/{session_id}/messages

    Parameters:
        session_id (str, required): The chat id.
        body (MessageIn, required): {"message": "...", "provider": "Gemini", "model": "..."};
            provider and model are optional.
        user (str, required): Set by FastAPI from the login token.

    Returns:
        ReplyOut: {"reply": "..."}. 400 for an unknown provider, 404 for an unknown chat,
        502 or 503 when the LLM fails.
    """
    chat = __get_or_404(session_id, user)
    provider, model = __resolve_model(body.provider, body.model)
    try:
        reply = "".join(assistant.stream_reply(chat.chat_memory, body.message, provider, model))
    except APIConnectionError as error:
        raise HTTPException(503, "The LLM server cannot be reached.") from error
    except APIStatusError as error:
        raise HTTPException(502, f"The LLM server returned an error: {error.status_code}.") from error

    chat_store.add_exchange(session_id, user, body.message, reply)
    return ReplyOut(reply=reply)


def __get_or_404(session_id: str, user: str):
    """
    Load the user's chat, or stop with 404.

    Parameters:
        session_id (str, required): The chat id.
        user (str, required): The logged-in user.

    Returns:
        ChatSession: The chat.
    """
    chat = chat_store.get_session(session_id, user)
    if not chat:
        raise HTTPException(404, "Chat not found.")
    return chat


def __resolve_model(provider: str | None, model: str | None) -> tuple[str, str]:
    """
    The provider and model to use, with defaults for the empty ones; or stop with 400.

    Parameters:
        provider (str | None, required): The requested provider.
        model (str | None, required): The requested model.

    Returns:
        tuple[str, str]: (provider name, model id).
    """
    name = provider or registry.default_name()
    try:
        default = registry.get(name).default_model
    except LookupError as error:
        raise HTTPException(400, str(error)) from error

    model = model or default
    if not model:
        raise HTTPException(400, f"No model given, and {name.upper()}_MODEL is not set in .env.")
    return name, model


def __to_detail(chat) -> SessionDetail:
    """
    Convert a ChatSession row to the API shape.

    Parameters:
        chat (ChatSession, required): The chat.

    Returns:
        SessionDetail: The chat with its messages.
    """
    return SessionDetail(
        id=chat.id,
        title=chat.title,
        updated_at=chat.updated_at,
        session_started=chat.session_started,
        messages=chat.chat_memory,
    )
