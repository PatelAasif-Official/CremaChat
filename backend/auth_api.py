"""REST API for accounts and login, under /api/auth, and the check that protects the other routes."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from backend.config import settings
from backend.security import token_service
from backend.user_store import UsernameTaken, user_store

router = APIRouter(prefix="/api/auth", tags=["Login"])
# tokenUrl makes the Authorize button in /docs log in through this route.
bearer_token = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


class RegisterIn(BaseModel):
    """A new account."""

    # strip_whitespace: spaces around a name are removed before its length is checked.
    # The password is not stripped; it can start or end with a space.
    first_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    last_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    username: str = Field(pattern=r"^[a-z0-9_.-]{3,40}$", description="3 to 40 of: a-z 0-9 _ . -")
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    """An account, without its password."""

    # Read the fields from User rows, not only from dicts.
    model_config = ConfigDict(from_attributes=True)

    username: str
    first_name: str
    last_name: str
    created_at: datetime


class TokenOut(BaseModel):
    """An access token, in the OAuth2 shape."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


def current_user(token: Annotated[str, Depends(bearer_token)]) -> str:
    """
    The user of this request, from the "Authorization: Bearer <token>" header. Routes
    that need a login use it as a dependency: user: str = Depends(current_user).

    Parameters:
        token (str, required): The JWT, read from the header by FastAPI.

    Returns:
        str: The user name. 401 when the token is missing, wrong or expired, or the
        user no longer exists.
    """
    username = token_service.read(token)
    if not username or not user_store.get_user(username):
        raise HTTPException(401, "Log in again.", headers={"WWW-Authenticate": "Bearer"})
    return username


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn):
    """
    Create an account. The password is stored as a hash.

    Endpoint: POST /api/auth/register

    Parameters:
        body (RegisterIn, required): {"first_name": "Asif", "last_name": "Patel",
            "username": "asif", "password": "..."}.
            first_name: 1 to 60 characters; last_name: 1 to 60 characters;
            username: 3 to 40 of a-z 0-9 _ . -; password: 8 to 128 characters.

    Returns:
        UserOut: {"username", "first_name", "last_name", "created_at"}. 409 when the
        user name is taken.
    """
    try:
        return user_store.create_user(body.username, body.password, body.first_name, body.last_name)
    except UsernameTaken as error:
        raise HTTPException(409, "This user name is taken.") from error


@router.post("/login", response_model=TokenOut)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()]):
    """
    Log in and get a JWT access token. Send it with each request to the chat API
    as the header "Authorization: Bearer <token>".

    Endpoint: POST /api/auth/login

    Parameters:
        form (OAuth2PasswordRequestForm, required): Form fields username and password
            (application/x-www-form-urlencoded, not JSON).

    Returns:
        TokenOut: {"access_token", "token_type": "bearer", "expires_in": seconds}.
        401 when the user name or password is wrong.
    """
    if not user_store.authenticate(form.username, form.password):
        raise HTTPException(401, "Wrong user name or password.", headers={"WWW-Authenticate": "Bearer"})
    return TokenOut(
        access_token=token_service.create(form.username),
        expires_in=settings.jwt_expire_minutes * 60,
    )


@router.get("/me", response_model=UserOut)
def me(username: Annotated[str, Depends(current_user)]):
    """
    The account of the token, to check that a token works.

    Endpoint: GET /api/auth/me

    Parameters:
        username (str, required): Set by FastAPI from the token.

    Returns:
        UserOut: {"username", "first_name", "last_name", "created_at"}.
    """
    return user_store.get_user(username)
