# 06 — LearnFlow AI — PostgreSQL Database Schema (DDL)

- **Status:** Wave 0.6 — Draft
- **Version:** 0.1
- **Dependencies:** 06-DATABASE-ERD.md, ADR-003, ADR-006, ADR-013
- **Target:** Alembic migrations in `alembic/versions/`

## 1. Schema Overview

This document contains the complete DDL for the LearnFlow AI database. The schema is organized into 12 Alembic migration revisions (see ERD §6). All user-owned tables include `user_id` with PostgreSQL Row-Level Security (RLS) policies enforcing `user_id = current_setting('app.current_user_id')::uuid`.

**Naming Conventions:**
- Tables: `snake_case`, plural
- Columns: `snake_case`
- Primary keys: `id` (UUID, gen_random_uuid())
- Foreign keys: `{table}_id` (e.g., `user_id`, `source_id`)
- Indexes: `idx_{table}_{columns}` or `uk_{table}_{columns}` for unique
- Timestamps: `created_at`, `updated_at`, plus domain-specific (e.g., `completed_at`, `reviewed_at`)

**Extensions Required:**
```sql
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgvector";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";  -- for gen_random_uuid() if not using uuid-ossp
```

---

## 2. Core User & Auth Tables

### 2.1 users
```sql
CREATE TABLE users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    email text NOT NULL UNIQUE,
    full_name text,
    avatar_url text,
    timezone text NOT NULL DEFAULT 'UTC',
    locale text NOT NULL DEFAULT 'en-IN',
    weekly_time_budget_minutes int NOT NULL DEFAULT 300,
    learning_goals jsonb DEFAULT '[]'::jsonb,
    interests jsonb DEFAULT '[]'::jsonb,
    preferred_depth text NOT NULL DEFAULT 'standard' CHECK (preferred_depth IN ('summary', 'standard', 'deep')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    deleted_at timestamptz,
    is_active boolean NOT NULL DEFAULT true
);

CREATE INDEX idx_users_created_at ON users (created_at);
CREATE INDEX idx_users_deleted_at ON users (deleted_at) WHERE deleted_at IS NOT NULL;
```

### 2.2 subscriptions
```sql
CREATE TABLE subscriptions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan text NOT NULL CHECK (plan IN ('free', 'pro')),
    provider text NOT NULL CHECK (provider IN ('razorpay', 'stripe', 'manual')),
    provider_subscription_id text UNIQUE,
    provider_customer_id text,
    current_period_start timestamptz NOT NULL,
    current_period_end timestamptz NOT NULL,
    cancelled_at timestamptz,
    cancel_at_period_end boolean NOT NULL DEFAULT false,
    metadata jsonb DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_subscriptions_user_id ON subscriptions (user_id);
CREATE INDEX idx_subscriptions_provider_sub ON subscriptions (provider_subscription_id);
```

### 2.3 usage_meters
```sql
CREATE TABLE usage_meters (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    period_start date NOT NULL,
    period_end date NOT NULL,
    sources_imported int NOT NULL DEFAULT 0,
    storage_bytes bigint NOT NULL DEFAULT 0,
    ai_note_generations int NOT NULL DEFAULT 0,
    mind_maps_generated int NOT NULL DEFAULT 0,
    infographics_generated int NOT NULL DEFAULT 0,
    memory_cards_created int NOT NULL DEFAULT 0,
    active_recall_sessions int NOT NULL DEFAULT 0,
    application_exercises int NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, period_start, period_end)
);

CREATE INDEX idx_usage_meters_user_period ON usage_meters (user_id, period_start);
```

---

## 3. Knowledge Bank Tables

### 3.1 sources
```sql
CREATE TABLE sources (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type text NOT NULL CHECK (type IN ('youtube', 'pdf', 'text', 'markdown', 'audio', 'video')),
    title text NOT NULL,
    original_url text,
    s3_key text,
    s3_bucket text,
    file_size_bytes bigint,
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'extracting', 'embedding', 'ready', 'failed')),
    error_message text,
    language text NOT NULL DEFAULT 'en',
    duration_seconds int,
    metadata jsonb DEFAULT '{}'::jsonb,
    chunk_count int NOT NULL DEFAULT 0,
    embedding_model_version int REFERENCES embedding_versions(version),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz
);

CREATE INDEX idx_sources_user_id ON sources (user_id);
CREATE INDEX idx_sources_user_status ON sources (user_id, status);
CREATE INDEX idx_sources_user_created ON sources (user_id, created_at DESC);
CREATE INDEX idx_sources_user_type ON sources (user_id, type);
```

