"""Provider and model dropdowns for the chat page. The browser remembers the last choice."""

import gradio as gr

from backend.providers import registry


class ModelPicker:
    """
    The Provider and Model dropdowns. The model list comes from the provider, and a
    model name that is not listed can be typed in.
    Use: picker.render() inside gr.Blocks, then picker.wire(page).
    """

    def render(self) -> None:
        """
        Add the dropdowns to the page, side by side.

        Returns:
            None
        """
        # Kept in the browser's localStorage, so a reload keeps the user's choice.
        self.saved = gr.BrowserState({"provider": "", "model": ""}, storage_key="crema-chat-model")
        with gr.Row(equal_height=True):
            self.provider = gr.Dropdown(
                label="Provider",
                choices=registry.names(),
                value=registry.default_name(),
                scale=1,
                min_width=160,
            )
            self.model = gr.Dropdown(
                label="Model",
                choices=[],
                allow_custom_value=True,
                filterable=True,
                scale=3,
            )

    def wire(self, page: gr.Blocks) -> None:
        """
        Connect the events: restore the saved choice on load, load the models when the
        provider changes, and save every change.

        Parameters:
            page (gr.Blocks, required): The page the dropdowns are in.

        Returns:
            None
        """
        page.load(self.restore, inputs=self.saved, outputs=[self.provider, self.model])
        self.provider.input(self.change_provider, inputs=self.provider, outputs=self.model)
        self.model.change(self.remember, inputs=[self.provider, self.model], outputs=self.saved)

    def restore(self, saved: dict | None):
        """
        Select the provider and model saved in the browser. A provider that is no longer
        set up in .env falls back to the default one.

        Parameters:
            saved (dict | None, required): {"provider": ..., "model": ...} from the browser.

        Returns:
            tuple: Updates for (provider dropdown, model dropdown).
        """
        saved = saved or {}
        provider = saved.get("provider")
        if provider not in registry.names():
            provider = registry.default_name()

        models = registry.models(provider)
        model = saved.get("model") if saved.get("provider") == provider and saved.get("model") else None
        return gr.Dropdown(value=provider), gr.Dropdown(
            choices=models, value=model or registry.default_model(provider, models)
        )

    def change_provider(self, provider: str):
        """
        Load the new provider's models and select its default model.

        Parameters:
            provider (str, required): The provider the user picked.

        Returns:
            gr.Dropdown: The model dropdown update.
        """
        models = registry.models(provider)
        return gr.Dropdown(choices=models, value=registry.default_model(provider, models))

    def remember(self, provider: str, model: str) -> dict:
        """
        Save the choice in the browser.

        Parameters:
            provider (str, required): The selected provider.
            model (str, required): The selected model.

        Returns:
            dict: {"provider": ..., "model": ...} for gr.BrowserState.
        """
        return {"provider": provider, "model": model}
