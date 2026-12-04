# 03 — LearnFlow AI — System Architecture and Service Boundaries

- **Status:** Wave 0.3 — Pending Review
- **Version:** 0.1
- **Baseline:** Wave 0.2 approved (ADR-001..014, D-017..D-030)
- **Upstream docs:** PRD v0.4 (`01-LEARNFLOW-PRD.md`), stack (`02-TECH-STACK.md`), logical overview (`docs/architecture/logical-architecture-overview.md`)

## 1. Component Architecture

```mermaid
flowchart TB
    subgraph Edge
        ALB[Application Load Balancer<br/>TLS, ACM]
    end

    subgraph Presentation
        UI[streamlit service<br/>Fargate task: 0.5 vCPU / 1 GB]
    end

    subgraph API["API tier (modular monolith process)"]
        ROUTES[api/ routes + Pydantic schemas]
        APP[application/ use cases]
        AGENTS[LangGraph graphs<br/>Knowledge · Memory · Tutor · Visual · Application]
        SKILLS[skills/ versioned agent skills]
        DOMAIN[domain/<br/>fsrs · scheduling · metering · billing]
        PORTS[infrastructure/ ports<br/>RetrievalPort · ModelGateway · StoragePort · QueuePort · IdentityPort]
    end

    subgraph Workers
        WI[worker-ingest<br/>Fargate task: 1 vCPU / 2 GB]
        WA[worker-ai<br/>Fargate task: 1 vCPU / 4 GB (AI jobs)]
        RELAY[outbox relay loop<br/>in API process, per-instance]
        SWEEP[reconciliation sweeper<br/>EventBridge-scheduled]
    end

    subgraph Data
        RDS[(RDS PostgreSQL<br/>+ RLS + pgvector + FTS)]
        S3[(S3 private buckets<br/>raw / derived / export)]
        SQSI[SQS ingest-queue + DLQ]
        SQSA[SQS ai-queue + DLQ]
        EB[EventBridge<br/>schedules + future bus]
        COG[Cognito user pool]
        SM[Secrets Manager]
        KMS[KMS keys]
    end

    ALB --> UI
    ALB -->|/api/*| ROUTES
    ROUTES --> APP --> AGENTS --> SKILLS
    APP --> DOMAIN
    SKILLS & APP --> PORTS
    PORTS --> RDS & S3 & SQSI & SQSA & KMS
    UI -->|JWT| COG
    ROUTES -->|JWKS verify| COG
    PORTS --> SM
    SQSI --> WI
    SQSA --> WA
    WI & WA --> RDS & S3 & KMS
    EB --> SWEEP --> RDS
    EB --> SQSI & SQSA
```

## 2. Service boundaries and responsibility matrix

| Service | Owns | Never does | Scale trigger | ADR |
|---|---|---|---|---|
| `api` | All synchronous use cases; agent graph execution for interactive AI; authn verification; metering; outbox relay (in-process loop) | Long-running generation (goes to ai-queue); direct LLM vendor calls outside ModelGateway | p95 latency SLO breach; CPU > 70% sustained | D-017/018 |
| `streamlit` | Presentation; API client only | Business logic, DB access, secrets | Concurrency growth | D-018 |
| `worker-ingest` | Extraction, cleaning, chunking, transcription dispatch, embedding writes | Generation/notes; direct user-facing responses | Ingest-queue depth / age | D-022 |
| `worker-ai` | Notes generation, cards, P1 visuals/exercises, evaluation jobs | Ingest extraction stages | AI-queue depth; token budget headroom | D-022 |
| EventBridge | Time triggers only | Application logic | n/a (AWS managed) | D-022 |
| Cognito | Identity, JWT issue, MFA, recovery | Authorization decisions (backend owns) | MAU growth | D-024 |

**Rule:** a new service (beyond these) requires a new ADR with measured triggers (D-030).

## 3. Module interface contracts (ports)

All cross-boundary dependencies flow through narrow ports in `infrastructure/`. Domain never imports infrastructure; agents never touch repositories directly.