### 3.2 source_chunks
```sql
CREATE TABLE source_chunks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id uuid NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,  -- denormalized for RLS
    chunk_index int NOT NULL,
    content text NOT NULL,
    token_count int NOT NULL,
    fts_vector tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED,
    embedding_id uuid,  -- FK to embeddings, nullable
    metadata jsonb DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source_id, chunk_index)
);

CREATE INDEX idx_chunks_source_id ON source_chunks (source_id);
CREATE INDEX idx_chunks_user_id ON source_chunks (user_id);
CREATE INDEX idx_chunks_user_source ON source_chunks (user_id, source_id);
CREATE INDEX idx_chunks_fts ON source_chunks USING GIN (fts_vector);
```

### 3.3 embeddings
```sql
CREATE TABLE embeddings (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    chunk_id uuid NOT NULL UNIQUE REFERENCES source_chunks(id) ON DELETE CASCADE,
    embedding vector(1536) NOT NULL,  -- dimension from embedding_versions
    model_id text NOT NULL,
    dimension int NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_embeddings_model ON embeddings (model_id);
-- HNSW index created in migration 012_pgvector_setup
```

### 3.4 embedding_versions
```sql
CREATE TABLE embedding_versions (
    version int PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    model_id text NOT NULL,
    dimension int NOT NULL,
    distance_metric text NOT NULL DEFAULT 'cosine' CHECK (distance_metric IN ('cosine', 'l2', 'ip')),
    hnsw_params jsonb DEFAULT '{"m": 16, "ef_construction": 64}'::jsonb,
    is_active boolean NOT NULL DEFAULT false,
    activated_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Seed initial version (OpenAI text-embedding-3-small, 1536 dims)
INSERT INTO embedding_versions (model_id, dimension, distance_metric, is_active, activated_at)
VALUES ('text-embedding-3-small', 1536, 'cosine', true, now());
```

---

## 4. AI Knowledge Engine Tables

### 4.1 concepts
```sql
CREATE TABLE concepts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    source_id uuid REFERENCES sources(id) ON DELETE SET NULL,
    name text NOT NULL,
    definition text,
    description text,
    aliases jsonb DEFAULT '[]'::jsonb,
    relationships jsonb DEFAULT '{}'::jsonb,  -- {concept_id: "relation_type"}
    mastery_score numeric(3,2) NOT NULL DEFAULT 0.0 CHECK (mastery_score >= 0.0 AND mastery_score <= 1.0),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_concepts_user_id ON concepts (user_id);
CREATE INDEX idx_concepts_user_mastery ON concepts (user_id, mastery_score);
CREATE INDEX idx_concepts_user_name ON concepts (user_id, name);
CREATE INDEX idx_concepts_source_id ON concepts (source_id);
```

### 4.2 concept_source_links
```sql
CREATE TABLE concept_source_links (
    concept_id uuid NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    chunk_id uuid NOT NULL REFERENCES source_chunks(id) ON DELETE CASCADE,
    relevance numeric(3,2) NOT NULL DEFAULT 1.0 CHECK (relevance >= 0.0 AND relevance <= 1.0),
    PRIMARY KEY (concept_id, chunk_id)
);

CREATE INDEX idx_concept_links_chunk ON concept_source_links (chunk_id);
```

### 4.3 notes
```sql
CREATE TABLE notes (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    source_id uuid NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    title text NOT NULL,
    content_md text NOT NULL,
    version int NOT NULL DEFAULT 1,
    parent_note_id uuid REFERENCES notes(id) ON DELETE SET NULL,
    citations jsonb DEFAULT '{}'::jsonb,  -- {claim_id: chunk_id}
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_notes_user_id ON notes (user_id);
CREATE INDEX idx_notes_source_id ON notes (source_id);
CREATE INDEX idx_notes_user_updated ON notes (user_id, updated_at DESC);
```

