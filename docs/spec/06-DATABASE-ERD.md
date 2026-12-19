# 06 — LearnFlow AI — Database Entity Relationship Diagram

- **Status:** Wave 0.6 — Draft
- **Version:** 0.1
- **Dependencies:** PRD v0.4, ADR-003, ADR-006, ADR-013, 03-SYSTEM-ARCHITECTURE, 04-AI-RAG-ARCHITECTURE, 05-MCP-INTEGRATION-SPEC, 14-AGENT-SKILLS-CATALOG

## 1. ER Diagram (Mermaid)

```mermaid
erDiagram
    %% ==================== CORE USER & AUTH ====================
    USERS {
        uuid id PK "PK, Cognito sub"
        text email UK "unique, not null"
        text full_name
        text avatar_url
        text timezone "default 'UTC'"
        text locale "default 'en-IN'"
        int weekly_time_budget_minutes "default 300"
        jsonb learning_goals "structured goals"
        jsonb interests "topic tags"
        text preferred_depth "summary|standard|deep"
        timestamp created_at "not null, default now()"
        timestamp updated_at "not null, default now()"
        timestamp deleted_at "soft delete"
        bool is_active "default true"
    }

    SUBSCRIPTIONS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        text plan "free|pro"
        text provider "razorpay|stripe|manual"
        text provider_subscription_id UK
        text provider_customer_id
        timestamp current_period_start
        timestamp current_period_end
        timestamp cancelled_at
        bool cancel_at_period_end "default false"
        jsonb metadata "provider-specific"
        timestamp created_at
        timestamp updated_at
    }

    USAGE_METERS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        date period_start "not null"
        date period_end "not null"
        int sources_imported "default 0"
        int storage_bytes "default 0"
        int ai_note_generations "default 0"
        int mind_maps_generated "default 0"
        int infographics_generated "default 0"
        int memory_cards_created "default 0"
        int active_recall_sessions "default 0"
        int application_exercises "default 0"
        timestamp created_at
        timestamp updated_at
    }

    %% ==================== KNOWLEDGE BANK ====================
    SOURCES {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        text type "youtube|pdf|text|markdown|audio|video"
        text title "not null"
        text original_url
        text s3_key "raw artifact key"
        text s3_bucket
        bigint file_size_bytes
        text status "queued|extracting|embedding|ready|failed"
        text error_message
        text language "default 'en'"
        int duration_seconds
        jsonb metadata "channel, author, tags, etc."
        int chunk_count "default 0"
        int embedding_model_version "FK to embedding_versions"
        timestamp created_at
        timestamp updated_at
        timestamp completed_at
    }

    SOURCE_CHUNKS {
        uuid id PK
        uuid source_id FK "cascade delete"
        uuid user_id FK "RLS: user_id = current_user (denormalized for RLS)"
        int chunk_index "not null"
        text content "not null"
        int token_count "not null"
        tsvector fts_vector "generated from content"
        uuid embedding_id FK "nullable, pgvector"
        jsonb metadata "page, timestamp, speaker, etc."
        timestamp created_at
    }

    EMBEDDINGS {
        uuid id PK
        uuid chunk_id FK "unique, cascade delete"
        vector embedding "pgvector, dimension per model"
        text model_id "not null"
        int dimension "not null"
        timestamp created_at
    }

    EMBEDDING_VERSIONS {
        int version PK "auto-increment"
        text model_id "not null"
        int dimension "not null"
        text distance_metric "cosine|l2|ip"
        jsonb hnsw_params "m, ef_construction"
        bool is_active "default false"
        timestamp activated_at
        timestamp created_at
    }

    CONCEPTS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        uuid source_id FK "nullable, set null on delete"
        text name "not null"
        text definition
        text description
        jsonb aliases "alternative names"
        jsonb relationships "related concept IDs + relation type"
        float mastery_score "0.0-1.0, updated by FSRS/application"
        timestamp created_at
        timestamp updated_at
    }

    CONCEPT_SOURCE_LINKS {
        uuid concept_id FK
        uuid chunk_id FK
        float relevance "0.0-1.0"
        PK (concept_id, chunk_id)
    }

    NOTES {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        uuid source_id FK "cascade delete"
        text title "not null"
        text content_md "not null"
        int version "default 1"
        uuid parent_note_id FK "self-ref for versions"
        jsonb citations "chunk_id -> claim mapping"
        timestamp created_at
        timestamp updated_at
    }

    %% ==================== MEMORY COACH ====================
    MEMORY_CARDS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        uuid concept_id FK "nullable, set null on delete"
        uuid source_id FK "nullable"
        uuid chunk_id FK "nullable"
        text card_type "basic|cloze|reversed"
        text front_md "not null"
        text back_md "not null"
        jsonb extra_data "cloze deletions, hints, etc."
        text status "new|learning|review|suspended|buried"
        int fsrs_stability "milliseconds * 1000"
        int fsrs_difficulty "0-10 scaled"
        timestamp fsrs_due "not null"
        timestamp fsrs_last_review
        int fsrs_reps "default 0"
        int fsrs_lapses "default 0"
        timestamp created_at
        timestamp updated_at
    }

    REVIEW_LOGS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        uuid card_id FK "cascade delete"
        int rating "1=again, 2=hard, 3=good, 4=easy"
        int elapsed_ms "review duration"
        timestamp reviewed_at "not null, default now()"
        int fsrs_stability_before
        int fsrs_difficulty_before
        int fsrs_stability_after
        int fsrs_difficulty_after
        timestamp fsrs_due_before
        timestamp fsrs_due_after
    }

    %% ==================== STUDY COACH ====================
    STUDY_PLANS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        text name "not null"
        text description
        jsonb goals "structured learning goals"
        timestamp start_date "not null"
        timestamp end_date "nullable"
        jsonb weekly_availability "dow -> [time_ranges]"
        int session_duration_minutes "default 30"
        text status "active|paused|completed|archived"
        timestamp created_at
        timestamp updated_at
    }

    PLAN_ITEMS {
        uuid id PK
        uuid plan_id FK "cascade delete"
        uuid user_id FK "RLS: user_id = current_user (denormalized)"
        uuid concept_id FK "nullable"
        uuid source_id FK "nullable"
        text item_type "study|review|focus|break"
        text title "not null"
        text description
        timestamp scheduled_start "not null"
        timestamp scheduled_end "not null"
        int priority "1-5"
        text status "planned|in_progress|completed|skipped|rescheduled"
        uuid actual_session_id FK "nullable, links to focus_sessions"
        timestamp created_at
        timestamp updated_at
    }

    FOCUS_SESSIONS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        uuid plan_item_id FK "nullable"
        uuid concept_id FK "nullable"
        timestamp started_at "not null"
        timestamp ended_at
        int planned_duration_minutes
        int actual_duration_minutes
        text session_type "pomodoro|deep_work|review|free"
        jsonb metrics "distractions, breaks, quality"
        timestamp created_at
    }

    %% ==================== APPLICATION COACH (P1) ====================
    APPLICATION_EXERCISES {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        uuid concept_id FK "cascade delete"
        text exercise_type "scenario|coding|essay|mcq|project"
        text prompt_md "not null"
        jsonb rubric "structured evaluation criteria"
        text difficulty "beginner|applied|interview"
        jsonb expected_answer_shape "schema for validation"
        timestamp created_at
    }

    EXERCISE_ATTEMPTS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        uuid exercise_id FK "cascade delete"
        text answer_md "not null"
        jsonb evaluation "scores, feedback, passed"
        float mastery_delta "concept mastery change"
        timestamp attempted_at "not null, default now()"
        int duration_seconds
    }

    %% ==================== ANALYTICS ====================
    ANALYTICS_EVENTS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        text event_type "source_imported|note_generated|card_created|review_completed|plan_created|session_completed|exercise_attempted|concept_mastery_changed"
        jsonb payload "event-specific data"
        timestamp occurred_at "not null, default now()"
    }

    CONCEPT_MASTERY_SNAPSHOTS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        uuid concept_id FK
        float mastery_score "0.0-1.0"
        int total_reviews
        int successful_reviews
        timestamp snapshot_at "not null, default now()"
    }

    %% ==================== ASYNC JOBS (ADR-006) ====================
    JOBS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        text job_type "ingest_extract|ingest_chunk|ingest_embed|generate_notes|generate_cards|generate_mindmap|generate_infographic|generate_exercise|generate_plan|reschedule|webhook_process|sync_calendar|export_data|delete_account"
        text status "queued|processing|completed|failed|dead_letter"
        jsonb payload "job-specific input"
        jsonb result "job-specific output"
        int attempt "default 0"
        int max_attempts "default 3"
        text idempotency_key UK "unique per job_type+user+payload_hash"
        text error_message
        text locked_by "worker instance ID"
        timestamp locked_at
        timestamp queued_at "not null, default now()"
        timestamp started_at
        timestamp completed_at
        timestamp created_at
        timestamp updated_at
    }

    OUTBOX_EVENTS {
        uuid id PK
        uuid job_id FK "cascade delete"
        text event_type "not null"
        jsonb payload "not null"
        bool sent "default false"
        int send_attempts "default 0"
        timestamp created_at "not null, default now()"
        timestamp sent_at
    }

    PROCESSED_EVENTS {
        text event_id PK "provider event ID"
        text provider "stripe|razorpay|google|notion|youtube|..."
        uuid user_id FK "nullable, for audit"
        text event_type
        timestamp processed_at "not null, default now()"
        jsonb payload "for debugging"
    }

    %% ==================== INTEGRATIONS (ADR-013, 05-MCP-INTEGRATION-SPEC) ====================
    INTEGRATION_TOKENS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        text provider "google_drive|google_calendar|notion|youtube|..."
        text scopes_granted "space-separated"
        bytea encrypted_access_token "KMS envelope encrypted"
        bytea encrypted_refresh_token "KMS envelope encrypted"
        timestamp access_token_expires_at
        uuid consent_id FK "references consent_records"
        int key_version "for rotation"
        timestamp last_refreshed_at
        timestamp created_at
        timestamp updated_at
        timestamp revoked_at
    }

    CONSENT_RECORDS {
        uuid id PK
        uuid user_id FK "RLS: user_id = current_user"
        text provider "not null"
        text scopes "space-separated, not null"
        text surface "in-app|email|webhook"
        timestamp granted_at "not null, default now()"
        timestamp withdrawn_at
        jsonb metadata "UI version, IP hash, user agent hash"
    }

    %% ==================== AUDIT & COMPLIANCE ====================
    AUDIT_LOGS {
        uuid id PK
        uuid user_id FK "nullable, for system events"
        text action "not null"
        text resource_type "not null"
        uuid resource_id
        jsonb old_values
        jsonb new_values
        text ip_hash
        text user_agent_hash
        timestamp occurred_at "not null, default now()"
    }

    DELETION_CERTIFICATES {
        uuid id PK
        uuid user_id FK "unique"
        text reason
        jsonb deleted_counts "table -> row count"
        timestamp requested_at "not null"
        timestamp completed_at
        text certificate_hash "for verification"
    }

    %% ==================== RELATIONSHIPS ====================
    USERS ||--o{ SUBSCRIPTIONS : "has"
    USERS ||--o{ USAGE_METERS : "tracks"
    USERS ||--o{ SOURCES : "owns"
    USERS ||--o{ SOURCE_CHUNKS : "owns (denormalized)"
    USERS ||--o{ CONCEPTS : "owns"
    USERS ||--o{ NOTES : "owns"
    USERS ||--o{ MEMORY_CARDS : "owns"
    USERS ||--o{ REVIEW_LOGS : "owns"
    USERS ||--o{ STUDY_PLANS : "owns"
    USERS ||--o{ PLAN_ITEMS : "owns (denormalized)"
    USERS ||--o{ FOCUS_SESSIONS : "owns"
    USERS ||--o{ APPLICATION_EXERCISES : "owns"
    USERS ||--o{ EXERCISE_ATTEMPTS : "owns"
    USERS ||--o{ ANALYTICS_EVENTS : "generates"
    USERS ||--o{ CONCEPT_MASTERY_SNAPSHOTS : "has"
    USERS ||--o{ JOBS : "owns"
    USERS ||--o{ INTEGRATION_TOKENS : "owns"
    USERS ||--o{ CONSENT_RECORDS : "grants"
    USERS ||--o{ AUDIT_LOGS : "subject of"
    USERS ||--o| DELETION_CERTIFICATES : "receives"

    SOURCES ||--o{ SOURCE_CHUNKS : "contains"
    SOURCE_CHUNKS ||--o| EMBEDDINGS : "has vector"
    EMBEDDING_VERSIONS ||--o{ EMBEDDINGS : "versions"
    CONCEPTS }|--o{ CONCEPT_SOURCE_LINKS : "cited from"
    SOURCE_CHUNKS }|--o{ CONCEPT_SOURCE_LINKS : "cites"
    SOURCES ||--o{ NOTES : "generates"
    NOTES ||--o{ NOTES : "versions"
    CONCEPTS ||--o{ MEMORY_CARDS : "generates"
    SOURCES ||--o{ MEMORY_CARDS : "sourced from"
    SOURCE_CHUNKS ||--o{ MEMORY_CARDS : "sourced from"
    MEMORY_CARDS ||--o{ REVIEW_LOGS : "reviewed in"
    STUDY_PLANS ||--o{ PLAN_ITEMS : "contains"
    PLAN_ITEMS ||--o| FOCUS_SESSIONS : "executed as"
    CONCEPTS ||--o{ APPLICATION_EXERCISES : "tests"
    APPLICATION_EXERCISES ||--o{ EXERCISE_ATTEMPTS : "attempted"
    JOBS ||--o| OUTBOX_EVENTS : "publishes"
    INTEGRATION_TOKENS }|--|| CONSENT_RECORDS : "requires"
```

