"""SQLAlchemy models for users and parent-child relations."""

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.config import utc_now
from app.core.database import Base


class User(Base):
    """Registered wearable wearer, parent/tutor, or caregiver."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    dni: Mapped[str | None] = mapped_column(String(32), unique=True, nullable=True)
    birth_date: Mapped[date] = mapped_column(Date, nullable=False)
    diseases: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    sports: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)

    @property
    def age(self) -> int:
        """Calculate current age dynamically from birth_date."""
        today = date.today()
        return (
            today.year
            - self.birth_date.year
            - ((today.month, today.day) < (self.birth_date.month, self.birth_date.day))
        )


class UserRelation(Base):
    """Many-to-many link between parents/tutors and supervised children/patients."""

    __tablename__ = "user_relations"
    __table_args__ = (
        UniqueConstraint("parent_id", "child_id", name="uq_user_relations_parent_child"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    parent_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    child_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utc_now)
