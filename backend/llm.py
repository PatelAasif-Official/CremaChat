"""The only place that calls the LLM: the provider and model the user picked."""

from collections.abc import Iterator

from backend.config import settings
from backend.prompts import HYD_REMINDER, HYD_SNARKY_PROMPT
from backend.providers import registry


class ChatAssistant:
    """Builds the prompt from the chat history and streams the model's reply."""

    def stream_reply(
        self, history: list[dict], question: str, provider: str, model: str, hyderabadi: bool = False
    ) -> Iterator[str]:
        """
        Ask the model and yield its reply in pieces as it is written.

        Parameters:
            history (list[dict], required): Earlier messages, [{"role", "content"}], oldest first.
            question (str, required): The user's new message.
            provider (str, required): The provider name, for example "Ollama" or "Gemini".
            model (str, required): The model id, for example "llama3.2:latest".
            hyderabadi (bool, optional): Hyderabadi mode: the reply is in Hyderabadi,
                also when the user writes in English. Default False.

        Returns:
            Iterator[str]: Pieces of the reply; join them for the full text.

        Raises:
            LookupError: When the provider is unknown or not set up in .env.
            openai.APIConnectionError: When the provider cannot be reached.
            openai.APIStatusError: When the provider rejects the request (bad key, unknown model).
        """
        stream = registry.client(provider).chat.completions.create(
            model=model,
            messages=self.__build_messages(history, question, hyderabadi),
            stream=True,
        )
        for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content

    def __build_messages(self, history: list[dict], question: str, hyderabadi: bool) -> list[dict]:
        """
        The messages for the model: system prompt, the last max_history messages,
        and the new question. In Hyderabadi mode, the Hyderabadi prompt is used, and a
        reminder is added to the question; the reminder is not saved in the chat.

        Parameters:
            history (list[dict], required): Earlier messages, oldest first.
            question (str, required): The user's new message.
            hyderabadi (bool, required): Hyderabadi mode.

        Returns:
            list[dict]: Messages in the OpenAI chat format.
        """
        recent = history[-settings.max_history :] if settings.max_history else []
        system_prompt = HYD_SNARKY_PROMPT if hyderabadi else settings.system_prompt
        last_message = f"{question}\n\n{HYD_REMINDER}" if hyderabadi else question
        return [
            {"role": "system", "content": system_prompt},
            *({"role": item["role"], "content": item["content"]} for item in recent),
            {"role": "user", "content": last_message},
        ]


assistant = ChatAssistant()
