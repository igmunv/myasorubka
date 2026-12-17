from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import BigInteger, String, ForeignKey, DateTime, func, Text, Enum as SQLEnum, Integer, Boolean
from shared.db.models.base import Base
from datetime import datetime
import enum
from typing import TYPE_CHECKING


class ActivityLevels(str, enum.Enum):
    HIGH = "high"      # Высокая активность
    MEDIUM = "medium"  # Средняя активность
    LOW = "low"        # Низкая активность


class ChatCategory(Base):
    __tablename__ = "chat_categories"

    id: Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(Text, nullable=False)
    desc: Mapped[str] = mapped_column(Text, nullable=False)
    
    chats: Mapped[list["Chat"]] = relationship(
        secondary="chat_category_association",
        back_populates="categories"
    )


class Chat(Base):
    __tablename__ = "chats"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

    name: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        unique=True
    )

    # Отдельная таблица с категориями чата, т.к может быть несколько категорий у одного чата

    language: Mapped[str] = mapped_column(
            Text, 
            default="русский", 
            nullable=False
        )

    self_promo_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    members_count: Mapped[int] = mapped_column(Integer, nullable=False)

    activity_level: Mapped[ActivityLevels] = mapped_column(
            SQLEnum(ActivityLevels),
            default=ActivityLevels.MEDIUM,
            nullable=False
        )

    last_checked_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    categories: Mapped[list["ChatCategory"]] = relationship(
        secondary="chat_category_association",
        back_populates="chats"
    )


class ChatCategoryAssociation(Base):
    __tablename__ = "chat_category_association"

    chat_id: Mapped[int] = mapped_column(
        ForeignKey("chats.id", ondelete="CASCADE"),
        primary_key=True
    )

    category_id: Mapped[int] = mapped_column(
        ForeignKey("chat_categories.id", ondelete="CASCADE"),
        primary_key=True
    )