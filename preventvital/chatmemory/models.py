"""
Tables behind the anonymous chat.

`chat_sessions` and `chat_session_conversations` hold what a browser session has said for at most six hours after its last
use. The rows are found by a digest of the random session number in the visitor's signed cookie, and the text is encrypted
twice: with a key made from that number, then with the data keys. Whoever has the database and the data keys still cannot
read a session without the visitor's cookie. `conversations` and `messages` are the older tables for chats that a visitor
chose to save.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import REAL, CheckConstraint, Double, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from ..core.crypto import EncryptedText
from ..core.db import UTCDateTime
from ..core.models import Base

SECONDS: Any = Double().with_variant(REAL(), "sqlite")       # seconds since 1970; REAL has double precision in SQLite only


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    key_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    content: Mapped[str] = mapped_column(EncryptedText(), nullable=False)       # profile and the save setting
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False, index=True)


class ChatSessionConversation(Base):
    __tablename__ = "chat_session_conversations"

    key_hash: Mapped[str] = mapped_column(String(64), ForeignKey("chat_sessions.key_hash", ondelete="CASCADE"),
                                          primary_key=True)
    conversation_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    head: Mapped[str] = mapped_column(EncryptedText(), nullable=False)          # title, times, number of messages
    body: Mapped[str] = mapped_column(EncryptedText(), nullable=False)          # messages and remembered symptoms


class SavedConversation(Base):
    __tablename__ = "conversations"
    __table_args__ = (Index("idx_conv_owner", "owner"),)

    id: Mapped[str] = mapped_column(Text(), primary_key=True)
    owner: Mapped[str] = mapped_column(Text(), nullable=False)
    title: Mapped[str] = mapped_column(Text(), nullable=False)
    created_at: Mapped[float] = mapped_column(SECONDS, nullable=False)
    updated_at: Mapped[float] = mapped_column(SECONDS, nullable=False)


class SavedMessage(Base):
    __tablename__ = "messages"
    __table_args__ = (CheckConstraint("role IN ('user', 'bot')", name="role"), Index("idx_msg_conv", "conversation_id"))

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conversation_id: Mapped[str] = mapped_column(Text(), ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(Text(), nullable=False)
    content: Mapped[str] = mapped_column(Text(), nullable=False)
    created_at: Mapped[float] = mapped_column(SECONDS, nullable=False)
    refs: Mapped[str | None] = mapped_column(Text())      # the reviewed entries a reply used; NULL = unknown


ENCRYPTED_COLUMNS: dict[Any, tuple[str, ...]] = {ChatSession: ("content",), ChatSessionConversation: ("head", "body")}      # the visitor's own key stays inside
