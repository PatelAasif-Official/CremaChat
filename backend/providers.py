"""The LLM providers the chat can use, and their models. All speak the OpenAI API."""

import time
from dataclasses import dataclass

from openai import OpenAI, OpenAIError

from backend.config import settings

# Model lists change rarely; fetch each provider's list at most every 5 minutes.
MODEL_CACHE_SECONDS = 300
# Models that cannot chat (embeddings, speech, images, ...) are left out of the list.
NON_CHAT_WORDS = (
    "embed", "tts", "whisper", "dall-e", "image", "audio", "moderation",
    "transcribe", "realtime", "search", "veo", "imagen", "aqa", "babbage", "davinci",
)


@dataclass(frozen=True)
class Provider:
    """An OpenAI-compatible LLM server."""

    name: str
    base_url: str
    api_key: str
    default_model: str


class ProviderRegistry:
    """
    The providers set up in .env, an OpenAI client for each, and their model lists.
    Example: registry.client("Gemini").chat.completions.create(model="...", ...)
    """

    def __init__(self) -> None:
        """
        Read the providers from settings.

        Returns:
            None
        """
        self.__providers = {provider.name: provider for provider in self.__configured_providers()}
        self.__clients: dict[str, OpenAI] = {}
        self.__model_cache: dict[str, tuple[float, list[str]]] = {}

    def names(self) -> list[str]:
        """
        The providers the user can pick, in a fixed order.

        Returns:
            list[str]: For example ["Ollama", "Gemini"].
        """
        return list(self.__providers)

    def default_name(self) -> str:
        """
        The provider picked when the user has not chosen one: DEFAULT_PROVIDER when it
        is set up, otherwise the first one.

        Returns:
            str: A provider name.
        """
        return settings.default_provider if settings.default_provider in self.__providers else self.names()[0]

    def get(self, name: str) -> Provider:
        """
        One provider by name.

        Parameters:
            name (str, required): The provider name, for example "Gemini".

        Returns:
            Provider: The provider.

        Raises:
            LookupError: When the provider is unknown or has no API key in .env.
        """
        if name not in self.__providers:
            raise LookupError(f"Unknown provider {name!r}. Available: {', '.join(self.names())}")
        return self.__providers[name]

    def client(self, name: str) -> OpenAI:
        """
        The OpenAI client for a provider, created once and reused.

        Parameters:
            name (str, required): The provider name.

        Returns:
            OpenAI: A client pointed at the provider's base URL.
        """
        if name not in self.__clients:
            provider = self.get(name)
            self.__clients[name] = OpenAI(base_url=provider.base_url, api_key=provider.api_key, timeout=120)
        return self.__clients[name]

    def models(self, name: str) -> list[str]:
        """
        The chat models of a provider, from its /models endpoint. When the list cannot
        be read (server down, no permission), only the default model is returned.

        Parameters:
            name (str, required): The provider name.

        Returns:
            list[str]: Model ids, sorted, for example ["deepseek-r1:1.5b", "llama3.2:latest"].
        """
        cached_at, models = self.__model_cache.get(name, (0.0, []))
        if models and time.monotonic() - cached_at < MODEL_CACHE_SECONDS:
            return models

        try:
            listed = self.client(name).with_options(timeout=10).models.list()
            models = sorted({self.__clean_model_id(model.id) for model in listed if self.__is_chat_model(model.id)})
        except OpenAIError:
            models = []

        if models:
            self.__model_cache[name] = (time.monotonic(), models)
        default = self.get(name).default_model
        return models or ([default] if default else [])

    def default_model(self, name: str, models: list[str]) -> str:
        """
        The model to select for a provider: its default from .env when listed (Ollama
        lists "llama3.2" as "llama3.2:latest"), otherwise the first listed model.

        Parameters:
            name (str, required): The provider name.
            models (list[str], required): The provider's models, from models().

        Returns:
            str: A model id, or "" when the provider has no models.
        """
        default = self.get(name).default_model
        for candidate in (default, f"{default}:latest"):
            if default and candidate in models:
                return candidate
        return default or (models[0] if models else "")

    def __configured_providers(self) -> list[Provider]:
        """
        All known providers that are set up in .env. Ollama needs no key.

        Returns:
            list[Provider]: Ollama first, then the cloud providers that have an API key.
        """
        catalog = [
            Provider("Ollama", settings.ollama_base_url, "ollama", settings.ollama_model),
            Provider("Gemini", "https://generativelanguage.googleapis.com/v1beta/openai/",
                     settings.gemini_api_key, settings.gemini_model),
            Provider("OpenAI", "https://api.openai.com/v1", settings.openai_api_key, settings.openai_model),
            Provider("OpenRouter", "https://openrouter.ai/api/v1",
                     settings.openrouter_api_key, settings.openrouter_model),
            Provider("Anthropic", "https://api.anthropic.com/v1/",
                     settings.anthropic_api_key, settings.anthropic_model),
        ]
        return [provider for provider in catalog if provider.api_key]

    def __is_chat_model(self, model_id: str) -> bool:
        """
        Whether a model id looks like a chat model.

        Parameters:
            model_id (str, required): The id from /models.

        Returns:
            bool: False for embeddings, speech, image and similar models.
        """
        lowered = model_id.lower()
        return not any(word in lowered for word in NON_CHAT_WORDS)

    def __clean_model_id(self, model_id: str) -> str:
        """
        The id to send back to the provider. Gemini lists "models/gemini-...", but its
        chat endpoint takes the name without "models/".

        Parameters:
            model_id (str, required): The id from /models.

        Returns:
            str: The id without a "models/" prefix.
        """
        return model_id.removeprefix("models/")


registry = ProviderRegistry()