---

## 5. Memory Coach Tables

### 5.1 memory_cards
```sql
CREATE TABLE memory_cards (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    concept_id uuid REFERENCES concepts(id) ON DELETE SET NULL,
    source_id uuid REFERENCES sources(id) ON DELETE SET NULL,
    chunk_id uuid REFERENCES source_chunks(id) ON DELETE SET NULL,
    card_type text NOT NULL DEFAULT 'basic' CHECK (card_type IN ('basic', 'cloze', 'reversed')),
    front_md text NOT NULL,
    back_md text NOT NULL,
    extra_data jsonb DEFAULT '{}'::jsonb,
    status text NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'learning', 'review', 'suspended', 'buried')),
    fsrs_stability bigint NOT NULL DEFAULT 0,  -- milliseconds * 1000 for precision
    fsrs_difficulty int NOT NULL DEFAULT 0 CHECK (fsrs_difficulty >= 0 AND fsrs_difficulty <= 10),
    fsrs_due timestamptz NOT NULL DEFAULT now(),
    fsrs_last_review timestamptz,
    fsrs_reps int NOT NULL DEFAULT 0,
    fsrs_lapses int NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_cards_user_id ON memory_cards (user_id);
CREATE INDEX idx_cards_user_due ON memory_cards (user_id, fsrs_due) WHERE status IN ('review', 'learning');
CREATE INDEX idx_cards_user_status ON memory_cards (user_id, status);
CREATE INDEX idx_cards_concept_id ON memory_cards (concept_id);
CREATE INDEX idx_cards_source_id ON memory_cards (source_id);
```

### 5.2 review_logs
```sql
CREATE TABLE review_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    card_id uuid NOT NULL REFERENCES memory_cards(id) ON DELETE CASCADE,
    rating int NOT NULL CHECK (rating IN (1, 2, 3, 4)),  -- 1=again, 2=hard, 3=good, 4=easy
    elapsed_ms int NOT NULL DEFAULT 0,
    reviewed_at timestamptz NOT NULL DEFAULT now(),
    fsrs_stability_before bigint,
    fsrs_difficulty_before int,
    fsrs_stability_after bigint,
    fsrs_difficulty_after int,
    fsrs_due_before timestamptz,
    fsrs_due_after timestamptz
);

CREATE INDEX idx_reviews_user_id ON review_logs (user_id);
CREATE INDEX idx_reviews_user_reviewed ON review_logs (user_id, reviewed_at DESC);
CREATE INDEX idx_reviews_card_id ON review_logs (card_id);
```

---

## 6. Study Coach Tables

### 6.1 study_plans
```sql
CREATE TABLE study_plans (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name text NOT NULL,
    description text,
    goals jsonb DEFAULT '[]'::jsonb,
    start_date timestamptz NOT NULL,
    end_date timestamptz,
    weekly_availability jsonb DEFAULT '{}'::jsonb,  -- {"mon": [{"start": "09:00", "end": "11:00"}]}
    session_duration_minutes int NOT NULL DEFAULT 30,
    status text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'paused', 'completed', 'archived')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_plans_user_id ON study_plans (user_id);
CREATE INDEX idx_plans_user_status ON study_plans (user_id, status);
CREATE INDEX idx_plans_user_start ON study_plans (user_id, start_date);
```

### 6.2 plan_items
```sql
CREATE TABLE plan_items (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    plan_id uuid NOT NULL REFERENCES study_plans(id) ON DELETE CASCADE,
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,  -- denormalized for RLS
    concept_id uuid REFERENCES concepts(id) ON DELETE SET NULL,
    source_id uuid REFERENCES sources(id) ON DELETE SET NULL,
    item_type text NOT NULL CHECK (item_type IN ('study', 'review', 'focus', 'break')),
    title text NOT NULL,
    description text,
    scheduled_start timestamptz NOT NULL,
    scheduled_end timestamptz NOT NULL,
    priority int NOT NULL DEFAULT 3 CHECK (priority >= 1 AND priority <= 5),
    status text NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'in_progress', 'completed', 'skipped', 'rescheduled')),
    actual_session_id uuid REFERENCES focus_sessions(id) ON DELETE SET NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_plan_items_plan_id ON plan_items (plan_id);
CREATE INDEX idx_plan_items_user_id ON plan_items (user_id);
CREATE INDEX idx_plan_items_user_scheduled ON plan_items (user_id, scheduled_start);
CREATE INDEX idx_plan_items_user_status ON plan_items (user_id, status);
```