## 2. Entity Groups by Lifecycle Stage

| Lifecycle Stage | Primary Entities | Supporting Entities |
|-----------------|------------------|---------------------|
| **Discover** | `sources`, `source_chunks`, `embeddings`, `embedding_versions` | `jobs` (ingest), `outbox_events` |
| **Understand** | `concepts`, `concept_source_links`, `notes` | `jobs` (generate_notes), `model_gateway` calls |
| **Visualize (P1)** | `application_exercises` (mindmap/infographic types) | `jobs` (generate_mindmap, generate_infographic) |
| **Plan** | `study_plans`, `plan_items`, `focus_sessions` | `jobs` (generate_plan, reschedule) |
| **Remember** | `memory_cards`, `review_logs`, `concept_mastery_snapshots` | `fsrs` algorithm, `jobs` (generate_cards) |
| **Apply (P1)** | `application_exercises`, `exercise_attempts` | `jobs` (generate_exercise), `rubric` evaluation |
| **Improve** | `analytics_events`, `concept_mastery_snapshots`, `usage_meters` | `subscriptions` (plan limits) |
| **Cross-cutting** | `users`, `subscriptions`, `usage_meters`, `integration_tokens`, `consent_records`, `jobs`, `outbox_events`, `processed_events`, `audit_logs`, `deletion_certificates` | |

