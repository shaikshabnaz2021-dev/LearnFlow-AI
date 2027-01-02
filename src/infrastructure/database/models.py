# LearnFlow AI - Database Models
# SQLAlchemy 2.x models matching Alembic migrations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    LargeBinary,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.shared.database import Base


class User(Base):
    """User model - core identity."""

    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    full_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    timezone: Mapped[str] = mapped_column(Text, nullable=False, server_default="UTC")
    locale: Mapped[str] = mapped_column(Text, nullable=False, server_default="en-IN")
    weekly_time_budget_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="300"
    )
    learning_goals: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text("'[]'::jsonb")
    )
    interests: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text("'[]'::jsonb")
    )
    preferred_depth: Mapped[str] = mapped_column(Text, nullable=False, server_default="standard")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")

    # Relationships
    subscriptions: Mapped[list["Subscription"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    usage_meters: Mapped[list["UsageMeter"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    sources: Mapped[list["Source"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    concepts: Mapped[list["Concept"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    notes: Mapped[list["Note"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    memory_cards: Mapped[list["MemoryCard"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    review_logs: Mapped[list["ReviewLog"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    study_plans: Mapped[list["StudyPlan"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    plan_items: Mapped[list["PlanItem"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    focus_sessions: Mapped[list["FocusSession"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    application_exercises: Mapped[list["ApplicationExercise"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    exercise_attempts: Mapped[list["ExerciseAttempt"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    analytics_events: Mapped[list["AnalyticsEvent"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    concept_mastery_snapshots: Mapped[list["ConceptMasterySnapshot"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    jobs: Mapped[list["Job"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    integration_tokens: Mapped[list["IntegrationToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    consent_records: Mapped[list["ConsentRecord"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[list["AuditLog"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    deletion_certificate: Mapped[Optional["DeletionCertificate"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_users_created_at", "created_at"),
        Index(
            "idx_users_deleted_at", "deleted_at", postgresql_where=text("deleted_at IS NOT NULL")
        ),
    )


class Subscription(Base):
    """User subscription model."""

    __tablename__ = "subscriptions"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    plan: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    provider_subscription_id: Mapped[str | None] = mapped_column(Text, nullable=True, unique=True)
    provider_customer_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_at_period_end: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    metadata: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'{}'::jsonb"))  # type: ignore[misc]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="subscriptions")

    __table_args__ = (
        Index("idx_subscriptions_user_id", "user_id"),
        Index("idx_subscriptions_provider_sub", "provider_subscription_id"),
        CheckConstraint("plan IN ('free', 'pro')", name="ck_subscriptions_plan"),
        CheckConstraint(
            "provider IN ('razorpay', 'stripe', 'manual')", name="ck_subscriptions_provider"
        ),
    )


class UsageMeter(Base):
    """Usage meter for plan limits."""

    __tablename__ = "usage_meters"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sources_imported: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    storage_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    ai_note_generations: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    mind_maps_generated: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    infographics_generated: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    memory_cards_created: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    active_recall_sessions: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    application_exercises: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="usage_meters")

    __table_args__ = (
        UniqueConstraint(
            "user_id", "period_start", "period_end", name="uk_usage_meters_user_period"
        ),
        Index("idx_usage_meters_user_period", "user_id", "period_start"),
    )


class Source(Base):
    """Learning source model."""

    __tablename__ = "sources"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    type: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    original_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    s3_bucket: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="queued")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(Text, nullable=False, server_default="en")
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metadata: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'{}'::jsonb"))  # type: ignore[misc]
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    embedding_model_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="sources")
    chunks: Mapped[list["SourceChunk"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )
    notes: Mapped[list["Note"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )
    concepts: Mapped[list["Concept"]] = relationship(
        back_populates="source", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_sources_user_id", "user_id"),
        Index("idx_sources_user_status", "user_id", "status"),
        Index("idx_sources_user_created", "user_id", text("created_at DESC")),
        Index("idx_sources_user_type", "user_id", "type"),
        CheckConstraint(
            "type IN ('youtube', 'pdf', 'text', 'markdown', 'audio', 'video', 'web')",
            name="ck_sources_type",
        ),
        CheckConstraint(
            "status IN ('queued', 'extracting', 'embedding', 'ready', 'failed')",
            name="ck_sources_status",
        ),
    )


class SourceChunk(Base):
    """Source text chunk model."""

    __tablename__ = "source_chunks"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    token_count: Mapped[int] = mapped_column(Integer, nullable=False)
    embedding_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    metadata: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'{}'::jsonb"))  # type: ignore[misc]
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    source: Mapped["Source"] = relationship(back_populates="chunks")
    embedding: Mapped[Optional["Embedding"]] = relationship(back_populates="chunk")
    user: Mapped["User"] = relationship(foreign_keys="[SourceChunk.user_id]")

    __table_args__ = (
        UniqueConstraint("source_id", "chunk_index", name="uk_chunks_source_index"),
        Index("idx_chunks_source_id", "source_id"),
        Index("idx_chunks_user_id", "user_id"),
        Index("idx_chunks_user_source", "user_id", "source_id"),
        # FTS vector created in migration 011
    )


class Embedding(Base):
    """Vector embedding model."""

    __tablename__ = "embeddings"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    chunk_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("source_chunks.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    embedding: Mapped[list[float]] = mapped_column(Vector(), nullable=False)
    model_id: Mapped[str] = mapped_column(Text, nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    chunk: Mapped["SourceChunk"] = relationship(back_populates="embedding")

    __table_args__ = (Index("idx_embeddings_model", "model_id"),)


class Embedding768(Base):
    """768-dim embedding storage for nomic-embed-text (additive; legacy rows untouched)."""

    __tablename__ = "embeddings_768"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    chunk_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("source_chunks.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    embedding: Mapped[list[float]] = mapped_column(Vector(768), nullable=False)
    model_id: Mapped[str] = mapped_column(Text, nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    chunk: Mapped["SourceChunk"] = relationship()

    __table_args__ = (
        Index("idx_embeddings_768_model", "model_id"),
        CheckConstraint("dimension = 768", name="ck_embeddings_768_dimension"),
    )


class EmbeddingVersion(Base):
    """Embedding model version tracking."""

    __tablename__ = "embedding_versions"

    version: Mapped[int] = mapped_column(
        Integer,
        Identity(always=True),
        primary_key=True,
    )
    model_id: Mapped[str] = mapped_column(Text, nullable=False)
    dimension: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_metric: Mapped[str] = mapped_column(Text, nullable=False, server_default="cosine")
    hnsw_params: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text('\'{"m": 16, "ef_construction": 64}\'::jsonb')
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "distance_metric IN ('cosine', 'l2', 'ip')", name="ck_embedding_versions_distance"
        ),
    )


class Concept(Base):
    """Extracted concept model."""

    __tablename__ = "concepts"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    definition: Mapped[str | None] = mapped_column(Text, nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty_level: Mapped[str | None] = mapped_column(
        Text, nullable=True, server_default="beginner"
    )
    prerequisites: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text("'[]'::jsonb")
    )
    learning_objectives: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text("'[]'::jsonb")
    )
    tags: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'[]'::jsonb"))
    aliases: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'[]'::jsonb"))
    relationships: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text("'{}'::jsonb")
    )
    mastery_score: Mapped[float] = mapped_column(
        Numeric(3, 2), nullable=False, server_default="0.0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="concepts")
    source: Mapped[Optional["Source"]] = relationship(back_populates="concepts")
    source_links: Mapped[list["ConceptSourceLink"]] = relationship(
        back_populates="concept", cascade="all, delete-orphan"
    )
    memory_cards: Mapped[list["MemoryCard"]] = relationship(
        back_populates="concept", cascade="all, delete-orphan"
    )
    application_exercises: Mapped[list["ApplicationExercise"]] = relationship(
        back_populates="concept", cascade="all, delete-orphan"
    )
    mastery_snapshots: Mapped[list["ConceptMasterySnapshot"]] = relationship(
        back_populates="concept", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_concepts_user_id", "user_id"),
        Index("idx_concepts_user_mastery", "user_id", "mastery_score"),
        Index("idx_concepts_user_name", "user_id", "name"),
        Index("idx_concepts_source_id", "source_id"),
        CheckConstraint(
            "mastery_score >= 0.0 AND mastery_score <= 1.0", name="ck_concepts_mastery_score"
        ),
    )


class ConceptSourceLink(Base):
    """Link between concept and source chunk."""

    __tablename__ = "concept_source_links"

    concept_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    chunk_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("source_chunks.id", ondelete="CASCADE"),
        primary_key=True,
    )
    relevance: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False, server_default="1.0")

    concept: Mapped["Concept"] = relationship(back_populates="source_links")

    __table_args__ = (
        Index("idx_concept_links_chunk", "chunk_id"),
        CheckConstraint("relevance >= 0.0 AND relevance <= 1.0", name="ck_concept_links_relevance"),
    )


class Note(Base):
    """User-editable note model."""

    __tablename__ = "notes"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    source_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    content_md: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    parent_note_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("notes.id", ondelete="SET NULL"),
        nullable=True,
    )
    citations: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text("'{}'::jsonb")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="notes")
    source: Mapped["Source"] = relationship(back_populates="notes")
    parent_note: Mapped[Optional["Note"]] = relationship(
        back_populates="child_notes", remote_side="Note.id"
    )
    child_notes: Mapped[list["Note"]] = relationship(back_populates="parent_note")

    __table_args__ = (
        Index("idx_notes_user_id", "user_id"),
        Index("idx_notes_source_id", "source_id"),
        Index("idx_notes_user_updated", "user_id", text("updated_at DESC")),
    )


class MemoryCard(Base):
    """Memory card for spaced repetition."""

    __tablename__ = "memory_cards"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    concept_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    chunk_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("source_chunks.id", ondelete="SET NULL"),
        nullable=True,
    )
    card_type: Mapped[str] = mapped_column(Text, nullable=False, server_default="basic")
    front_md: Mapped[str] = mapped_column(Text, nullable=False)
    back_md: Mapped[str] = mapped_column(Text, nullable=False)
    extra_data: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="new")
    fsrs_stability: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    fsrs_difficulty: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    fsrs_due: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    fsrs_last_review: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    fsrs_reps: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    fsrs_lapses: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    fsrs_scheduled_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="memory_cards")
    concept: Mapped[Optional["Concept"]] = relationship(back_populates="memory_cards")
    reviews: Mapped[list["ReviewLog"]] = relationship(
        back_populates="card", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_cards_user_id", "user_id"),
        Index(
            "idx_cards_user_due",
            "user_id",
            "fsrs_due",
            postgresql_where=text("status IN ('review', 'learning')"),
        ),
        Index("idx_cards_user_status", "user_id", "status"),
        Index("idx_cards_concept_id", "concept_id"),
        Index("idx_cards_source_id", "source_id"),
        CheckConstraint("card_type IN ('basic', 'cloze', 'reversed')", name="ck_cards_card_type"),
        CheckConstraint(
            "status IN ('new', 'learning', 'review', 'suspended', 'buried')", name="ck_cards_status"
        ),
        CheckConstraint(
            "fsrs_difficulty >= 0 AND fsrs_difficulty <= 10", name="ck_cards_fsrs_difficulty"
        ),
    )


class ReviewLog(Base):
    """Review log for FSRS algorithm."""

    __tablename__ = "review_logs"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    card_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("memory_cards.id", ondelete="CASCADE"),
        nullable=False,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    elapsed_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    reviewed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    fsrs_stability_before: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    fsrs_difficulty_before: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fsrs_stability_after: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    fsrs_difficulty_after: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fsrs_due_before: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fsrs_due_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="review_logs")
    card: Mapped["MemoryCard"] = relationship(back_populates="reviews")

    __table_args__ = (
        Index("idx_reviews_user_id", "user_id"),
        Index("idx_reviews_user_reviewed", "user_id", text("reviewed_at DESC")),
        Index("idx_reviews_card_id", "card_id"),
        CheckConstraint("rating IN (1, 2, 3, 4)", name="ck_reviews_rating"),
    )


class StudyPlan(Base):
    """Study plan model."""

    __tablename__ = "study_plans"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    goals: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'[]'::jsonb"))
    start_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    weekly_availability: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text("'{}'::jsonb")
    )
    session_duration_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default="30"
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="study_plans")
    items: Mapped[list["PlanItem"]] = relationship(
        back_populates="plan", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_plans_user_id", "user_id"),
        Index("idx_plans_user_status", "user_id", "status"),
        Index("idx_plans_user_start", "user_id", "start_date"),
        CheckConstraint(
            "status IN ('active', 'paused', 'completed', 'archived')", name="ck_plans_status"
        ),
    )


class PlanItem(Base):
    """Study plan item model."""

    __tablename__ = "plan_items"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    plan_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("study_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    concept_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="SET NULL"),
        nullable=True,
    )
    source_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("sources.id", ondelete="SET NULL"),
        nullable=True,
    )
    item_type: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheduled_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    scheduled_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, server_default="3")
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="planned")
    actual_session_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "focus_sessions.id",
            ondelete="SET NULL",
            name="fk_plan_items_actual_session_id",
            use_alter=True,
        ),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    plan: Mapped["StudyPlan"] = relationship(back_populates="items")
    user: Mapped["User"] = relationship(back_populates="plan_items")
    session: Mapped[Optional["FocusSession"]] = relationship(
        "FocusSession",
        foreign_keys="[PlanItem.actual_session_id]",
        primaryjoin="PlanItem.actual_session_id == FocusSession.id",
        overlaps="plan_item",
    )

    __table_args__ = (
        Index("idx_plan_items_plan_id", "plan_id"),
        Index("idx_plan_items_user_id", "user_id"),
        Index("idx_plan_items_user_scheduled", "user_id", "scheduled_start"),
        Index("idx_plan_items_user_status", "user_id", "status"),
        CheckConstraint(
            "item_type IN ('study', 'review', 'focus', 'break')", name="ck_plan_items_type"
        ),
        CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed', 'skipped', 'rescheduled')",
            name="ck_plan_items_status",
        ),
        CheckConstraint("priority >= 1 AND priority <= 5", name="ck_plan_items_priority"),
    )


class FocusSession(Base):
    """Focus session model."""

    __tablename__ = "focus_sessions"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    plan_item_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "plan_items.id",
            ondelete="SET NULL",
            name="fk_focus_sessions_plan_item_id",
        ),
        nullable=True,
    )
    concept_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="SET NULL"),
        nullable=True,
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    planned_duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actual_duration_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    session_type: Mapped[str] = mapped_column(Text, nullable=False, server_default="free")
    metrics: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="focus_sessions")
    plan_item: Mapped[Optional["PlanItem"]] = relationship(
        "PlanItem",
        foreign_keys="[FocusSession.plan_item_id]",
        primaryjoin="FocusSession.plan_item_id == PlanItem.id",
        overlaps="session",
    )

    __table_args__ = (
        Index("idx_sessions_user_id", "user_id"),
        Index("idx_sessions_user_started", "user_id", text("started_at DESC")),
        Index("idx_sessions_plan_item", "plan_item_id"),
        CheckConstraint(
            "session_type IN ('pomodoro', 'deep_work', 'review', 'free')", name="ck_sessions_type"
        ),
    )


class ApplicationExercise(Base):
    """Application exercise model (P1)."""

    __tablename__ = "application_exercises"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    concept_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="CASCADE"),
        nullable=False,
    )
    exercise_type: Mapped[str] = mapped_column(Text, nullable=False)
    prompt_md: Mapped[str] = mapped_column(Text, nullable=False)
    rubric: Mapped[dict] = mapped_column(JSON, nullable=False)
    difficulty: Mapped[str] = mapped_column(Text, nullable=False, server_default="beginner")
    expected_answer_shape: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="application_exercises")
    concept: Mapped["Concept"] = relationship(back_populates="application_exercises")
    attempts: Mapped[list["ExerciseAttempt"]] = relationship(
        back_populates="exercise", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_exercises_user_id", "user_id"),
        Index("idx_exercises_concept_id", "concept_id"),
        Index("idx_exercises_user_type", "user_id", "exercise_type"),
        CheckConstraint(
            "exercise_type IN ('scenario', 'coding', 'essay', 'mcq', 'project', 'mindmap', 'infographic')",
            name="ck_exercises_type",
        ),
        CheckConstraint(
            "difficulty IN ('beginner', 'applied', 'interview')", name="ck_exercises_difficulty"
        ),
    )


class ExerciseAttempt(Base):
    """Exercise attempt model (P1)."""

    __tablename__ = "exercise_attempts"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    exercise_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("application_exercises.id", ondelete="CASCADE"),
        nullable=False,
    )
    answer_md: Mapped[str] = mapped_column(Text, nullable=False)
    evaluation: Mapped[dict] = mapped_column(JSON, nullable=False)
    mastery_delta: Mapped[float] = mapped_column(
        Numeric(4, 3), nullable=False, server_default="0.0"
    )
    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    user: Mapped["User"] = relationship(back_populates="exercise_attempts")
    exercise: Mapped["ApplicationExercise"] = relationship(back_populates="attempts")

    __table_args__ = (
        Index("idx_attempts_user_id", "user_id"),
        Index("idx_attempts_exercise_id", "exercise_id"),
        Index("idx_attempts_user_attempted", "user_id", text("attempted_at DESC")),
    )


class AnalyticsEvent(Base):
    """Analytics event model."""

    __tablename__ = "analytics_events"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'{}'::jsonb"))
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="analytics_events")

    __table_args__ = (
        Index("idx_analytics_user_id", "user_id"),
        Index("idx_analytics_user_type", "user_id", "event_type"),
        Index("idx_analytics_user_occurred", "user_id", text("occurred_at DESC")),
        Index("idx_analytics_type_occurred", "event_type", "occurred_at"),
        CheckConstraint(
            "event_type IN ('source_imported', 'note_generated', 'card_created', 'review_completed', "
            "'plan_created', 'session_completed', 'exercise_attempted', 'concept_mastery_changed')",
            name="ck_analytics_event_type",
        ),
    )


class ConceptMasterySnapshot(Base):
    """Concept mastery snapshot for analytics."""

    __tablename__ = "concept_mastery_snapshots"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    concept_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="CASCADE"),
        nullable=False,
    )
    mastery_score: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False)
    total_reviews: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    successful_reviews: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    snapshot_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="concept_mastery_snapshots")
    concept: Mapped["Concept"] = relationship(back_populates="mastery_snapshots")

    __table_args__ = (
        Index("idx_mastery_user_id", "user_id"),
        Index("idx_mastery_user_concept", "user_id", "concept_id"),
        Index("idx_mastery_user_snapshot", "user_id", text("snapshot_at DESC")),
        CheckConstraint("mastery_score >= 0.0 AND mastery_score <= 1.0", name="ck_mastery_score"),
    )


class Job(Base):
    """Async job model."""

    __tablename__ = "jobs"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_type: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default="queued")
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'{}'::jsonb"))
    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="3")
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    locked_by: Mapped[str | None] = mapped_column(Text, nullable=True)
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    queued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="jobs")
    outbox_events: Mapped[list["OutboxEvent"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_jobs_user_id", "user_id"),
        Index("idx_jobs_user_status", "user_id", "status"),
        Index(
            "idx_jobs_status_locked",
            "status",
            "locked_at",
            postgresql_where=text("status IN ('queued', 'processing')"),
        ),
        Index("idx_jobs_idempotency", "idempotency_key"),
        UniqueConstraint("idempotency_key", name="uk_jobs_idempotency_key"),
        CheckConstraint(
            "job_type IN ('ingest_extract', 'ingest_chunk', 'ingest_embed', 'generate_notes', "
            "'generate_cards', 'generate_mindmap', 'generate_infographic', 'generate_exercise', "
            "'generate_plan', 'reschedule', 'webhook_process', 'sync_calendar', 'export_data', 'delete_account')",
            name="ck_jobs_job_type",
        ),
        CheckConstraint(
            "status IN ('queued', 'processing', 'completed', 'failed', 'dead_letter')",
            name="ck_jobs_status",
        ),
    )


class OutboxEvent(Base):
    """Outbox event for reliable publishing."""

    __tablename__ = "outbox_events"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    job_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    sent: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    send_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    job: Mapped["Job"] = relationship(back_populates="outbox_events")

    __table_args__ = (
        Index("idx_outbox_sent_created", "sent", "created_at", postgresql_where=text("NOT sent")),
        Index("idx_outbox_job_id", "job_id"),
    )


class ProcessedEvent(Base):
    """Processed webhook events for idempotency."""

    __tablename__ = "processed_events"

    event_id: Mapped[str] = mapped_column(Text, primary_key=True)
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(Text, nullable=False)
    processed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    payload: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    user: Mapped[Optional["User"]] = relationship(foreign_keys="[ProcessedEvent.user_id]")

    __table_args__ = (
        Index("idx_processed_user", "user_id"),
        Index("idx_processed_provider", "provider"),
        Index("idx_processed_processed_at", text("processed_at DESC")),
        CheckConstraint(
            "provider IN ('stripe', 'razorpay', 'google', 'notion', 'youtube', 'other')",
            name="ck_processed_provider",
        ),
    )


class ConsentRecord(Base):
    """User consent record for integrations."""

    __tablename__ = "consent_records"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    scopes: Mapped[str] = mapped_column(Text, nullable=False)
    surface: Mapped[str] = mapped_column(Text, nullable=False)
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata: Mapped[dict] = mapped_column(JSON, nullable=False, server_default=text("'{}'::jsonb"))  # type: ignore[misc]

    user: Mapped["User"] = relationship(back_populates="consent_records")
    integration_tokens: Mapped[list["IntegrationToken"]] = relationship(back_populates="consent")

    __table_args__ = (
        Index("idx_consent_user_id", "user_id"),
        Index("idx_consent_user_provider", "user_id", "provider"),
        CheckConstraint("surface IN ('in-app', 'email', 'webhook')", name="ck_consent_surface"),
    )


class IntegrationToken(Base):
    """Encrypted integration tokens (OAuth)."""

    __tablename__ = "integration_tokens"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    provider: Mapped[str] = mapped_column(Text, nullable=False)
    scopes_granted: Mapped[str] = mapped_column(Text, nullable=False)
    encrypted_access_token: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    encrypted_refresh_token: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    access_token_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    consent_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("consent_records.id", ondelete="RESTRICT"),
        nullable=False,
    )
    key_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    last_refreshed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="integration_tokens")
    consent: Mapped["ConsentRecord"] = relationship(back_populates="integration_tokens")

    __table_args__ = (
        Index("idx_tokens_user_id", "user_id"),
        Index(
            "idx_tokens_user_revoked",
            "user_id",
            "revoked_at",
            postgresql_where=text("revoked_at IS NOT NULL"),
        ),
        UniqueConstraint("user_id", "provider", name="uk_tokens_user_provider"),
        CheckConstraint(
            "provider IN ('google_drive', 'google_calendar', 'notion', 'youtube', 'other')",
            name="ck_tokens_provider",
        ),
    )


class AuditLog(Base):
    """Audit log for security and compliance."""

    __tablename__ = "audit_logs"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(Text, nullable=False)
    resource_type: Mapped[str] = mapped_column(Text, nullable=False)
    resource_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    old_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    new_values: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    ip_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_agent_hash: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    user: Mapped[Optional["User"]] = relationship(back_populates="audit_logs")

    __table_args__ = (
        Index("idx_audit_user_id", "user_id"),
        Index("idx_audit_resource", "resource_type", "resource_id"),
        Index("idx_audit_occurred", text("occurred_at DESC")),
        Index("idx_audit_action", "action"),
    )


class DeletionCertificate(Base):
    """Account deletion certificate."""

    __tablename__ = "deletion_certificates"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
    )
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    deleted_counts: Mapped[dict] = mapped_column(
        JSON, nullable=False, server_default=text("'{}'::jsonb")
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    certificate_hash: Mapped[str] = mapped_column(Text, nullable=False)

    user: Mapped["User"] = relationship(back_populates="deletion_certificate")

    __table_args__ = (Index("idx_deletion_user", "user_id"),)
