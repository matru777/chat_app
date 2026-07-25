import uuid
import enum
from datetime import datetime
from sqlalchemy import ForeignKey, DateTime, String, Enum as SQLEnum
from sqlalchemy.sql import func
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base

class ActionItemStatus(str, enum.Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"

class ActionItem(Base):
    __tablename__ = "action_items"
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True)
    owner: Mapped[str] = mapped_column(String(255), nullable=True)
    task: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[ActionItemStatus] = mapped_column(SQLEnum(ActionItemStatus), default=ActionItemStatus.PENDING, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())