import enum

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from shared.db.models.base import Base


class SectionName(str, enum.Enum):
    # Главное меню
    PROFILE = "profile"
    SETTINGS = "settings"
    CATALOG = "catalog"

    # Каталог
    IDEAS = "ideas"
    PROJECTS = "projects"
    MENTORSHIP = "mentorship"
    PARTNERS = "partners"
    CHATS = "chats"
    BATTLES = "battles"


class SectionClick(Base):
    __tablename__ = "section_clicks"

    id: Mapped[int] = mapped_column(
        BigInteger,
        primary_key=True,
        autoincrement=True,
    )

    section: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        index=True,
    )

    role: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        index=True,
    )