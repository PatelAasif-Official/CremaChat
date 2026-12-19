"""Read and save chat sessions: the FastAPI routes and the Gradio UI both use this."""

import uuid
from datetime import datetime

from sqlalchemy import select

from backend.database import ChatSession, SessionLocal, lock_for_write

NEW_CHAT_TITLE = "New chat"
TITLE_LENGTH = 60
MAX_SESSIONS = 100


class ChatStore:
    """
    Chat sessions in the database, always scoped to one user, so a user only sees and
    changes their own chats. Like chat_memory.py in Crema, but with an explicit
    "new chat" record and a title.
    """

    def create_session(self, user: str, hyderabadi: bool = False) -> ChatSession:
        """
        Create an empty chat session.

        Parameters:
            user (str, required): The owner.
            hyderabadi (bool, optional): The chat's Hyderabadi mode. Default False.

        Returns:
            ChatSession: The new record, with no messages yet.
        """
        now = datetime.now()
        chat = ChatSession(
            id=f"chat-{uuid.uuid4().hex}",
            user=user,
            title=NEW_CHAT_TITLE,
            session_started=now,
            updated_at=now,
            chat_memory=[],
            hyderabadi=hyderabadi,
        )
        with SessionLocal.begin() as db:
            db.add(chat)
        return chat

    def list_sessions(self, user: str) -> list[ChatSession]:
        """
        The user's chats, most recently used first.

        Parameters:
            user (str, required): The owner.

        Returns:
            list[ChatSession]: At most MAX_SESSIONS chats.
        """
        query = (
            select(ChatSession)
            .where(ChatSession.user == user)
            .order_by(ChatSession.updated_at.desc())
            .limit(MAX_SESSIONS)
        )
        with SessionLocal() as db:
            return list(db.scalars(query))

    def get_session(self, session_id: str, user: str) -> ChatSession | None:
        """
        One chat, only when it belongs to the user.

        Parameters:
            session_id (str, required): The chat id.
            user (str, required): The owner.

        Returns:
            ChatSession | None: The chat, or None when it does not exist or is someone else's.
        """
        with SessionLocal() as db:
            chat = db.get(ChatSession, session_id)
        return chat if chat and chat.user == user else None

    def latest_session(self, user: str) -> ChatSession | None:
        """
        The chat the user used last, to continue where they left off.

        Parameters:
            user (str, required): The owner.

        Returns:
            ChatSession | None: The chat, or None when the user has no chats.
        """
        sessions = self.list_sessions(user)
        return sessions[0] if sessions else None

    def set_hyderabadi(self, session_id: str, user: str, hyderabadi: bool) -> bool:
        """
        Save the chat's Hyderabadi mode, so the chat opens with it next time.

        Parameters:
            session_id (str, required): The chat id.
            user (str, required): The owner.
            hyderabadi (bool, required): The new mode.

        Returns:
            bool: False when the chat does not exist or belongs to another user.
        """
        with SessionLocal.begin() as db:
            lock_for_write(db)
            chat = db.get(ChatSession, session_id, with_for_update=True)
            if not chat or chat.user != user:
                return False
            chat.hyderabadi = hyderabadi
        return True

    def delete_session(self, session_id: str, user: str) -> bool:
        """
        Delete one chat with all its messages. It cannot be undone.

        Parameters:
            session_id (str, required): The chat id.
            user (str, required): The owner.

        Returns:
            bool: False when the chat does not exist or belongs to another user.
        """
        with SessionLocal.begin() as db:
            lock_for_write(db)
            chat = db.get(ChatSession, session_id, with_for_update=True)
            if not chat or chat.user != user:
                return False
            db.delete(chat)
        return True

    def add_exchange(
        self, session_id: str, user: str, question: str, answer: str, hyderabadi: bool | None = None
    ) -> ChatSession:
        """
        Save one question and its answer to the chat. The first question becomes
        the chat's title.

        Parameters:
            session_id (str, required): The chat id.
            user (str, required): The owner.
            question (str, required): The user's message.
            answer (str, required): The assistant's reply.
            hyderabadi (bool | None, optional): The mode the reply was made in; saved on
                the chat. Default None, which keeps the chat's mode.

        Returns:
            ChatSession: The updated chat.

        Raises:
            LookupError: When the chat does not exist or belongs to another user.
        """
        with SessionLocal.begin() as db:
            # Two tabs on the same chat must not overwrite each other's messages.
            lock_for_write(db)
            chat = db.get(ChatSession, session_id, with_for_update=True)
            if not chat or chat.user != user:
                raise LookupError(f"Chat {session_id} not found")

            # A new list (not .append) so SQLAlchemy sees that the JSON column changed.
            chat.chat_memory = [
                *chat.chat_memory,
                {"role": "user", "content": question},
                {"role": "assistant", "content": answer},
            ]
            if chat.title == NEW_CHAT_TITLE:
                chat.title = self.__make_title(question)
            if hyderabadi is not None:
                chat.hyderabadi = hyderabadi
            chat.updated_at = datetime.now()
        return chat

    def __make_title(self, question: str) -> str:
        """
        A short chat title from the first question, on one line.

        Parameters:
            question (str, required): The user's first message.

        Returns:
            str: At most TITLE_LENGTH characters, for example "How do I create a Sales Or…".
        """
        title = " ".join(question.split())
        return title if len(title) <= TITLE_LENGTH else f"{title[: TITLE_LENGTH - 1]}…"


chat_store = ChatStore()
