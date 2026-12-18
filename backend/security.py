"""Password hashes and JWT access tokens for the login."""

import base64
import hashlib
import hmac
import logging
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from backend.config import settings

logger = logging.getLogger(__name__)

JWT_ALGORITHM = "HS256"
# scrypt cost: about 16 MB of memory and 50 ms for each hash.
SCRYPT_COST = {"n": 2**14, "r": 8, "p": 1, "dklen": 32}


class PasswordHasher:
    """
    Hashes passwords with scrypt (Python's hashlib) and a random salt for each
    password. The stored text is "scrypt$<salt>$<hash>", both parts in base64.
    """

    def hash(self, password: str) -> str:
        """
        Hash a new password for the users table.

        Parameters:
            password (str, required): The password the user typed.

        Returns:
            str: "scrypt$<salt>$<hash>". The password cannot be read back from it.
        """
        salt = secrets.token_bytes(16)
        return f"scrypt${self.__encode(salt)}${self.__encode(self.__derive(password, salt))}"

    def verify(self, password: str, stored: str) -> bool:
        """
        Check a typed password against a stored hash.

        Parameters:
            password (str, required): The password the user typed.
            stored (str, required): The text from hash().

        Returns:
            bool: True when the password is right.
        """
        try:
            _, salt, expected = stored.split("$")
            salt, expected = base64.b64decode(salt), base64.b64decode(expected)
        except ValueError:
            return False

        # compare_digest takes the same time for a right and a wrong hash.
        return hmac.compare_digest(self.__derive(password, salt), expected)

    def __derive(self, password: str, salt: bytes) -> bytes:
        """
        Run scrypt on the password.

        Parameters:
            password (str, required): The password.
            salt (bytes, required): The salt of this password.

        Returns:
            bytes: The 32-byte hash.
        """
        return hashlib.scrypt(password.encode(), salt=salt, **SCRYPT_COST)

    def __encode(self, data: bytes) -> str:
        """
        Bytes as base64 text, to store them in a text column.

        Parameters:
            data (bytes, required): The salt or the hash.

        Returns:
            str: The base64 text.
        """
        return base64.b64encode(data).decode()


class TokenService:
    """
    Creates and reads the JWT access tokens. A token holds the user name ("sub")
    and when it expires ("exp"), and is signed with JWT_SECRET.
    """

    def __init__(self) -> None:
        """
        Take the signing secret from settings. Without JWT_SECRET, a random secret is
        used, so all tokens stop working when the server restarts.

        Returns:
            None
        """
        self.__secret = settings.jwt_secret
        if not self.__secret:
            logger.warning("JWT_SECRET is not set; tokens stop working when the server restarts.")
            self.__secret = secrets.token_urlsafe(48)

    def create(self, username: str) -> str:
        """
        Create an access token for a user who has logged in.

        Parameters:
            username (str, required): The user name.

        Returns:
            str: The signed token, valid for JWT_EXPIRE_MINUTES.
        """
        expires = datetime.now(UTC) + timedelta(minutes=settings.jwt_expire_minutes)
        return jwt.encode({"sub": username, "exp": expires}, self.__secret, algorithm=JWT_ALGORITHM)

    def read(self, token: str) -> str | None:
        """
        Check a token's signature and expiry, and read the user name from it.

        Parameters:
            token (str, required): The token from the Authorization header.

        Returns:
            str | None: The user name, or None when the token is wrong or expired.
        """
        try:
            payload = jwt.decode(token, self.__secret, algorithms=[JWT_ALGORITHM], options={"require": ["sub", "exp"]})
        except jwt.InvalidTokenError:
            return None
        return payload["sub"]


password_hasher = PasswordHasher()
token_service = TokenService()
