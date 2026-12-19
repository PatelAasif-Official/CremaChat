"""The CremaChat page (Gradio): the account on the left, the chat, and the chats on the right."""

import gradio as gr
from openai import APIConnectionError, APIStatusError

from backend.chat_store import chat_store
from backend.llm import assistant
from backend.providers import registry
from backend.user_store import user_store
from frontend import CHAT_PATH

GREETING = """### ☕ Hi, I'm Crema.
Freshly brewed, mildly sarcastic, and actually helpful.
What are we fixing, writing or overthinking today?"""

LEFT_PANEL_WIDTH = 250
RIGHT_PANEL_WIDTH = 320

# Room for the arrow that opens and closes a panel; it hangs outside the panel.
PANEL_ARROW_ROOM = 30

# Show the chat list as a vertical list, one chat per line, and hide Gradio's footer.
# Gradio keeps one --overlap-amount for both panels, so with two widths one side gets
# the wrong room. Set the room on each side from that panel's own width instead: the
# chat then fills the space between the open panels, whatever their widths are.
CHAT_CSS = f"""
.chat-list .wrap {{ flex-direction: column; align-items: stretch; }}
.chat-list label {{ width: 100%; }}
footer {{ display: none !important; }}
@media (min-width: 769px) {{
    .sidebar-parent:has(.sidebar.open:not(.right)) {{
        padding-left: {LEFT_PANEL_WIDTH + PANEL_ARROW_ROOM}px !important;
    }}
    .sidebar-parent:has(.sidebar.open.right) {{
        padding-right: {RIGHT_PANEL_WIDTH + PANEL_ARROW_ROOM}px !important;
    }}
}}
"""

# On a phone the panels cover the chat, so close both on page load; the arrows open them.
CLOSE_PANELS_ON_PHONE = """
() => {
    if (!window.matchMedia("(max-width: 768px)").matches) return;
    document.querySelectorAll(".sidebar.open .toggle-button").forEach((button) => button.click());
}
"""


