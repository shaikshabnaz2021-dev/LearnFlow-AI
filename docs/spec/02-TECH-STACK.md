# 02 — LearnFlow AI — Technology Stack Specification

- **Status:** Wave 0.3 — correction pass applied — Pending Review
- **Version:** 0.3 (v0.1 initial, v0.2 queue-topology update, v0.3 reviewer-correction pass)
- **Source of decisions:** ADR-001 … ADR-014 (`docs/adr/`)
- **Baseline:** PRD v0.2 (Wave 0.1 + Wave 0.2 scope amendment)

## 1. Stack Summary

| Layer | Selected direction | Deciding ADR |
|---|---|---|
| Language | Python 3.12 | ADR-001 |
| Dependency management | uv | ADR-014 |
| Backend | FastAPI | ADR-002 |
| API validation | Pydantic v2 | ADR-002 |
| ORM | SQLAlchemy 2.x | ADR-003 |
| Migrations | Alembic | ADR-003 |
| Frontend | Streamlit (thin presentation layer) | ADR-002 |
| Database | Amazon RDS PostgreSQL | ADR-003 |
| Vector search | pgvector (same PostgreSQL instance) | ADR-003 |
| Text retrieval | PostgreSQL Full-Text Search (hybrid with pgvector) | ADR-003 |
| Agent orchestration | LangGraph | ADR-004 |
| LLM integration | Internal **ModelGateway** abstraction (provider-neutral) | ADR-005 |
| Initial LLM provider | OpenAI API | ADR-005 |
| Optional private inference | Ollama — subject to validation; not in MVP critical path | ADR-005 |
| Background jobs | Amazon SQS | ADR-006 |
| Scheduled events | Amazon EventBridge | ADR-006 |
| Object storage | Amazon S3 (private buckets) | ADR-007 |
| Runtime | Amazon ECS Fargate (application + workers) | ADR-007 |
| Identity | Amazon Cognito (**candidate** — final decision deferred, ADR-008) | ADR-008 |
| Secrets | AWS Secrets Manager | ADR-007 |
| Encryption | AWS KMS (at-rest key management; TLS in transit) | ADR-007 |
| IaC | Terraform | ADR-009 |
| CI/CD | GitHub Actions with OIDC (no long-lived keys) | ADR-009 |
| Monitoring | CloudWatch + OpenTelemetry | ADR-010 |
| Testing | pytest (plus Playwright/E2E later — Wave 0.9) | ADR-014 |
| Code quality | Ruff (lint/format), mypy (strict on domain packages) | ADR-001 |

**Version policy:** exact patch versions (Python 3.12.x, FastAPI, pgvector, LangGraph, OpenAI model IDs, embedding dimensions, extraction and transcription libraries) are **implementation-time decisions**, pinned in `pyproject.toml` / Terraform variables at Phase 1 start, not invented here. Each pin gets a one-line entry in the decision log when made.

## 2. Backend Architecture Rules (binding constraints)

1. **Modular monolith.** One deployable FastAPI application; separately scalable worker services only where justified (ingestion, embedding) — ADR-001/ADR-014.
2. **Business logic lives in the FastAPI backend only.** Domain and application layers are explicit: `domain/` (entities, deterministic services: FSRS, scheduling, metering, billing rules), `application/` (use cases, agent orchestration), `infrastructure/` (DB, SQS, S3, ModelGateway adapters), `api/` (routes, schemas), `workers/` (job runners).
3. **Streamlit is a thin presentation layer.** It calls the FastAPI HTTP API; it never touches repositories, the DB, or AWS directly. Verified in CI by an import-lint rule (Streamlit app may import only the API client package).
4. **API contracts are frontend-independent.** OpenAPI schema is generated from FastAPI and versioned; any future client (React, mobile) consumes the same contract.
5. **Deterministic services stay deterministic:** FSRS scheduling, authorization, billing, usage metering, availability/conflict calculation, and Study Coach timetable logic are pure Python domain services. AI may narrate or decompose goals; it never computes schedules, prices, permissions, or review intervals (ADR-004).

## 3. Database and Retrieval

- PostgreSQL on RDS is the single transactional store.
- pgvector on the same instance for embeddings — no separate vector DB (ADR-003).
- **Hybrid retrieval:** vector similarity (pgvector cosine) + PostgreSQL FTS (tsvector), merged via reciprocal-rank fusion; reranking via ModelGateway (Phase 1: optional).
- Per-user (tenant) isolation for a multi-user B2C SaaS: **PostgreSQL Row-Level Security** on all user-owned tables, with a **transaction-scoped tenant context** (`SET LOCAL app.current_user_id`) set per request and per worker job; no role with BYPASSRLS; **cross-tenant negative tests** in every user-data test suite (merge-blocking).
- Alembic migrations, forward-only in production, rollback scripts required for every migration; backup strategy defined in ADR-003/ADR-007 (RPO ≤ 24 h).

## 4. AI Architecture

- **Five agents, unchanged:** Knowledge, Memory, Tutor, Visual, Application. LangGraph orchestrates their graphs (ADR-004). Visual and Application agents' user-facing features are P1; the orchestration boundary is designed now.
- **Study Coach is not a sixth agent** — deterministic Python domain service; LangGraph may call it as a tool for AI-assisted narration/goal decomposition only.
- **ModelGateway** (ADR-005): internal provider-neutral interface — `complete`, `embed`, (P1) `generate_structured`; with per-call timeout, retry with backoff, token budget, cost accounting, and data-egress classification (which fields may leave the VPC to which provider). Model-specific code lives only in gateway adapters, never in domain logic.
- **Agent Skills** are versioned units with typed inputs/outputs, permissions, timeout and cost budgets, provenance metadata, and evaluation tests (ADR-012). Skills live in-repo under `src/skills/<name>/` with `skill.yaml`.

