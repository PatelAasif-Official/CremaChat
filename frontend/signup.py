"""The sign-up page (Gradio): creates an account in the users table."""

import gradio as gr
from pydantic import ValidationError

from backend.auth_api import RegisterIn
from backend.user_store import UsernameTaken, user_store
from frontend import CHAT_PATH

SIGNUP_INTRO = """### ☕ Create your CremaChat account
Your chats are saved under this account."""

USERNAME_RULE = "3 to 40 of: a-z 0-9 _ . -"
PASSWORD_RULE = "8 to 128 characters"

# Keep the form narrow and in the middle of the page, and hide Gradio's footer.
SIGNUP_CSS = """
.signup-box { max-width: 420px; margin: 40px auto; }
footer { display: none !important; }
"""


class SignupPage:
    """
    Builds the sign-up form and handles its button. The page is open to visitors
    who are not logged in; the chat page's login is on Gradio's login page.
    """

    def build(self) -> gr.Blocks:
        """
        Build the page: user name, password twice, Sign up, and a button to the login.

        Returns:
            gr.Blocks: The page, ready for gr.mount_gradio_app().
        """
        with gr.Blocks(title="CremaChat: sign up") as page:
            with gr.Column(elem_classes="signup-box"):
                gr.Markdown(SIGNUP_INTRO)
                username = gr.Textbox(label="User name", info=USERNAME_RULE, max_length=40, autofocus=True)
                password = gr.Textbox(label="Password", info=PASSWORD_RULE, type="password", max_length=128)
                confirm = gr.Textbox(label="Password again", type="password", max_length=128)
                sign_up = gr.Button("Sign up", variant="primary")
                result = gr.Markdown()
                gr.Button("I have an account: log in", link=CHAT_PATH)

            fields = [username, password, confirm]
            gr.on(
                [sign_up.click, confirm.submit],
                self.sign_up,
                inputs=fields,
                outputs=[*fields, result],
            )
        return page

    def sign_up(self, username: str, password: str, confirm: str):
        """
        Create the account. On a problem, show a warning and keep what the user typed.

        Parameters:
            username (str, required): The user name box.
            password (str, required): The password box.
            confirm (str, required): The second password box.

        Returns:
            tuple: Updates for (user name, password, password again, result message).
        """
        problem = self.__problem(username, password, confirm)
        if problem:
            gr.Warning(problem)
            return gr.skip(), gr.skip(), gr.skip(), ""

        try:
            user_store.create_user(username, password)
        except UsernameTaken:
            gr.Warning("This user name is taken. Somebody had the same great idea.")
            return gr.skip(), gr.skip(), gr.skip(), ""

        return "", "", "", f"Account **{username}** is ready. [Log in]({CHAT_PATH}) to start chatting."

    def __problem(self, username: str, password: str, confirm: str) -> str:
        """
        Check the form with the same rules as POST /api/auth/register.

        Parameters:
            username (str, required): The user name box.
            password (str, required): The password box.
            confirm (str, required): The second password box.

        Returns:
            str: What is wrong, or "" when the form is good.
        """
        if password != confirm:
            return "The two passwords are not the same."

        try:
            RegisterIn(username=username, password=password)
        except ValidationError as error:
            wrong_fields = {item["loc"][0] for item in error.errors()}
            if "username" in wrong_fields:
                return f"User name: {USERNAME_RULE}."
            return f"Password: {PASSWORD_RULE}."
        return ""


signup_page = SignupPage().build()
