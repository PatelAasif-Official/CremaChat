"""Settings for CremaChat, read from the .env file in the project root."""

from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from backend.prompts import HYD_SNARKY_PROMPT

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """
    CremaChat settings. Each field can be set in .env by its upper-case name,
    for example SQLITE_PATH=... or GEMINI_API_KEY=.... No setting is required.
    """

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    # The SQLite file with the chats. A relative path is inside the project folder.
    sqlite_path: Path = Path("crema_chat.db")

    # LLM providers (see backend/providers.py). A provider is set up when its API
    # key is set; Ollama runs locally and is always set up.
    ollama_base_url: str = "http://localhost:11434/v1"
    ollama_model: str = "llama3.2"
    # GOOGLE_API_KEY also works, as in the llm_engineering course.
    gemini_api_key: str = Field("", validation_alias=AliasChoices("gemini_api_key", "google_api_key"))
    gemini_model: str = ""
    openai_api_key: str = ""
    openai_model: str = ""
    openrouter_api_key: str = ""
    openrouter_model: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = ""
    # The provider that answers the chat page, with its <NAME>_MODEL.
    default_provider: str = "Ollama"

    # The Crema personality; set SYSTEM_PROMPT in .env to replace it. HYD_SNARKY_PROMPT is
    # here for testing; to go back, use SNARKY_PROMPT from backend/prompts.py.
    system_prompt: str = HYD_SNARKY_PROMPT
    # How many earlier messages go to the model with each new message.
    max_history: int = 20

    # Signs the login tokens. Empty: a random secret for each start, so a restart
    # logs everyone out of the API. Make one with: openssl rand -hex 32
    jwt_secret: str = ""
    # How long a login token works. Default: one day.
    jwt_expire_minutes: int = 1440

    @field_validator("jwt_secret")
    @classmethod
    def check_jwt_secret(cls, value: str) -> str:
        """
        Refuse a JWT_SECRET that is short enough to guess.

        Parameters:
            value (str, required): JWT_SECRET from .env, or "".

        Returns:
            str: The same value.
        """
        if value and len(value) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters. Make one with: openssl rand -hex 32")
        return value

    def database_file(self) -> Path:
        """
        The full path of the SQLite file. A relative SQLITE_PATH is resolved against
        the project folder, so the file is the same from any working directory.

        Returns:
            Path: For example /home/me/CremaChat/crema_chat.db
        """
        return (PROJECT_ROOT / self.sqlite_path).resolve()

    def database_url(self) -> URL:
        """
        Build the SQLAlchemy URL for the SQLite file.

        Returns:
            URL: For example sqlite:////home/me/CremaChat/crema_chat.db
        """
        return URL.create("sqlite", database=str(self.database_file()))


settings = Settings()