| Port | Methods (contract sketch) | Consumers → Provider | Invariants |
|---|---|---|---|
| `RetrievalPort` | `hybrid_search(user_id, query, k, filter) -> RankedChunk[]` | agents/skills → pgvector+FTS adapter | Tenant-scoped via RLS context; ranked by RRF; chunk provenance returned |
| `EmbeddingPort` | `embed(texts: list[str], profile) -> vectors` | ingest/ai workers → ModelGateway | Records model id + dims; cost accounted |
| `ModelGateway` | `complete/embed/generate_structured(req) -> resp` | agents/skills → provider adapters (OpenAI; Ollama optional) | Timeout, retry (idempotent only), token budget, cost record, egress classification enforced here and nowhere else |
| `StoragePort` | `put_user_object`, `presign_get`, `delete_user_objects` | api/workers → S3 adapter | Keys namespaced per user; deletion cascades |
| `QueuePort` | `enqueue(job) -> outbox event` (never direct SQS send) | application → outbox relay → SQS | Atomic with job row; at-least-once |
| `IdentityPort` | `verify_token(jwt) -> Principal` | api middleware → Cognito adapter | Local JWKS verify; backend authorizes |
| `TokenStorePort` | `get/put/rotate/revoke(provider, user_id)` | integration adapters → encrypted token store | KMS envelope; audit on access; consent-linked |
| `PaymentPort` | `create_checkout`, `verify_webhook`, `portal_url` | billing domain → provider adapter (X6) | Provider-neutral; webhook idempotency keys |

Contract testing: each port has an in-memory fake (used by unit tests) and a contract test per adapter (recorded fixtures for SQS/S3/Cognito/OpenAI in CI, real calls in staging smoke tests).

## 4. Deployment view (AWS)

```mermaid
flowchart LR
    U[Users] --> CF[Route 53 / TLS] --> ALB[ALB public subnet]
    ALB --> T1[Fargate service: streamlit<br/>private subnet A/B]
    ALB --> T2[Fargate service: api<br/>private subnet A/B]
    T2 --> RDS[(RDS PostgreSQL<br/>isolated subnet)]
    T1 & T2 --> NAT[NAT gateway] --> GW[ModelGateway egress<br/>OpenAI API]
    WI2[Fargate: worker-ingest] --> RDS
    WA2[Fargate: worker-ai] --> NAT
    WI2 & WA2 --> SQS[SQS + DLQs]
    EB2[EventBridge] --> SQS
    T1 & T2 & WI2 & WA2 --> S3[(S3 private)] & SM[Secrets Manager]
    OLLAMA[Ollama EC2 - optional, private, X5] -.->|internal ALB only| T2 & WA2
```

- One VPC, three subnet tiers (public ALB / private compute / isolated DB).
- Task sizes are **starting points** to be tuned by measured load (X8 sizing open).
- Minimum tasks: api=2, ui=1, workers=1 each (staging scale-to-zero allowed).
- All infrastructure in Terraform modules; environments dev/staging/prod as workspaces (ADR-009).

## 5. Data-flow diagrams (MVP flows)

### 5.1 Source import (async, transactional outbox)

```mermaid
sequenceDiagram
    participant L as Learner
    participant A as api
    participant Db as RDS
    participant R as outbox relay
    participant Q as ingest-queue
    participant W as worker-ingest
    participant Ai as ai-queue
    participant AJ as worker-ai
    L->>A: POST /sources (JWT)
    A->>Db: BEGIN; insert source + job + outbox event; COMMIT (atomic)
    A-->>L: 202 + job_id
    R->>Db: poll unsent outbox rows
    R->>Q: send job id (at-least-once)
    R->>Db: mark outbox sent
    Q->>W: deliver (visibility timeout)
    W->>Db: SET LOCAL app.current_user_id (from job owner)
    W->>W: extract → clean → chunk
    W->>Db: chunks (status=embedding) + outbox embed job
    W->>Q: (relay) …
    W->>Ai: embed job → vectors via ModelGateway
    AJ->>Db: embeddings (pgvector), concepts, notes, cards
    AJ->>Db: source status=ready
    L->>A: GET /sources/{id} (poll)
```

### 5.2 Active Recall session (sync + small async)