class ChatPage:
    """
    Builds the page and handles its events. The database is the source of truth
    for history: every handler reads the chat from the database, never from the browser.
    """

    def build(self) -> gr.Blocks:
        """
        Build the page in three parts: the account, Log out, Hyderabadi mode and
        the provider and model on the left; the chat in the middle; New chat and the
        chat list on the right.

        Returns:
            gr.Blocks: The page, ready for gr.mount_gradio_app().
        """
        # fill_width: the page spans the whole window, so the CSS paddings are exact.
        with gr.Blocks(title="CremaChat", fill_height=True, fill_width=True) as page:
            session_id = gr.State(None)
            # Kept in the browser's localStorage, so a reload keeps the mode.
            saved_mode = gr.BrowserState(False, storage_key="crema-chat-hyderabadi")

            with gr.Sidebar(label="Account", position="left", width=LEFT_PANEL_WIDTH):
                account = gr.Markdown()
                # Gradio's logout route removes the login cookie and shows the login page.
                gr.Button("Log out", size="sm", link=f"{CHAT_PATH}/logout")
                hyderabadi = gr.Checkbox(
                    label="Hyderabadi mode",
                    info="Crema replies in Hyderabadi, also when you write in English.",
                )
                model_info = gr.Markdown()

            with gr.Sidebar(label="Chats", position="right", width=RIGHT_PANEL_WIDTH):
                new_chat = gr.Button("New chat", variant="primary")
                chat_list = gr.Radio(label="Chats", choices=[], elem_classes="chat-list")

            chatbot = gr.Chatbot(
                show_label=False,
                scale=1,
                placeholder=GREETING,
            )
            message = gr.Textbox(
                placeholder="Ask me anything. I'll answer it, and judge it a little…",
                show_label=False,
                submit_btn=True,
                max_length=8000,
                autofocus=True,
            )

            page.load(None, js=CLOSE_PANELS_ON_PHONE)
            page.load(self.show_account, outputs=account)
            page.load(self.show_model, outputs=model_info)
            page.load(self.open_last_chat, outputs=[session_id, chatbot, chat_list])
            page.load(self.restore_mode, inputs=saved_mode, outputs=hyderabadi)
            hyderabadi.input(self.remember_mode, inputs=hyderabadi, outputs=saved_mode)
            new_chat.click(self.new_chat, inputs=session_id, outputs=[session_id, chatbot, chat_list])
            chat_list.input(self.open_chat, inputs=chat_list, outputs=[session_id, chatbot])
            message.submit(
                self.send,
                inputs=[message, session_id, hyderabadi],
                outputs=[message, chatbot, session_id, chat_list],
            )
        return page

    def restore_mode(self, saved: bool | None) -> bool:
        """
        On page load, set the Hyderabadi mode box to what the browser remembers.

        Parameters:
            saved (bool | None, required): The value from the browser; None in a new browser.

        Returns:
            bool: True when Hyderabadi mode was on.
        """
        return bool(saved)

    def remember_mode(self, hyderabadi: bool) -> bool:
        """
        Save the Hyderabadi mode in the browser when the user changes it.

        Parameters:
            hyderabadi (bool, required): The Hyderabadi mode box.

        Returns:
            bool: The same value, for gr.BrowserState.
        """
        return bool(hyderabadi)

    def show_account(self, request: gr.Request) -> str:
        """
        On page load, show who is logged in, above the Log out button.

        Parameters:
            request (gr.Request, required): Passed by Gradio; gives the logged-in user.

        Returns:
            str: Markdown, for example "Logged in as **Asif Patel** (asif)".
        """
        username = self.__user(request)
        account = user_store.get_user(username)
        if not account or account.full_name == username:
            return f"Logged in as **{username}**"
        return f"Logged in as **{account.full_name}** ({username})"

    def show_model(self) -> str:
        """
        On page load, show the provider and the model from .env, so the user
        knows what answers them.

        Returns:
            str: Markdown with the provider and the model, or the problem in .env.
        """
        try:
            provider, model = registry.configured_model()
        except LookupError as error:
            return f"**Model:** {error}"
        return f"**Provider:** {provider}\n\n**Model:** {model}"

    def open_last_chat(self, request: gr.Request):
        """
        On page load, open the chat the user used last, so they continue where
        they left off.

        Parameters:
            request (gr.Request, required): Passed by Gradio; gives the logged-in user.

        Returns:
            tuple: (chat id or None, its messages, the chat list).
        """
        user = self.__user(request)
        chat = chat_store.latest_session(user)
        if not chat:
            return None, [], self.__chat_list(user, None)
        return chat.id, chat.chat_memory, self.__chat_list(user, chat.id)

    def new_chat(self, current_id: str | None, request: gr.Request):
        """
        Start a new chat: creates a new record in chat_sessions. When the open chat
        has no messages yet, it is reused, so clicking twice does not leave empty chats.

        Parameters:
            current_id (str | None, required): The open chat's id.
            request (gr.Request, required): Passed by Gradio; gives the logged-in user.

        Returns:
            tuple: (new chat id, no messages, the chat list).
        """
        user = self.__user(request)
        current = chat_store.get_session(current_id, user) if current_id else None
        chat = current if current and not current.chat_memory else chat_store.create_session(user)
        return chat.id, [], self.__chat_list(user, chat.id)

    def open_chat(self, selected_id: str, request: gr.Request):
        """
        Open a chat from the list, with its full history.

        Parameters:
            selected_id (str, required): The chat clicked in the list.
            request (gr.Request, required): Passed by Gradio; gives the logged-in user.

        Returns:
            tuple: (chat id, its messages).
        """
        chat = chat_store.get_session(selected_id, self.__user(request))
        if not chat:
            gr.Warning("This chat no longer exists. It has left the building.")
            return gr.skip(), gr.skip()
        return chat.id, chat.chat_memory

    def send(self, message: str, session_id: str | None, hyderabadi: bool, request: gr.Request):
        """
        Send the message, stream the reply into the chat, then save both to the chat
        session. The first message of a chat creates the session when none is open.
        The provider and the model are the ones set in .env; the user cannot pick them.

        Parameters:
            message (str, required): The text box value.
            session_id (str | None, required): The open chat's id.
            hyderabadi (bool, required): The Hyderabadi mode box.
            request (gr.Request, required): Passed by Gradio; gives the logged-in user.

        Returns:
            Iterator[tuple]: Updates for (text box, chat, chat id, chat list).
        """
        question = (message or "").strip()
        if not question:
            yield gr.skip(), gr.skip(), gr.skip(), gr.skip()
            return
        try:
            provider, model = registry.configured_model()
        except LookupError as error:
            gr.Warning(str(error))
            yield gr.skip(), gr.skip(), gr.skip(), gr.skip()
            return

        user = self.__user(request)
        chat = chat_store.get_session(session_id, user) if session_id else None
        chat = chat or chat_store.create_session(user)
        shown = [*chat.chat_memory, {"role": "user", "content": question}, {"role": "assistant", "content": ""}]
        yield "", shown, chat.id, gr.skip()

        reply = ""
        try:
            for piece in assistant.stream_reply(chat.chat_memory, question, provider, model, hyderabadi):
                reply += piece
                shown = [*shown[:-1], {"role": "assistant", "content": reply}]
                yield gr.skip(), shown, gr.skip(), gr.skip()
        except (APIConnectionError, APIStatusError, LookupError) as error:
            gr.Warning(self.__llm_error(error, provider))
            # Give the text back, so the user can send it again.
            yield message, chat.chat_memory, gr.skip(), gr.skip()
            return

        if not reply.strip():
            gr.Warning("The assistant went quiet. Probably needs more coffee. Try again.")
            yield message, chat.chat_memory, gr.skip(), gr.skip()
            return

        chat_store.add_exchange(chat.id, user, question, reply)
        yield gr.skip(), shown, gr.skip(), self.__chat_list(user, chat.id)

    def __chat_list(self, user: str, selected_id: str | None) -> gr.Radio:
        """
        The chat list, newest first, with the open chat selected.

        Parameters:
            user (str, required): The owner.
            selected_id (str | None, required): The open chat's id.

        Returns:
            gr.Radio: An update with choices as (title, id) pairs.
        """
        choices = [(chat.title, chat.id) for chat in chat_store.list_sessions(user)]
        return gr.Radio(choices=choices, value=selected_id)

    def __user(self, request: gr.Request) -> str:
        """
        The user who logged in on Gradio's login page (see crema_chat.py).

        Parameters:
            request (gr.Request, required): The current request.

        Returns:
            str: The user name that owns the chats.
        """
        return request.username

    def __llm_error(self, error: Exception, provider: str) -> str:
        """
        A short message for an LLM failure.

        Parameters:
            error (Exception, required): An openai APIConnectionError or APIStatusError,
                or LookupError for an unknown provider.
            provider (str, required): The provider from .env.

        Returns:
            str: The message to show.
        """
        if isinstance(error, LookupError):
            return str(error)
        if isinstance(error, APIConnectionError):
            return f"Cannot reach {provider}. Is it running, and is its URL right in .env?"
        if error.status_code == 404:
            return f"{provider} does not know this model. Check {provider.upper()}_MODEL in .env."
        return f"{provider} returned an error ({error.status_code}). Check its API key in .env."


chat_page = ChatPage().build()
