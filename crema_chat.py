"""
CremaChat: one FastAPI app with the chat API under /api and the Gradio chat page at /chat.

Run:  uv run uvicorn crema_chat:app --reload --port 8100
"""

import logging
from contextlib import asynccontextmanager

import gradio as gr
from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from backend.api import router
from backend.database import setup_database
from frontend.crema_chat import CHAT_CSS, chat_page

# THEME = 'harsh8001/skymist'
# THEME = 'harsh8001/skymist'
THEME = 'dreamdrop-art/New_Theme'
# THEME = 'bencw/soft-no-dark-theme'
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Create the database and the chat_sessions table on start, when they do not exist.

    Parameters:
        app (FastAPI, required): The app being started.

    Returns:
        AsyncIterator[None]: FastAPI runs the app while this is suspended at yield.
    """
    setup_database()
    yield


app = FastAPI(title="CremaChat", lifespan=lifespan)
app.include_router(router)


@app.get("/", include_in_schema=False)
def home():
    """
    Send visitors to the chat page.

    Returns:
        RedirectResponse: A redirect to /chat.
    """
    return RedirectResponse("/chat")


def load_theme() -> gr.themes.ThemeClass:
    """
    The skymist theme from the Hugging Face Hub. It is downloaded on start, so when
    the Hub cannot be reached, the app starts with Gradio's Glass theme instead.

    Returns:
        gr.themes.ThemeClass: The skymist theme, or the Glass theme.
    """
    try:
        return gr.Theme.from_hub(THEME)
    except Exception as error:  # noqa: BLE001 - any download failure must not stop the app
        logger.warning("Theme %s could not be loaded (%s); using the default theme.", THEME, error)
        return gr.themes.Glass()


app = gr.mount_gradio_app(app, chat_page, path="/chat", css=CHAT_CSS, theme=load_theme())