1. `GET /reviews/due` → domain FSRS query (RLS-scoped).
2. `POST /reviews/{card_id}/grade {again|hard|good|easy}` → domain FSRS computes next interval (deterministic; no LLM).
3. Weak-concept identification (MVP): threshold on review history (deterministic), surfaced to Analytics and Study Coach re-planning.

### 5.3 Grounded Q&A (Tutor Agent, interactive)

1. `POST /ask` → agent graph (Tutor) → `RetrievalPort.hybrid_search` (RRF: pgvector + FTS) → context construction with citations → ModelGateway.complete (budgeted) → response with chunk citations → persistence of interaction (audit, cost).

### 5.4 Timetable generation and rescheduling (deterministic core)

1. Profile (availability, goal, due reviews) → scheduler (pure domain service) → plan rows.
2. Missed sessions detected by sweeper/completion diff → rescheduling proposal (deterministic) → user applies → plan + reminders updated.
3. AI role limited to goal decomposition and plan narration (LangGraph node calling skills; no scheduling authority).

## 6. Async job topology (resolves the Wave 0.2 open point)

- **Two queues, one per worker type:** `ingest-queue` (extraction/chunking/embedding writes) and `ai-queue` (generation/evaluation jobs). Rationale: ingestion is I/O- and download-bound; AI jobs are token-budget-bound; separate queues let each scale and retry independently and keep DLQ semantics per class. Shared code via a common job-runner library.
- Job types (MVP): `extract_source`, `embed_chunks`, `generate_notes`, `generate_cards`, `generate_plan_narration` (P1: `generate_mindmap`, `generate_infographic`, `generate_exercise`, `evaluate_answer`).
- Every job type declares: idempotency key, max attempts (default 5), DLQ, visibility timeout (set > worst-case handler duration), and status transitions — DoD checklist (ADR-006).
- EventBridge schedules: `plan-rollup` (daily), `due-review-snapshot` (hourly), `reconciliation-sweep` (15 min), `outbox-relay-lag-check` (5 min alerting on relay backlog).

## 7. Error handling

| Class | Handling | User surface |
|---|---|---|
| Validation | 422 with field errors (Pydantic) | Inline field messages |
| AuthZ | 403/404 (no existence leak cross-tenant) | Generic error |
| Provider (LLM/transcription) | Retry w/ backoff inside gateway; then job retry; DLQ after attempts | Job status "failed — retry available"; retry button |
| Extraction failures (bad media, no transcript) | Terminal job state + reason; no infinite retry | Import error with cause + guidance |
| Rate limit (client) | 429 + Retry-After | Toast |
| Internal | 500 with correlation id (logged, traced) | Message + correlation id |

Retry policy: only idempotent operations retried at the gateway; jobs always safe to retry via idempotency keys.

## 8. Configuration management

- Pydantic Settings, environment-driven; single source of truth per service.
- Capability→model mapping (ModelGateway) is **versioned configuration**, changed via PR with ADR tag when material.
- Secrets only via Secrets Manager at runtime; never in env files committed to git (CI rejects `.env*`).
- Feature flags: per-user boolean flags table (used for staged rollout of P1 features).

## 9. Scalability strategy

1. MVP: fixed small Fargate services; RLS-single-RDS; queue-based backpressure.
2. Measured growth: service autoscaling on CPU/queue depth; read replicas for analytics queries (deferred until p95 read latency degrades).
3. Trigger-gated (per D-030): vector store extraction (>10M chunks w/ SLO breach), multi-AZ RDS (availability target change), per-agent services (measured interference).
4. Caching: response cache for read-only analytics endpoints (per-user keys, 60s TTL); retrieval cache keyed by (user, query-hash, filter) — never across tenants.

## 10. Wave 0.3 decisions and open points

- **D-031 (new):** two-queue topology (ingest/ai) as §6 — resolves the Wave 0.2 open point in `02-TECH-STACK.md` §5.
- **D-032 (new):** outbox relay runs in-process per API instance (poll loop) with a cross-instance advisory-lock leader for sweep dedup; separate relay service deferred until measured need.
- Open points inherited: X1–X11 unchanged; X12 (new): ALB vs single-service routing behind one Fargate service (cost vs isolation) — resolved as two services (isolation per ADR-002; revisit on cost data).
