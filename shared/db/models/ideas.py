from enum import Enum
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy import (Column, Integer, BigInteger, String, Text, DateTime,
                        CheckConstraint, ForeignKey, Index, func)
from shared.db.models.base import Base


class IdeaStatus(str, Enum):
    WAIT = "wait"
    OPEN = "open"
    FAIL = "fail"
    CLOSED = "closed"


class IdeaPostStatus(str, Enum):
    WAIT = "wait"
    OPEN = "open"
    FAIL = "fail"


def status_values(enum_type: type[Enum]) -> list[str]:
    """Сохраняем нижний регистр значений для совместимости с запросами биржи."""
    return [member.value for member in enum_type]


def user_id():
    return Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)


def idea_id():
    return Column(Integer, ForeignKey("exchange_ideas.id", ondelete="CASCADE"), primary_key=True)


class Idea(Base):
    __tablename__ = "exchange_ideas"
    id = Column(Integer, primary_key=True)
    author = user_id()
    title = Column(String(100), nullable=False)
    body = Column(String(2000), nullable=False)
    token = Column(String(32), unique=True, nullable=False)
    created = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    status: Mapped[IdeaStatus] = mapped_column(
        SQLEnum(IdeaStatus, name="exchange_idea_status", values_callable=status_values, validate_strings=True),
        server_default=IdeaStatus.WAIT.value,
        nullable=False,
    )
    selected = Column(Integer, ForeignKey("projects.id", ondelete="SET NULL"))
    selected_post: Mapped[int | None] = mapped_column(
        ForeignKey("exchange_posts.id", name="fk_idea_solution", use_alter=True, ondelete="SET NULL")
    )
    __table_args__ = (CheckConstraint("selected IS NULL OR selected_post IS NULL",
                                      name="ck_idea_one_solution"),
                      Index("ix_exchange_status", "status", "id"),
                      Index("ix_exchange_author", "author", "id"))


class IdeaPost(Base):
    __tablename__ = "exchange_posts"
    id = Column(Integer, primary_key=True)
    idea = Column(Integer, ForeignKey("exchange_ideas.id", ondelete="CASCADE"), nullable=False)
    author = user_id()
    kind = Column(Text, nullable=False)
    body = Column(String(1000), nullable=False)
    token = Column(String(32), unique=True, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    status: Mapped[IdeaPostStatus] = mapped_column(
        SQLEnum(IdeaPostStatus, name="exchange_post_status", values_callable=status_values, validate_strings=True),
        server_default=IdeaPostStatus.WAIT.value,
        nullable=False,
    )
    __table_args__ = (CheckConstraint("kind IN ('note','link')"),
                      Index("ix_exchange_posts", "idea", "kind", "status", "id"))


class IdeaVote(Base):
    __tablename__ = "exchange_votes"
    idea = idea_id()
    voter = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    value = Column(Integer, CheckConstraint("value IN (-1,1)"), nullable=False)


class IdeaWork(Base):
    __tablename__ = "exchange_work"
    idea = idea_id()
    developer = Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)


class IdeaProject(Base):
    __tablename__ = "exchange_projects"
    project = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True)
    idea = Column(Integer, ForeignKey("exchange_ideas.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )


class IdeaRecommendation(Base):
    """Проект из каталога, предложенный как решение пользователем биржи."""
    __tablename__ = "exchange_recommendations"
    idea = idea_id()
    project = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True, index=True)
    suggested_by = Column(BigInteger, ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