### 6.3 focus_sessions
```sql
CREATE TABLE focus_sessions (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    plan_item_id uuid REFERENCES plan_items(id) ON DELETE SET NULL,
    concept_id uuid REFERENCES concepts(id) ON DELETE SET NULL,
    started_at timestamptz NOT NULL,
    ended_at timestamptz,
    planned_duration_minutes int,
    actual_duration_minutes int,
    session_type text NOT NULL DEFAULT 'free' CHECK (session_type IN ('pomodoro', 'deep_work', 'review', 'free')),
    metrics jsonb DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_sessions_user_id ON focus_sessions (user_id);
CREATE INDEX idx_sessions_user_started ON focus_sessions (user_id, started_at DESC);
CREATE INDEX idx_sessions_plan_item ON focus_sessions (plan_item_id);
```

---

## 7. Application Coach Tables (P1)

### 7.1 application_exercises
```sql
CREATE TABLE application_exercises (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    concept_id uuid NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    exercise_type text NOT NULL CHECK (exercise_type IN ('scenario', 'coding', 'essay', 'mcq', 'project', 'mindmap', 'infographic')),
    prompt_md text NOT NULL,
    rubric jsonb NOT NULL,  -- structured evaluation criteria
    difficulty text NOT NULL DEFAULT 'beginner' CHECK (difficulty IN ('beginner', 'applied', 'interview')),
    expected_answer_shape jsonb,  -- JSON schema for answer validation
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_exercises_user_id ON application_exercises (user_id);
CREATE INDEX idx_exercises_concept_id ON application_exercises (concept_id);
CREATE INDEX idx_exercises_user_type ON application_exercises (user_id, exercise_type);
```

### 7.2 exercise_attempts
```sql
CREATE TABLE exercise_attempts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    exercise_id uuid NOT NULL REFERENCES application_exercises(id) ON DELETE CASCADE,
    answer_md text NOT NULL,
    evaluation jsonb NOT NULL,  -- {scores: {}, feedback: "", passed: bool}
    mastery_delta numeric(4,3) DEFAULT 0.0,  -- concept mastery change
    attempted_at timestamptz NOT NULL DEFAULT now(),
    duration_seconds int
);

CREATE INDEX idx_attempts_user_id ON exercise_attempts (user_id);
CREATE INDEX idx_attempts_exercise_id ON exercise_attempts (exercise_id);
CREATE INDEX idx_attempts_user_attempted ON exercise_attempts (user_id, attempted_at DESC);
```

---

## 8. Analytics Tables

### 8.1 analytics_events
```sql
CREATE TABLE analytics_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    event_type text NOT NULL CHECK (event_type IN (
        'source_imported', 'note_generated', 'card_created', 'review_completed',
        'plan_created', 'session_completed', 'exercise_attempted', 'concept_mastery_changed'
    )),
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_analytics_user_id ON analytics_events (user_id);
CREATE INDEX idx_analytics_user_type ON analytics_events (user_id, event_type);
CREATE INDEX idx_analytics_user_occurred ON analytics_events (user_id, occurred_at DESC);
CREATE INDEX idx_analytics_type_occurred ON analytics_events (event_type, occurred_at);
```

### 8.2 concept_mastery_snapshots
```sql
CREATE TABLE concept_mastery_snapshots (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    concept_id uuid NOT NULL REFERENCES concepts(id) ON DELETE CASCADE,
    mastery_score numeric(3,2) NOT NULL CHECK (mastery_score >= 0.0 AND mastery_score <= 1.0),
    total_reviews int NOT NULL DEFAULT 0,
    successful_reviews int NOT NULL DEFAULT 0,
    snapshot_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_mastery_user_id ON concept_mastery_snapshots (user_id);
CREATE INDEX idx_mastery_user_concept ON concept_mastery_snapshots (user_id, concept_id);
CREATE INDEX idx_mastery_user_snapshot ON concept_mastery_snapshots (user_id, snapshot_at DESC);
```

