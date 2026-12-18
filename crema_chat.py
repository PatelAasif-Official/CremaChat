"""
CremaChat: one FastAPI app with the login and chat API under /api, the Gradio chat page
at /chat and the sign-up page at /signup.

Run:  uv run uvicorn crema_chat:app --reload --port 8100
"""

import logging
from contextlib import asynccontextmanager

import gradio as gr
from fastapi import FastAPI
from fastapi.responses import RedirectResponse

from backend.api import router
from backend.auth_api import router as auth_router
from backend.database import setup_database
from backend.user_store import user_store
from frontend import CHAT_PATH, SIGNUP_PATH
from frontend.crema_chat import CHAT_CSS, chat_page
from frontend.signup import SIGNUP_CSS, signup_page

# THEME = 'harsh8001/skymist'
# THEME = 'harsh8001/skymist'
THEME = 'dreamdrop-art/New_Theme'
# THEME = 'bencw/soft-no-dark-theme'
# Shown as HTML on Gradio's login page.
LOGIN_MESSAGE = f'Log in with your CremaChat account. No account yet? <a href="{SIGNUP_PATH}">Sign up</a>'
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
app.include_router(auth_router)
app.include_router(router)


@app.get("/", include_in_schema=False)
def home():
    """
    Send visitors to the chat page.

    Returns:
        RedirectResponse: A redirect to /chat.
    """
    return RedirectResponse(CHAT_PATH)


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


theme = load_theme()
# The sign-up page has no auth: a visitor must be able to open it before they have an account.
app = gr.mount_gradio_app(app, signup_page, path=SIGNUP_PATH, css=SIGNUP_CSS, theme=theme)
# auth: Gradio shows its login page first, and checks the same users table as the API.
app = gr.mount_gradio_app(
    app,
    chat_page,
    path=CHAT_PATH,
    css=CHAT_CSS,
    theme=theme,
    auth=user_store.authenticate,
    auth_message=LOGIN_MESSAGE,
)
