"""
VITA conversation storage (Phase 10). Owner-scoped; every piece of content is encrypted.

vita_conversations   one conversation: encrypted title, timestamps, retention deadline. Exists ONLY while the user
                     holds `conversation_memory` consent; withdrawing that consent deletes every row.
vita_messages        one turn (user question or VITA response). `content` is the encrypted JSON of the text and the
                     structured response, including any of the user's own values that were shown. Deleted with its
                     conversation.

Nothing here is written to the shared medical knowledge index: conversations are never indexed, embedded or used as
retrieval sources.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from ..core.crypto import EncryptedJSON, EncryptedText
from ..core.db import UTCDateTime, utcnow
from ..core.models import Base, OwnedMixin, new_id


class VitaConversation(OwnedMixin, Base):
    __tablename__ = "vita_conversations"
    __table_args__ = (Index("ix_vita_conversations_user_updated", "user_id", "updated_at"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(EncryptedText(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)


class VitaMessage(OwnedMixin, Base):
    __tablename__ = "vita_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user','assistant')", name="role"),
        Index("ix_vita_messages_conversation_created", "conversation_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    conversation_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("vita_conversations.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[dict] = mapped_column(EncryptedJSON(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow, nullable=False)


ENCRYPTED_COLUMNS = {VitaConversation: ("title",), VitaMessage: ("content",)}
