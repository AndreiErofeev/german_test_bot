"""ORM models for content served to users.

``Question`` is the ingested BAMF catalog (issue #3). ``User`` and ``Attempt``
(issue #5) add onboarding + practice-loop state against the same ``Base``.
``SrsState`` (issue #7) adds SM-2-lite spaced-repetition state per
(user, question); see backend.core.srs for the transition math. ``ExamSession``
(issue #9) holds the timed mock-exam state; see backend.core.exam.
``QuestionMark`` (issue #32) adds a parallel, user-owned bookmark per
(user, question); see backend.core.marks - never read by SRS selection.
"""

from __future__ import annotations

from datetime import date, datetime, time

import sqlalchemy as sa
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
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


class User(Base):
    """A Telegram user's onboarding + monetization state (design §5).

    ``ui_lang``, ``translation_lang``, ``bundesland`` are ``None`` until the
    matching onboarding step (issue #5) completes; a fully-onboarded user has
    all three set. Premium/trial/reminder columns are added now (defaulted
    off/null) so the issues that use them (premium, tutor, reminders) don't
    need their own migrations later.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    tg_user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, unique=True, index=True)

    # Onboarding (issue #5): None until that step is answered.
    ui_lang: Mapped[str | None] = mapped_column(String(8), nullable=True)
    translation_lang: Mapped[str | None] = mapped_column(String(8), nullable=True)
    bundesland: Mapped[str | None] = mapped_column(String(16), nullable=True)

    # Per-user toggle for the practice question's translation blockquote
    # (issue #6); defaults on, independent of `translation_lang`.
    show_translations: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )

    # Auto-mark behaviour (issue #32) for the user-owned QuestionMark set:
    # both default on (owner decision - matches the incumbent's own
    # first-run recommendation and makes the marked list self-populate so
    # it's discoverable). Applied by backend.core.marks.apply_auto_mark.
    auto_mark_wrong: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )
    auto_unmark_correct: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=sa.true()
    )
    # Mini App page background colour key (backend.api.routes.settings
    # BG_COLORS); NULL = the Telegram theme background.
    bg_color: Mapped[str | None] = mapped_column(String(16), nullable=True)

    # Monetization / v1.5+ (issues #10+): unused by issue #5, defaulted off/null.
    is_premium: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa.false()
    )
    premium_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    tutor_trial_used: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    # Nullable = opt-out (issue #13 reminders). Wall-clock time, interpreted
    # in Europe/Berlin (see backend.core.reminders) - not UTC.
    reminder_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    # Berlin calendar date the reminder last actually sent on (issue #13);
    # NULL = never sent. Makes "already sent today" restart-safe without any
    # in-memory schedule - the scheduler only reads/writes this column.
    reminder_last_sent_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Instant the one-tap reminder offer (issue #20) was sent, NULL = never
    # offered. Stamped at send time (not answer time) so a declined or
    # ignored offer never repeats - see backend.core.reminders.should_offer_reminder.
    reminder_offered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Message id of the one live bot practice question (QA 2026-10-02 #1,
    # #3); NULL = none open. Only a tap on this message records an answer,
    # and claiming it is an atomic UPDATE (backend.bot.handlers.practice).
    practice_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )


class Attempt(Base):
    """One answered question (design §5).

    ``mode`` is ``"practice"`` for this issue; exam mode (issue #9) reuses the
    same table with ``mode="exam"``. An exam attempt also carries its
    ``exam_session_id``: there is one row per exam question, and a changed
    exam answer updates that row in place.
    """

    __tablename__ = "attempts"
    __table_args__ = (
        UniqueConstraint(
            "exam_session_id", "question_id", name="uq_attempts_exam_session_question"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="practice")
    chosen_option: Mapped[int] = mapped_column(Integer, nullable=False)
    is_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    answered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), index=True
    )
    # NULL for practice and for exam attempts saved before this column existed.
    exam_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("exam_sessions.id", ondelete="SET NULL"), nullable=True
    )


class QuestionTranslation(Base):
    """A translated question stem + options for one (question, lang) (issue #4b).

    Sourced from content/translations.json. German is not a language here —
    it's the original text on Question.text_de.
    """

    __tablename__ = "question_translations"
    __table_args__ = (
        UniqueConstraint("question_id", "lang", name="uq_question_translations_question_lang"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lang: Mapped[str] = mapped_column(String(8), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # exactly four translated option strings, same order as Question.options
    options: Mapped[list[str]] = mapped_column(JSONB, nullable=False)


class Explanation(Base):
    """The "why" + a memorization hint for one (question, lang) (issue #4b).

    Sourced from content/explanations.json. Unlike QuestionTranslation, ``de``
    is a valid lang here (the explanation is written for German learners).
    """

    __tablename__ = "explanations"
    __table_args__ = (
        UniqueConstraint("question_id", "lang", name="uq_explanations_question_lang"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lang: Mapped[str] = mapped_column(String(8), nullable=False)
    why: Mapped[str] = mapped_column(Text, nullable=False)
    hint: Mapped[str] = mapped_column(Text, nullable=False)


class SrsState(Base):
    """Per-(user, question) SM-2-lite spaced-repetition state (issue #7).

    Written by ``backend.core.srs.record_review`` after every practice
    answer; read by ``backend.core.practice_selection`` to pick due reviews.
    A missing row for a (user, question) pair means "never reviewed".
    """

    __tablename__ = "srs_state"
    __table_args__ = (
        UniqueConstraint("user_id", "question_id", name="uq_srs_state_user_question"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    ease: Mapped[float] = mapped_column(Float, nullable=False, default=2.5, server_default="2.5")
    interval_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    reps: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class QuestionMark(Base):
    """A user's manual bookmark on one question (issue #32).

    Parallel to, and entirely independent of, ``SrsState``: a mark is a
    user-owned, user-controlled set, never read by
    ``backend.core.practice_selection.pick_next_question`` or written by
    ``backend.core.srs.record_review``. Auto-mark/auto-unmark on a practice
    answer (``backend.core.marks.apply_auto_mark``) is a separate concern
    that happens to also touch this table.
    """

    __tablename__ = "question_marks"
    __table_args__ = (
        UniqueConstraint("user_id", "question_id", name="uq_question_marks_user_question"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Feedback(Base):
    """One `/feedback` or Mini App feedback-form submission (issue #12,
    design §5). Every row is also best-effort posted live to the private
    admin group (``FEEDBACK_CHAT_ID``, see backend.core.feedback) - a
    posting failure never loses the row, since the DB commit happens first.
    ``status`` distinguishes new from answered; v1 ships no status-management
    UI. A user's Reply to a support answer is stored here too (see
    backend.core.support).
    """

    __tablename__ = "feedback"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    text: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[str | None] = mapped_column(String(160), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="new", server_default="new"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class ExamSession(Base):
    """One timed mock-exam attempt (issue #9, design §5).

    All exam state lives here (not in memory) so an in-progress exam survives
    a bot restart: ``question_ids`` is the ordered 33-question draw,
    ``answers`` accumulates as the user taps (key = question index as a
    string, value = chosen option), and ``score``/``passed``/``finished_at``
    stay ``None`` until ``backend.core.exam.finalize_exam`` runs (on the 33rd
    answer, on expiry, or lazily on the next `/exam`/answer touching a
    session past its time limit).
    """

    __tablename__ = "exam_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    bundesland: Mapped[str] = mapped_column(String(16), nullable=False)
    question_ids: Mapped[list[int]] = mapped_column(JSONB, nullable=False)
    answers: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default="{}")
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Message id of the newest bot question of this exam; NULL = none sent.
    # A resend on /exam resume removes that message's buttons first (QA
    # 2026-10-02 #6c), so only one copy is live (backend.bot.handlers.exam).
    question_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)


class SupportThread(Base):
    """Routing for support replies: a bot message (in the admin group, or a
    support answer in a user's DM) -> the Telegram user it concerns. Routing
    only, no text: the admin group itself is the record. Keyed by chat too,
    because Telegram message ids are unique per chat only.
    See backend.core.support.
    """

    __tablename__ = "support_threads"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    message_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    tg_user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class AdSlot(Base):
    """One ad slot, set by the owner in the admin menu. No row = slot off.
    The image (Mini App slots only) is stored as bytes; ``image_hash`` is
    its sha256 hex and goes into the public image URL.
    See backend.core.ads.
    """

    __tablename__ = "ad_slots"

    slot: Mapped[str] = mapped_column(String(32), primary_key=True)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    link_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    image: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)
    image_content_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    image_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=sa.false()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