## 5. Async Processing

- SQS queues: `ingest-queue` and `ai-queue` (two-queue topology — decided in Wave 0.3, D-031; see `03-SYSTEM-ARCHITECTURE.md` §6), DLQ per queue. **Transactional outbox:** job row + outbox event inserted atomically; a relay publishes to SQS (at-least-once) and marks rows sent; consumers idempotent on `job_id` + idempotency key; workers set the RLS tenant context from the job's `user_id`. The **`jobs` table is the authoritative job state**; DLQ replay tool re-enqueues with the original idempotency key (ADR-006).
- EventBridge: scheduled triggers (daily plan rollup, due-review digests) and, later, event routing; cron expressions defined in Terraform.

## 6. AWS Runtime

- ECS Fargate for API service, Streamlit UI service, and worker(s). No GPUs on Fargate; Ollama (if validated) runs on private EC2, never public, and is a future option subject to benchmarking (ADR-005/ADR-007).
- RDS PostgreSQL (private subnet), S3 private buckets with block-public-access, Secrets Manager, KMS, CloudWatch. Region, sizing, and monthly cost deferred (implementation-time; ADR-014).

## 7. Security Posture (summary; full spec Wave 0.8)

- Cognito candidate for authn/authz (ADR-008; exact configuration deferred, X7), JWT-verified at FastAPI edge.
- Least-privilege IAM per task role; OIDC-federated CI (no static keys) (ADR-009).
- TLS everywhere; KMS-managed at-rest keys; application/provider credentials only in Secrets Manager.
- **User OAuth/integration tokens are NOT stored in Secrets Manager.** They live in a dedicated encrypted token store: `integration_tokens` table with KMS envelope encryption (AES-256-GCM per-token data keys), single narrow repository access path, RLS isolation, audit-logged reads/writes, refresh-token rotation, revocation cascades, and consent records (ADR-013). Provider specifics deferred to Waves 0.5/0.6.
- Multi-user tenant isolation via PostgreSQL RLS + transaction-scoped tenant context + cross-tenant negative tests (ADR-003).
- Payment integration is provider-neutral behind an internal interface (checkout, portal, webhook verify, plan-state events); Razorpay/UPI vs Stripe remains open (X6).
- File-upload validation (type sniffing, size caps, malware-consideration, S3 presigned flow) — detailed in Wave 0.8.
- LLM provider data-egress rules; no personal data in prompts beyond the user's own content; no provider training on our data (contract term to verify — open decision).
- Audit logging of security-relevant events; retention and deletion per privacy spec (Wave 0.8), covering **India DPDP Act 2023** alongside GDPR/CCPA (India-first market).

## 8. Engineering Workflow (binding)

`Google Stitch (exploration) → Figma (canonical) → Jira → Implementation → Testing → Deployment`

- Stitch-generated designs are exploratory only; production UI must be built from reviewed Figma designs (ADR-011).
- MCP is an interoperability boundary, not a replacement for internal Python service calls; internal tool exposure is constrained and permission-checked (ADR-013).

## 9. Open / Deferred Decisions (implementation-time)

| # | Deferred decision | Owner role | Dependency | Resolution milestone |
|---|---|---|---|---|
| X1 | Exact LLM model IDs per task | AI/ML Architect | ModelGateway interface merged | Phase 1 S2 |
| X2 | Embedding model + dimensions | AI/ML Architect | pgvector column DDL; benchmark | Phase 1 S2 (pre-migration) |
| X3 | Document extraction library | Principal Architect | PDF corpus test set | Phase 1 S1 |
| X4 | Transcription provider | AI/ML Architect | Cost/latency benchmark | Phase 1 S2 |
| X5 | Ollama hardware requirements | Cloud Architect | GPU benchmark vs API cost | Post-MVP validation |
| X6 | Payment provider | PM + Solution Architect | India-first payment rails (Razorpay/UPI vs Stripe); interfaces are provider-neutral so selection is non-breaking | Wave 0.8 / pre-Phase 1 S5 |
| X7 | Exact Cognito configuration | Security Engineer | Auth flows finalized | Phase 1 S1 |
| X8 | AWS region + production sizing | Cloud Architect | User geography (India-first) | Wave 0.8 |
| X9 | Exact AWS monthly cost | Cloud Architect | Sizing (X8) | Wave 0.8 estimate, re-measured post-launch |
| X10 | P1 infographic implementation details | UX + AI Architect | P1 design phase | P1 planning |
| X11 | React frontend migration | Solution Architect | MVP usage data | Phase 3 evaluation |
| X12 | ALB vs single-service routing (two Fargate services per ADR-002; revisit on measured cost) | Cloud Architect | NAT/ALB cost data (R15, X9) | Phase 1 hardening |
| X13 | Chunking parameters (target 400–800 tok, 15% overlap) | RAG Engineer | Retrieval eval tuning (D-033 golden sets) | Phase 1 S2 |
| X14 | Cross-encoder reranker model (P1) | RAG Engineer | Retrieval eval at P1 | P1 |
| X15 | Per-provider OAuth scope lists (Drive/Calendar/Notion) | Security Engineer | P2 integration builds (05-MCP-INTEGRATION-SPEC §3.2) | P2 |
| X16 | Email/notifications provider | Solution Architect | P2 notifications build | P2 |
