from sqlalchemy.orm import Mapped, mapped_column, relationship
from shared.db.models.base import Base
from shared.db.models.project import Project, Category, SubCategory
from sqlalchemy import BigInteger, DateTime, Date, ForeignKey, Integer, Text, UniqueConstraint, func, Enum as SQLEnum
import datetime, enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from shared.db.models.project import Project


class BattleStatus(str, enum.Enum):
    DRAFT = "draft" # собран, но не опубликован
    ACTIVE = "active" # идет
    FINISHED = "finished" # завершен


class Battle(Base):
    __tablename__ = "battles"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)

    review_post_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    poll_post_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    status: Mapped[BattleStatus] = mapped_column(
        SQLEnum(BattleStatus), 
        default=BattleStatus.DRAFT, 
        nullable=False
    )
    
    theme: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    published_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    ends_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    category_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("categories.id"), nullable=False
    )

    sub_category_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("sub_categories.id"), nullable=True
    )

    category: Mapped["Category"] = relationship(foreign_keys=[category_id])
    sub_category: Mapped["SubCategory"] = relationship(foreign_keys=[sub_category_id])

    __table_args__ = (
        UniqueConstraint("number", name="uq_battles_number"),
    )

    project_links: Mapped[list["BattleProject"]] = relationship(
        back_populates="battle",
        cascade="all, delete-orphan",
        order_by="BattleProject.position"
    )


class BattleProject(Base):
    __tablename__ = "battle_projects"

    battle_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("battles.id", ondelete="CASCADE"), primary_key=True
    )
    project_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("projects.id", ondelete="RESTRICT"), primary_key=True
    )

    position: Mapped[int] = mapped_column(Integer, nullable=False)

    battle: Mapped["Battle"] = relationship(back_populates="project_links")
    project: Mapped["Project"] = relationship(back_populates="battle_links")


class BattleWinner(Base):
    __tablename__ = "battle_winners"

    battle_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("battles.id", ondelete="CASCADE"), primary_key=True
    )
    project_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("projects.id", ondelete="RESTRICT"), primary_key=True
    )

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, server_default=func.now())

    project: Mapped["Project"] = relationship()