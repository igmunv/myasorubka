from datetime import date as DateType

from sqlalchemy import BigInteger, Date, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from shared.db.models.base import Base


class UserActivity(Base):
    __tablename__ = "user_activity"

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True
    )

    date: Mapped[DateType] = mapped_column(
        Date,
        primary_key=True,
        index=True
    )