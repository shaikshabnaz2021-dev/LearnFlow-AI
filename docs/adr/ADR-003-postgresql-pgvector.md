# ADR-003 — PostgreSQL and pgvector as the Unified Data Store

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-019

## Context
Need transactional data, vector search, and full-text search with per-user isolation, minimal moving parts, and cost control.

## Problem statement
Choose a data architecture that serves OLTP, hybrid retrieval (semantic + lexical), and audit needs without a second database in the MVP.

## Decision
- **Amazon RDS PostgreSQL** as the primary transactional database.
- **pgvector** extension on the same instance for embeddings.
- **PostgreSQL Full-Text Search** (tsvector/tsquery) for lexical retrieval; **hybrid retrieval** merges vector similarity and FTS via reciprocal-rank fusion.
- **SQLAlchemy 2.x** ORM + **Alembic** migrations (forward-only in prod; rollback scripts mandatory).
- Per-user (tenant) isolation for a **multi-user B2C SaaS**:
  - `user_id` on every user-owned row.
  - **PostgreSQL Row-Level Security (RLS):** policies on all user-owned tables enforce `user_id = current_setting('app.current_user_id')`. Application and worker DB roles connect without BYPASSRLS, so no code path can bypass isolation at the database layer.
  - **Transaction-scoped tenant context:** each request/job transaction sets the tenant (`SET LOCAL app.current_user_id`) so pooled connections cannot leak rows across tenants.
  - **Worker isolation:** job rows carry the owning `user_id`; workers set the RLS context before any user-data access.
  - **Cross-tenant negative tests** (tenant A cannot read/list/modify/delete tenant B's data via API or repositories) are mandatory for every user-data test suite and gate merges.
- Embedding versioning: `embedding_model` + `dimension` columns per chunk; re-embedding is a versioned migration job, not a destructive change.

## Alternatives considered
- Dedicated vector DB (Pinecone/Qdrant/Weaviate): rejected for MVP — extra vendor, cost, sync complexity, and no need at 1k-user scale; prohibited by Phase 0 brief without documented need.
- MongoDB: weaker relational integrity for the scheduling/metering domain.
- pg_trgm-only lexical search: lower quality than FTS for phrase-heavy educational queries.

## Advantages
- One backup/recovery, HA, and permission story; transactional consistency between content, embeddings, and scheduling state.
- Hybrid retrieval without cross-system joins.

## Disadvantages
- Vector index (HNSW/IVF) tuning needed as scale grows; pgvector behind specialized engines at very large scale.
- RDS instance sizing must serve both OLTP and ANN workloads (monitor separate; split only if measured need).

## Security implications
- RLS removes the single point of enforcement that repository-level checks would be: query bugs cannot cross tenants. Residual risk is connection-pool tenant leakage, mitigated by `SET LOCAL` per-transaction semantics and cross-tenant negative tests.
- Encryption at rest via KMS; TLS in transit; DB in private subnets; per-service DB roles (api vs worker) with least-privilege grants, none with BYPASSRLS.
- pgvector rows contain user content — deletion cascade must include embeddings (isolation test covers).

## Cost implications
One RDS instance instead of DB + vector service; Multi-AZ deferred (accept single-AZ + strong backups for MVP, revisit at scale — open in ADR-014).

## Operational implications
- pgvector extension version is pinned by RDS engine version (implementation-time pin, open X2 for embedding dims).
- Backup: automated daily snapshots + PITR (WAL); restore drill required before launch (Wave 0.9 checklist).

## Consequences
- Vector DDL (dimension) must be chosen before first migration; changing it later is a planned re-embedding operation.
- All retrieval goes through a `RetrievalPort` interface so a specialized engine can be added later without touching domain logic.

## Related decisions
D-017, D-022 (SQS/EventBridge), ADR-005 (embedding via ModelGateway)
