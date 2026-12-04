# Logical Architecture Overview — LearnFlow AI

- **Status:** Wave 0.2 (boundary-level; detailed component diagrams are Wave 0.3)

## 1. System context

```mermaid
flowchart LR
    U[Learner] -->|browser| ST[Streamlit UI]
    ST -->|REST, JWT| API[FastAPI backend]
    API --> DB[(PostgreSQL + pgvector)]
    API --> Q[SQS Queues]
    Q --> W[Fargate Workers]
    W --> LLM[ModelGateway → OpenAI / Ollama*]
    W --> DB
    EB[EventBridge schedules] --> Q
    API --> S3[(S3)]
    W --> S3
    STRIPE[payment provider - X6 TBD Razorpay/UPI vs Stripe] -->|webhooks| API
    COG[Cognito - candidate] --- API
    O[*Ollama optional, private, not in MVP critical path]
```

## 2. Service boundaries

| Boundary | Responsibility | Scale unit | Notes |
|---|---|---|---|
| `api` (FastAPI) | All synchronous business logic; agent graph execution for interactive AI; auth, metering | ECS Fargate service | Modular monolith — one codebase, one deployment |
| `worker-ingest` | Extraction, cleaning, chunking, transcription, embedding | ECS Fargate service (separate task def) | Justified separately-scalable (long, I/O-heavy) |
| `worker-ai` | Long-running AI jobs (note generation batches, card generation, P1 visuals) | ECS Fargate service | Shares codebase, different entry point |
| `streamlit` | Presentation only | ECS Fargate service | No business logic |
| `scheduler` (EventBridge) | Time triggers only | AWS managed | No application logic in AWS |

## 3. Multi-user tenant isolation (binding)

B2C multi-user SaaS: each learner is an isolated tenant. PostgreSQL **RLS** on all user-owned tables (`user_id = current_setting('app.current_user_id')`); no DB role with BYPASSRLS. **Transaction-scoped tenant context** set per request/job (`SET LOCAL`), so pooled connections cannot leak rows. Workers derive the tenant from the job's owning `user_id`. **Cross-tenant negative tests** (tenant A cannot read/list/modify/delete tenant B data over API and repositories) are a merge-blocking gate.

## 4. Data flow — source import to memory (happy path)

```mermaid
sequenceDiagram
    participant L as Learner (Streamlit)
    participant A as FastAPI
    participant S as S3
    participant Q as SQS
    participant Wk as Ingest Worker
    participant AI as AI Worker
    participant Db as PostgreSQL

    L->>A: POST /sources (YouTube URL / PDF / text)
    A->>Db: create source row (status=queued)
    A->>S: store raw artifact (signed upload)
    A->>Q: enqueue ingest job
    A-->>L: 202 Accepted + job id
    Wk->>Q: receive job
    Wk->>Wk: extract (transcript/pdf/text) → clean → chunk
    Wk->>Db: chunks + status=embedding
    Wk->>Q: enqueue embed job
    AI->>Q: receive embed job
    AI->>AI: embed via ModelGateway
    AI->>Db: embeddings (pgvector)
    AI->>Q: enqueue notes generation
    AI->>AI: concepts, notes, cards (skills)
    AI->>Db: concepts, cards, notes (cited), status=ready
    L->>A: GET /sources/{id} (polling / SSE)
    A-->>L: ready (notes, cards, due today)
```

## 5. Determinism boundary (hard rule)

| Concern | Owner | Deterministic? |
|---|---|---|
| FSRS intervals, review state | domain service | Yes — golden-tested |
| Timetable, availability, conflicts, rescheduling | domain service | Yes |
| Authorization decisions | domain + Cognito JWT | Yes |
| Usage metering and plan limits | domain service | Yes |
| Billing state transitions | domain + provider webhooks (X6, provider-neutral interface) | Yes (idempotent) |
| Tenant isolation | PostgreSQL RLS + transaction-scoped context | Yes — negative-tested |
| Note/answer/exercise text quality | agents + skills + LLM | No — bounded by validation rules, citations, eval harness |

## 6. Background processing model

- Every async unit of work = **job** row (`jobs` table: id, type, payload, owning `user_id`, status, attempt, idempotency_key, created/updated, locked_by). **The job table is the authoritative job state.**
- **Transactional outbox (reliable publisher):** job creation and its outbox event are inserted in one atomic DB transaction; a relay reads unsent outbox rows, publishes job IDs to SQS, marks rows sent (at-least-once). A crash between commit and publish loses nothing — the relay re-publishes.
- **Idempotency:** consumers key on `job_id` + `idempotency_key`; duplicate delivery (outbox re-publish or SQS redelivery) is a no-op.
- **Tenant context in workers:** before touching user data, the worker sets `SET LOCAL app.current_user_id` from the job's `user_id` (RLS, ADR-003).
- Retries: SQS redrive policy → DLQ; max attempts per job type; DLQ alerts to SRE; manual replay tool (re-enqueues with the original idempotency key) required for MVP.
- Recovery: the relay is self-healing on restart; an EventBridge-triggered sweeper reconciles `jobs` rows stuck mid-status.

## 7. Error handling and configuration (summary)

- Errors: typed exception hierarchy per module; user-facing messages from a message catalog; no stack traces to clients.
- Configuration: environment-driven settings (Pydantic Settings), one source of truth, secrets only from Secrets Manager.

## 8. Detailed design ownership (Wave 0.3 onward)

| Topic | Wave |
|---|---|
| Full component, deployment, network diagrams | 0.3 |
| RAG pipeline, skill catalog, agent graphs | 0.4 |
| MCP + external integrations | 0.5 |
| ERD, schema, API contracts | 0.6 |
