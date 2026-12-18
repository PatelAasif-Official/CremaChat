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
# What to tell the user for each field of RegisterIn that is wrong, in the order of the form.
FIELD_PROBLEMS = {
    "first_name": "First name: 1 to 60 characters.",
    "last_name": "Last name: at most 60 characters.",
    "username": f"User name: {USERNAME_RULE}.",
    "password": f"Password: {PASSWORD_RULE}.",
}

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
        Build the page: first and last name, user name, password twice, Sign up, and
        a button to the login.

        Returns:
            gr.Blocks: The page, ready for gr.mount_gradio_app().
        """
        with gr.Blocks(title="CremaChat: sign up") as page:
            with gr.Column(elem_classes="signup-box"):
                gr.Markdown(SIGNUP_INTRO)
                with gr.Row():
                    first_name = gr.Textbox(label="First name", max_length=60, autofocus=True)
                    last_name = gr.Textbox(label="Last name", info="Optional", max_length=60)
                username = gr.Textbox(label="User name", info=USERNAME_RULE, max_length=40)
                password = gr.Textbox(label="Password", info=PASSWORD_RULE, type="password", max_length=128)
                confirm = gr.Textbox(label="Password again", type="password", max_length=128)
                sign_up = gr.Button("Sign up", variant="primary")
                result = gr.Markdown()
                gr.Button("I have an account: log in", link=CHAT_PATH)

            fields = [first_name, last_name, username, password, confirm]
            gr.on(
                [sign_up.click, confirm.submit],
                self.sign_up,
                inputs=fields,
                outputs=[*fields, result],
            )
        return page

    def sign_up(self, first_name: str, last_name: str, username: str, password: str, confirm: str):
        """
        Create the account. On a problem, show a warning and keep what the user typed.

        Parameters:
            first_name (str, required): The first name box.
            last_name (str, required): The last name box; can be empty.
            username (str, required): The user name box.
            password (str, required): The password box.
            confirm (str, required): The second password box.

        Returns:
            tuple: Updates for (first name, last name, user name, password, password
            again, result message).
        """
        keep_form = (gr.skip(),) * 5 + ("",)
        if password != confirm:
            gr.Warning("The two passwords are not the same.")
            return keep_form

        try:
            # The same rules as POST /api/auth/register; also removes spaces around the names.
            account = RegisterIn(first_name=first_name, last_name=last_name, username=username, password=password)
        except ValidationError as error:
            gr.Warning(self.__first_problem(error))
            return keep_form

        try:
            user_store.create_user(account.username, account.password, account.first_name, account.last_name)
        except UsernameTaken:
            gr.Warning("This user name is taken. Somebody had the same great idea.")
            return keep_form

        return "", "", "", "", "", f"Account **{account.username}** is ready. [Log in]({CHAT_PATH}) to start chatting."

    def __first_problem(self, error: ValidationError) -> str:
        """
        The message for the first wrong field, in the order of the form.

        Parameters:
            error (ValidationError, required): What RegisterIn found wrong.

        Returns:
            str: For example "First name: 1 to 60 characters."
        """
        wrong_fields = {item["loc"][0] for item in error.errors()}
        return next(message for field, message in FIELD_PROBLEMS.items() if field in wrong_fields)


signup_page = SignupPage().build()
