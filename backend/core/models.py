"""ORM models for content served to users.

The first model is ``Question`` — the ingested BAMF catalog (issue #3). Later
issues add users, SRS state, attempts, etc. against the same ``Base``.
"""

from __future__ import annotations

from sqlalchemy import Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.db import Base


class Question(Base):
    """One catalog question (design §5).

    A question is uniquely identified by (``scope``, ``catalog_number``):
    ``scope`` is ``"general"`` for the 300 nationwide questions or a Bundesland
    code (BW, BY, …) for the 10 state-specific ones, whose numbers restart at 1.
    """

    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("scope", "catalog_number", name="uq_questions_scope_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    catalog_number: Mapped[int] = mapped_column(Integer, nullable=False)
    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    text_de: Mapped[str] = mapped_column(Text, nullable=False)
    # exactly four option strings; the correct one is options[correct_index]
    options: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    correct_index: Mapped[int] = mapped_column(Integer, nullable=False)
    topic: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # relative path under content/ (e.g. "images/general_021.png"); NULL = text-only
    image_path: Mapped[str | None] = mapped_column(String(128), nullable=True)
    image_credit: Mapped[str | None] = mapped_column(String(256), nullable=True)
    catalog_version: Mapped[str] = mapped_column(String(32), nullable=False)

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "catalog_number": self.catalog_number,
            "scope": self.scope,
            "text_de": self.text_de,
            "options": self.options,
            "correct_index": self.correct_index,
            "topic": self.topic,
            "image": self.image_path,
            "image_credit": self.image_credit,
            "catalog_version": self.catalog_version,
        }
