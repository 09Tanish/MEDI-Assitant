"""Tables that let several instances share their work and survive a restart (audit package 6).

* knowledge_vectors: the vector index of the medical sources, in place of the ChromaDB directory.
* chat_sessions, chat_session_conversations: the memory of the anonymous chat (preventvital/chatmemory/models.py).
* conversations, messages: the release record of a reply; times in double precision (PostgreSQL REAL loses minutes).
* stored_files: uploaded reports, when they are not kept on a disk.

Start-up does not fill the vector index: run `flask --app app preventvital knowledge reindex` once after this migration.

Revision ID: 0022
Revises: 0021
Create Date: 2026-12-24
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None
REAL_TIMES = (("conversations", "created_at"), ("conversations", "updated_at"), ("messages", "created_at"))


def upgrade() -> None:
    op.create_table(
        "knowledge_vectors",
        sa.Column("space", sa.String(80), nullable=False),
        sa.Column("collection", sa.String(24), nullable=False),
        sa.Column("chunk_id", sa.String(32), nullable=False),
        sa.Column("doc_key", sa.String(120), nullable=False),
        sa.Column("organization", sa.String(120), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("stamp", sa.BigInteger(), nullable=False),
        sa.Column("vector", sa.LargeBinary(), nullable=False),
        sa.PrimaryKeyConstraint("space", "collection", "chunk_id", name="pk_knowledge_vectors"),
    )
    op.create_index("ix_knowledge_vectors_stamp", "knowledge_vectors", ["space", "collection", "stamp"])
    op.create_index("ix_knowledge_vectors_doc_key", "knowledge_vectors", ["doc_key"])

    op.create_table(
        "stored_files",
        sa.Column("key", sa.String(32), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key", name="pk_stored_files"),
    )
    op.create_table(
        "chat_sessions",
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("key_hash", name="pk_chat_sessions"),
    )
    op.create_index("ix_chat_sessions_expires_at", "chat_sessions", ["expires_at"])
    op.create_table(
        "chat_session_conversations",
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("conversation_id", sa.String(32), nullable=False),
        sa.Column("head", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["key_hash"], ["chat_sessions.key_hash"], ondelete="CASCADE",
                                name="fk_chat_session_conversations_key_hash_chat_sessions"),
        sa.PrimaryKeyConstraint("key_hash", "conversation_id", name="pk_chat_session_conversations"),
    )
    bind = op.get_bind()
    # The original chat added this column itself to the SQLite files that it opened.
    if "refs" not in {c["name"] for c in sa.inspect(bind).get_columns("messages")}:
        op.add_column("messages", sa.Column("refs", sa.Text(), nullable=True))
    if bind.dialect.name == "postgresql":
        for table, column in REAL_TIMES:
            op.alter_column(table, column, type_=sa.Double(), existing_nullable=False)


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table, column in REAL_TIMES:
            op.alter_column(table, column, type_=sa.REAL(), existing_nullable=False)
    # messages.refs stays: the release before this one adds it by itself and needs it to withhold unreviewed replies.
    op.drop_table("chat_session_conversations")
    op.drop_index("ix_chat_sessions_expires_at", table_name="chat_sessions")
    op.drop_table("chat_sessions")
    op.drop_table("stored_files")
    op.drop_index("ix_knowledge_vectors_doc_key", table_name="knowledge_vectors")
    op.drop_index("ix_knowledge_vectors_stamp", table_name="knowledge_vectors")
    op.drop_table("knowledge_vectors")
