"""The LLM providers set up in .env, and the model of each. All speak the OpenAI API."""

from dataclasses import dataclass

from openai import OpenAI

from backend.config import settings


@dataclass(frozen=True)
class Provider:
    """An OpenAI-compatible LLM server."""

    name: str
    base_url: str
    api_key: str
    default_model: str


class ProviderRegistry:
    """
    The providers set up in .env, and an OpenAI client for each.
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

    def names(self) -> list[str]:
        """
        The providers that are set up, in a fixed order.

        Returns:
            list[str]: For example ["Ollama", "Gemini"].
        """
        return list(self.__providers)

    def default_name(self) -> str:
        """
        The provider the chat uses: DEFAULT_PROVIDER when it is set up, otherwise
        the first one.

        Returns:
            str: A provider name.
        """
        return settings.default_provider if settings.default_provider in self.__providers else self.names()[0]

    def configured_model(self) -> tuple[str, str]:
        """
        The provider and model from .env that answer the chat page: DEFAULT_PROVIDER
        and that provider's <NAME>_MODEL.

        Returns:
            tuple[str, str]: (provider name, model id), for example ("Ollama", "llama3.2").

        Raises:
            LookupError: When the provider has no model in .env.
        """
        name = self.default_name()
        model = self.get(name).default_model
        if not model:
            raise LookupError(f"{name.upper()}_MODEL is not set in .env.")
        return name, model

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


registry = ProviderRegistry()