## 3. RLS Policy Summary

Every user-owned table (all except `embedding_versions`, `processed_events`) has:
- `user_id` column (NOT NULL, FK to `users.id`)
- RLS policy: `USING (user_id = current_setting('app.current_user_id')::uuid)`
- No role with `BYPASSRLS`

Denormalized `user_id` on `source_chunks`, `plan_items` for RLS performance (avoids joins).

## 4. Indexing Strategy (Key Indexes)

| Table | Indexes |
|-------|---------|
| `users` | PK(id), UK(email), idx(created_at) |
| `sources` | PK(id), FK(user_id), idx(user_id, status), idx(user_id, created_at), idx(user_id, type) |
| `source_chunks` | PK(id), FK(source_id), FK(user_id), idx(user_id, source_id), idx(chunk_index), GIN(fts_vector) |
| `embeddings` | PK(id), FK(chunk_id) UK, idx(model_id) |
| `concepts` | PK(id), FK(user_id), idx(user_id, mastery_score), idx(user_id, name) |
| `notes` | PK(id), FK(user_id), FK(source_id), idx(user_id, source_id), idx(user_id, updated_at) |
| `memory_cards` | PK(id), FK(user_id), FK(concept_id), idx(user_id, fsrs_due), idx(user_id, status), idx(user_id, concept_id) |
| `review_logs` | PK(id), FK(user_id), FK(card_id), idx(user_id, reviewed_at), idx(card_id, reviewed_at) |
| `study_plans` | PK(id), FK(user_id), idx(user_id, status), idx(user_id, start_date) |
| `plan_items` | PK(id), FK(plan_id), FK(user_id), idx(user_id, scheduled_start), idx(user_id, status) |
| `jobs` | PK(id), FK(user_id), idx(user_id, status), idx(status, locked_at), UK(idempotency_key) |
| `outbox_events` | PK(id), FK(job_id), idx(sent, created_at) |
| `integration_tokens` | PK(id), FK(user_id), UK(user_id, provider), idx(user_id, revoked_at) |