---

## 9. Async Job Tables (ADR-006)

### 9.1 jobs
```sql
CREATE TABLE jobs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_type text NOT NULL CHECK (job_type IN (
        'ingest_extract', 'ingest_chunk', 'ingest_embed',
        'generate_notes', 'generate_cards', 'generate_mindmap', 'generate_infographic',
        'generate_exercise', 'generate_plan', 'reschedule',
        'webhook_process', 'sync_calendar', 'export_data', 'delete_account'
    )),
    status text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'processing', 'completed', 'failed', 'dead_letter')),
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    result jsonb,
    attempt int NOT NULL DEFAULT 0,
    max_attempts int NOT NULL DEFAULT 3,
    idempotency_key text NOT NULL UNIQUE,
    error_message text,
    locked_by text,
    locked_at timestamptz,
    queued_at timestamptz NOT NULL DEFAULT now(),
    started_at timestamptz,
    completed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_jobs_user_id ON jobs (user_id);
CREATE INDEX idx_jobs_user_status ON jobs (user_id, status);
CREATE INDEX idx_jobs_status_locked ON jobs (status, locked_at) WHERE status IN ('queued', 'processing');
CREATE INDEX idx_jobs_idempotency ON jobs (idempotency_key);
```

### 9.2 outbox_events
```sql
CREATE TABLE outbox_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id uuid NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    event_type text NOT NULL,
    payload jsonb NOT NULL,
    sent boolean NOT NULL DEFAULT false,
    send_attempts int NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    sent_at timestamptz
);

CREATE INDEX idx_outbox_sent_created ON outbox_events (sent, created_at) WHERE NOT sent;
CREATE INDEX idx_outbox_job_id ON outbox_events (job_id);
```

### 9.3 processed_events
```sql
CREATE TABLE processed_events (
    event_id text PRIMARY KEY,
    provider text NOT NULL CHECK (provider IN ('stripe', 'razorpay', 'google', 'notion', 'youtube', 'other')),
    user_id uuid REFERENCES users(id) ON DELETE SET NULL,
    event_type text NOT NULL,
    processed_at timestamptz NOT NULL DEFAULT now(),
    payload jsonb
);

CREATE INDEX idx_processed_user ON processed_events (user_id);
CREATE INDEX idx_processed_provider ON processed_events (provider);
CREATE INDEX idx_processed_processed_at ON processed_events (processed_at DESC);
```

---

## 10. Integration Tables (ADR-013, 05-MCP-INTEGRATION-SPEC)

### 10.1 integration_tokens
```sql
CREATE TABLE integration_tokens (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider text NOT NULL CHECK (provider IN ('google_drive', 'google_calendar', 'notion', 'youtube', 'other')),
    scopes_granted text NOT NULL,
    encrypted_access_token bytea NOT NULL,
    encrypted_refresh_token bytea NOT NULL,
    access_token_expires_at timestamptz NOT NULL,
    consent_id uuid NOT NULL REFERENCES consent_records(id) ON DELETE RESTRICT,
    key_version int NOT NULL DEFAULT 1,
    last_refreshed_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    revoked_at timestamptz,
    UNIQUE (user_id, provider)
);

CREATE INDEX idx_tokens_user_id ON integration_tokens (user_id);
CREATE INDEX idx_tokens_user_revoked ON integration_tokens (user_id, revoked_at) WHERE revoked_at IS NOT NULL;
```

### 10.2 consent_records
```sql
CREATE TABLE consent_records (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider text NOT NULL,
    scopes text NOT NULL,
    surface text NOT NULL CHECK (surface IN ('in-app', 'email', 'webhook')),
    granted_at timestamptz NOT NULL DEFAULT now(),
    withdrawn_at timestamptz,
    metadata jsonb DEFAULT '{}'::jsonb
);

CREATE INDEX idx_consent_user_id ON consent_records (user_id);
CREATE INDEX idx_consent_user_provider ON consent_records (user_id, provider);
```

---

## 11. Audit & Compliance Tables

