"""Settings for CremaChat, read from the .env file in the project root."""

from pathlib import Path

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL

from backend.prompts import SNARKY_PROMPT

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """
    CremaChat settings. Each field can be set in .env by its upper-case name,
    for example MYSQL_PASS=... or GEMINI_API_KEY=.... Only MYSQL_PASS is required.
    """

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env", extra="ignore")

    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_pass: str
    mysql_db: str = "crema_chat"

    # LLM providers (see backend/providers.py). A provider is offered in the chat
    # when its API key is set; Ollama runs locally and is always offered.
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
    # The provider selected when the user has not picked one yet.
    default_provider: str = "Ollama"

    # The snarky, humorous Crema personality; set SYSTEM_PROMPT in .env to replace it.
    system_prompt: str = SNARKY_PROMPT
    # How many earlier messages go to the model with each new message.
    max_history: int = 20

    # The owner of chats when there is no login.
    default_user: str = "guest"

    def database_url(self, with_database: bool = True) -> URL:
        """
        Build the SQLAlchemy URL for MySQL/MariaDB. URL.create escapes the password,
        so special characters in it are safe.

        Parameters:
            with_database (bool, optional): Include the database name. False is used to
                create the database itself. Default True.

        Returns:
            URL: For example mysql+pymysql://root:***@127.0.0.1:3306/crema_chat?charset=utf8mb4
        """
        return URL.create(
            "mysql+pymysql",
            username=self.mysql_user,
            password=self.mysql_pass,
            host=self.mysql_host,
            port=self.mysql_port,
            database=self.mysql_db if with_database else None,
            query={"charset": "utf8mb4"},
        )


settings = Settings()
