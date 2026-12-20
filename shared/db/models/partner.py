from sqlalchemy import Boolean, Integer, String, Text, true
from sqlalchemy.orm import Mapped, mapped_column

from shared.db.models.base import Base


class Partner(Base):
    """Партнёры Мясорубки, участвующие в продвижении проектов."""

    __tablename__ = "partners"

    id: Mapped[int] = mapped_column(primary_key=True)

    # Название партнёра, отображаемое на кнопке.
    name: Mapped[str] = mapped_column(String(100), nullable=False)

    # Ссылка на канал, сайт или другой ресурс партнёра.
    url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)

    # Чем меньше значение, тем выше располагается партнёр.
    position: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default="0",
    )

    # Позволяет скрыть партнёра без удаления записи.
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=true(),
    )