### 11.1 audit_logs
```sql
CREATE TABLE audit_logs (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid REFERENCES users(id) ON DELETE SET NULL,
    action text NOT NULL,
    resource_type text NOT NULL,
    resource_id uuid,
    old_values jsonb,
    new_values jsonb,
    ip_hash text,
    user_agent_hash text,
    occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX idx_audit_user_id ON audit_logs (user_id);
CREATE INDEX idx_audit_resource ON audit_logs (resource_type, resource_id);
CREATE INDEX idx_audit_occurred ON audit_logs (occurred_at DESC);
CREATE INDEX idx_audit_action ON audit_logs (action);
```

### 11.2 deletion_certificates
```sql
CREATE TABLE deletion_certificates (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id uuid NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    reason text,
    deleted_counts jsonb NOT NULL DEFAULT '{}'::jsonb,
    requested_at timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    certificate_hash text NOT NULL
);

CREATE INDEX idx_deletion_user ON deletion_certificates (user_id);
```

---

## 12. RLS Policies (Applied in Migration 010)

```sql
-- Enable RLS on all user-owned tables
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage_meters ENABLE ROW LEVEL SECURITY;
ALTER TABLE sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE source_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE concepts ENABLE ROW LEVEL SECURITY;
ALTER TABLE notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE memory_cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE review_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE study_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE plan_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE focus_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE application_exercises ENABLE ROW LEVEL SECURITY;
ALTER TABLE exercise_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE concept_mastery_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE integration_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE consent_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE deletion_certificates ENABLE ROW LEVEL SECURITY;

-- Note: embedding_versions, embeddings, outbox_events, processed_events are NOT user-owned
-- embeddings is accessed via source_chunks (which has RLS)
-- outbox_events is accessed via jobs (which has RLS)

-- Create policy function
CREATE OR REPLACE FUNCTION rls_user_policy() RETURNS boolean AS $$
BEGIN
    RETURN current_setting('app.current_user_id', true)::uuid = user_id;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Apply policies (example for users table)
CREATE POLICY user_isolation ON users FOR ALL USING (rls_user_policy());
-- Repeat for all user-owned tables above
-- Shorthand: all user tables have identical policy: user_id = current_setting('app.current_user_id')::uuid
```

---

## 13. Key Indexes (Migration 011)

See ERD §4 for complete index list. Critical indexes for query performance:

```sql
-- Hybrid retrieval support
CREATE INDEX idx_chunks_fts ON source_chunks USING GIN (fts_vector);

-- Memory Coach due queue
CREATE INDEX idx_cards_user_due ON memory_cards (user_id, fsrs_due) WHERE status IN ('review', 'learning');

-- Job processing
CREATE INDEX idx_jobs_status_locked ON jobs (status, locked_at) WHERE status IN ('queued', 'processing');

-- Outbox relay
CREATE INDEX idx_outbox_sent_created ON outbox_events (sent, created_at) WHERE NOT sent;

-- Analytics time-series
CREATE INDEX idx_analytics_user_occurred ON analytics_events (user_id, occurred_at DESC);
```

---

## 14. pgvector Setup (Migration 012)

```sql
-- HNSW index for cosine similarity
CREATE INDEX idx_embeddings_hnsw ON embeddings
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

-- Ensure embedding_versions has active version
UPDATE embedding_versions SET is_active = true WHERE version = 1;
```

---

## 15. Triggers for updated_at

```sql
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END $$;

-- Apply to all tables with updated_at
CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION update_updated_at();
-- Repeat for: subscriptions, sources, concepts, notes, memory_cards, study_plans, plan_items,
-- application_exercises, jobs, integration_tokens, consent_records
```

---

## 16. Helper Functions

```sql
-- Set tenant context for RLS (called at start of each request/job transaction)
CREATE OR REPLACE FUNCTION set_tenant_context(p_user_id uuid)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    PERFORM set_config('app.current_user_id', p_user_id::text, true);
END $$;

-- Clear tenant context (called at end of transaction)
CREATE OR REPLACE FUNCTION clear_tenant_context()
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    PERFORM set_config('app.current_user_id', '', true);
END $$;

-- Get current tenant (for debugging)
CREATE OR REPLACE FUNCTION current_tenant()
RETURNS uuid LANGUAGE plpgsql AS $$
BEGIN
    RETURN current_setting('app.current_user_id', true)::uuid;
END $$;
```