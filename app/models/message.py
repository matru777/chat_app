import uuid
from datetime import datetime
from sqlalchemy import ForeignKey, DateTime, Text, Index, CheckConstraint, Computed
from sqlalchemy.sql import func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, TSVECTOR
from typing import Optional

from app.core.database import Base

class Message(Base):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    
    channel_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("channels.id", ondelete="CASCADE"), nullable=True)
    direct_conversation_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("direct_conversations.id", ondelete="CASCADE"), nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    parent_message_id: Mapped[Optional[uuid.UUID]] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), nullable=True, index=True)
    edited_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    search_vector: Mapped[Optional[str]] = mapped_column(
        TSVECTOR, 
        Computed("to_tsvector('english', content)", persisted=True)
    )

    __table_args__ = (
        # Fast cursor pagination for channels
        Index("idx_channel_created_at", "channel_id", "created_at"),
        # Fast cursor pagination for DMs
        Index("idx_dm_created_at", "direct_conversation_id", "created_at"),
        #GIN INDEX
        Index("idx_message_search", "search_vector", postgresql_using="gin"),
        # GUARANTEE Data Integrity: A message must have ONE destination, never both, never neither.
        CheckConstraint(
            '(channel_id IS NOT NULL AND direct_conversation_id IS NULL) OR (channel_id IS NULL AND direct_conversation_id IS NOT NULL)',
            name='chk_message_destination'
        ),
    )