## 5. pgvector Configuration

- **Extension**: `CREATE EXTENSION IF NOT EXISTS vector;`
- **Default dimension**: 1536 (OpenAI text-embedding-3-small) — resolved at X2
- **Distance metric**: `cosine` (ADR-003, D-033)
- **HNSW index**: `CREATE INDEX ON embeddings USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);`
- **Versioning**: `embedding_versions` table tracks model_id, dimension, hnsw_params; `embeddings.model_id` + `dimension` for re-embedding jobs

## 6. Migration Sequence (Alembic)

| Revision | Description | Dependencies |
|----------|-------------|--------------|
| `001_initial_schema` | Core tables: users, subscriptions, usage_meters, sources, source_chunks, embeddings, embedding_versions | pgvector extension |
| `002_knowledge_tables` | concepts, concept_source_links, notes | 001 |
| `003_memory_tables` | memory_cards, review_logs | 001, 002 |
| `004_planning_tables` | study_plans, plan_items, focus_sessions | 001 |
| `005_application_tables` | application_exercises, exercise_attempts (P1) | 001, 002 |
| `006_analytics_tables` | analytics_events, concept_mastery_snapshots | 001, 002 |
| `007_job_tables` | jobs, outbox_events, processed_events | 001 |
| `008_integration_tables` | integration_tokens, consent_records | 001 |
| `009_audit_tables` | audit_logs, deletion_certificates | 001 |
| `010_rls_policies` | Enable RLS on all user tables, create policies | 001-009 |
| `011_indexes` | Create all indexes (after RLS to avoid lock contention) | 010 |
| `012_pgvector_setup` | HNSW indexes, embedding_versions seed data | 001, 010 |

## 7. Traceability to PRD FR Groups

| FR Group | Primary Tables | Key Relationships |
|----------|----------------|-------------------|
| FR-KB (Knowledge Bank) | sources, source_chunks, embeddings, embedding_versions | user→sources→chunks→embeddings |
| FR-KE (AI Knowledge Engine) | concepts, concept_source_links, notes | sources→chunks→concepts→notes |
| FR-VS (Visual Learning, P1) | application_exercises (type=mindmap|infographic) | concepts→exercises |
| FR-SC (Study Coach) | study_plans, plan_items, focus_sessions | user→plans→items→sessions |
| FR-MC (Memory Coach) | memory_cards, review_logs, concept_mastery_snapshots | concepts→cards→reviews→mastery |
| FR-AC (Application Coach, P1) | application_exercises, exercise_attempts | concepts→exercises→attempts→mastery_delta |
| FR-LA (Learning Analytics) | analytics_events, concept_mastery_snapshots, usage_meters | all → events → snapshots |
| FR-PL (Platform) | users, subscriptions, usage_meters, integration_tokens, consent_records, jobs, outbox_events, processed_events, audit_logs, deletion_certificates | cross-cutting |