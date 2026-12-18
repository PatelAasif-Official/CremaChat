"""Create users and check their passwords: the login API and the Gradio login both use this."""

from datetime import datetime

from sqlalchemy.exc import IntegrityError

from backend.database import SessionLocal, User
from backend.security import password_hasher


class UsernameTaken(Exception):
    """The user name is already in the users table."""


class UserStore:
    """The users table in the database. Passwords are stored as hashes only."""

    def __init__(self) -> None:
        """
        Prepare a hash to compare against when the user name is unknown.

        Returns:
            None
        """
        self.__unknown_user_hash = password_hasher.hash("no such user")

    def create_user(self, username: str, password: str, first_name: str, last_name: str = "") -> User:
        """
        Add a user with a hashed password.

        Parameters:
            username (str, required): The new user name.
            password (str, required): The password, as typed.
            first_name (str, required): The user's first name.
            last_name (str, optional): The user's last name. Default "".

        Returns:
            User: The new record.

        Raises:
            UsernameTaken: When the user name exists already.
        """
        user = User(
            username=username,
            password_hash=password_hasher.hash(password),
            created_at=datetime.now(),
            first_name=first_name,
            last_name=last_name,
        )
        try:
            with SessionLocal.begin() as db:
                db.add(user)
        except IntegrityError as error:
            raise UsernameTaken(username) from error
        return user

    def get_user(self, username: str) -> User | None:
        """
        One user by name.

        Parameters:
            username (str, required): The user name.

        Returns:
            User | None: The user, or None when there is no such user.
        """
        with SessionLocal() as db:
            return db.get(User, username)

    def authenticate(self, username: str, password: str) -> bool:
        """
        Check a user name and password. Gradio's login calls this too.

        Parameters:
            username (str, required): The user name.
            password (str, required): The password, as typed.

        Returns:
            bool: True when the user exists and the password is right.
        """
        user = self.get_user(username)
        # An unknown user still costs one hash, so the reply time does not show
        # which user names exist.
        stored = user.password_hash if user else self.__unknown_user_hash
        return password_hasher.verify(password, stored) and user is not None


user_store = UserStore()
