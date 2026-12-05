# 04 — LearnFlow AI — AI, RAG & Agent Architecture

- **Status:** Wave 0.4 — Pending Review
- **Version:** 0.1
- **Fixed inputs (approved):** Wave 0.2 stack + ADR-001..014; Wave 0.3 system architecture + D-031/D-032; PRD v0.4
- **Companion doc:** `14-AGENT-SKILLS-CATALOG.md` (skill manifests)

## A. Five-agent architecture

```mermaid
flowchart TB
    subgraph Orchestrator["LangGraph (ADR-004)"]
        KG[Knowledge Agent<br/>MVP]
        MEM[Memory Agent<br/>MVP]
        TUT[Tutor Agent<br/>MVP]
        VIS[Visual Agent<br/>P1]
        APP[Application Agent<br/>P1]
    end

    subgraph Deterministic["Deterministic domain services (never agent-decided)"]
        FSRS[FSRS scheduler]
        SCHED[Study Coach scheduler]
        AUTHZ[Authorization]
        METER[Usage metering]
        BILL[Billing rules]
    end

    subgraph Ports
        RET[RetrievalPort]
        MG[ModelGateway]
        TOK[TokenStorePort]
    end

    KG --> RET & MG
    MEM --> FSRS & MG & RET
    TUT --> RET & MG
    VIS --> MG & RET
    APP --> MG & RET
    KG & MEM & TUT & VIS & APP -->|invoke as tools, no authority| FSRS & SCHED & AUTHZ & METER & BILL
```

| Agent | Responsibility | Inputs | Outputs | Activation |
|---|---|---|---|---|
| Knowledge | Source understanding: notes, concept extraction, provenance, grounded Q&A over the Knowledge Bank | Source chunks, concepts, user query | Structured notes, concepts w/ citations, answers w/ citations | MVP |
| Memory | Retention: memory-card generation, recall prompts, weak-concept synthesis | Concepts, review history, FSRS state | Cards, recall prompt sets, weak-concept reports (suggestions only — FSRS computes schedules) | MVP |
| Tutor | Interactive teaching: Socratic Q&A, explanation at depth, clarifying questions | User question, retrieved context | Answers, follow-ups, learning hints | MVP |
| Visual | Mind maps, educational infographics, gallery (six-image set) | Concepts, relationships | Mermaid/SVG specs + rendered assets (P1) | P1 |
| Application | Applied exercises, rubric evaluation, interview-style practice | Concepts, mastery state | Exercises, rubric feedback (P1) | P1 |

**Boundaries (hard):** agents never compute FSRS intervals, schedules, prices, permissions, or metering (determinism table, 03-SYSTEM-ARCHITECTURE §5). Agents invoke deterministic services as tools and accept their outputs. Agents never write user state without passing output validation schemas. Visual and Application agents are fully designed now (graphs, skills, ports) and activated in the P1 track.

## B. LangGraph orchestration

```mermaid
flowchart TB
    START((run start)) --> CTX[Node: load context<br/>RLS tenant set]
    CTX --> ROUTE{Code-determined routing<br/>by task type}
    ROUTE -->|ask| TUTG[Tutor graph]
    ROUTE -->|generate notes| KGG[Knowledge graph]
    ROUTE -->|cards| MG[Memory graph]
    TUTG & KGG & MG --> RETN[Node: rag-retrieval skill S5]
    RETN --> LLMN[Node: ModelGateway complete<br/>budget checked]
    LLMN --> VALN[Node: output validation]
    VALN -->|invalid| LLMN
    VALN -->|valid| PERS[Node: persist via ports<br/>idempotent]
    PERS --> END((run success))
    LLMN -->|timeout/error x3| FAIL((FAILED + trace))
    CTX --> CHECK[(graph_checkpoints<br/>PostgreSQL)]
    PERS --> CHECK
    CHECK -.resume after retry.-> RETN
```

- **One graph per agent** (no mega-graph), invoked by use cases; shared state via typed Pydantic graph state.
- **State schema (common envelope):** `run_id`, `user_id` (RLS context carrier), `trace_id`, `task`, `messages[]`, `retrieved[]` (chunk ids + citations), `skill_invocations[]` (skill name + version + budget used), `deterministic_results[]` (tool outputs), `errors[]`, `token_budget`/`cost_accumulated`.
- **Nodes = skills or deterministic tools.** Routing is code-determined (conditional edges), never LLM-decided, for authorization-relevant branching.
- **Checkpointing:** LangGraph checkpointer backed by the PostgreSQL `graph_checkpoints` table; long-running generation jobs resume from the last checkpoint after worker retry.
- **Error handling:** node failures → typed error into state; retry policy per node (idempotent LLM calls retried with backoff via ModelGateway; non-idempotent side-effect nodes never auto-retry); graph terminates FAILED with a full trace when budget exhausted or a non-retryable node fails.
- **Termination rules:** success (all required outputs present + validated), budget cap, max-node-count cap (30), or user cancellation (job cancellation flag).
- **Human intervention:** only at the product surface (user approves plan, edits cards/notes, grades recall); no mid-graph HITL loops in MVP. Skill outputs that persist are reviewable/editable by the user after the fact.
- **Retry and termination table:**

| Node type | Retry | Max | Terminal on |
|---|---|---|---|
| Retrieval (pgvector+FTS) | 3, backoff | then fail graph | DB error |
| ModelGateway call | 3, backoff (idempotent) | then fail graph | provider error/timeout |
| Deterministic tool (FSRS/scheduler) | 0 (must succeed; bug = FAILED + alert) | — | exception |
| Persistence (validated outputs) | 0 (idempotent upsert) | — | exception → FAILED, replayable |

## C. RAG architecture

```mermaid
flowchart LR
    subgraph Ingestion
        SRC[Source: YouTube/PDF/text/audio] --> EXT[Extraction] --> CLEAN[Cleaning] --> CHUNK[Chunking + metadata] --> EMB[Embedding via ModelGateway] --> VDB[(pgvector<br/>embedding_model + dims versioned)]
    end
    subgraph Retrieval
        Q[User query] --> QP[Query prep] --> SEM[Vector similarity] & FTS[PostgreSQL FTS]
        SEM & FTS --> RRF[Reciprocal-rank fusion] --> RER[Rerank<br/>cross-encoder, P1] --> CTX[Context construction<br/>citations, budget] --> LLM[ModelGateway] --> ANS[Answer + source citations]
    end
    VDB --> SEM
    VDB --> FTS
```

- **Ingestion:** worker-ingest executes extract → clean → chunk → embed (outbox-chained per D-031/D-032). Raw artifacts preserved in S3; transcript raw + cleaned both stored.
- **Chunking:** structure-aware (headings, transcript segments), target 400–800 tokens with 15% overlap; each chunk carries `source_id`, `user_id`, `ordinal`, `section_path`, `language`, `token_count`, `embedding_model`, `dims`. Chunker is a skill (X13 below) with golden tests.
- **Embeddings:** via ModelGateway `embed` capability profile; **model and dims are open decision X2** (must be pinned before the first Alembic migration; versioning columns make later changes re-embedding jobs, not destructive).
- **Hybrid retrieval:** pgvector cosine ANN (HNSW) + PostgreSQL FTS (tsvector, per-user GIN indexes), fused by reciprocal-rank fusion (k=60, weights 0.5/0.5 initially, tuned by eval harness). Cross-encoder reranking is P1.
- **Context construction:** citation-preserving assembly (chunk ids never merged into one blob), token budget cap, per-source dedup; every claim in the answer must map to a chunk id — enforced by the answer-validation skill.
- **Grounding/hallucination controls:** answers must cite; "not found in your sources" is a first-class outcome; post-generation check verifies citations exist in `retrieved[]`; refusal templates for out-of-corpus questions.
- **Retrieval evaluation:** golden set (per source type: lecture, PDF, text) with expected-chunk labels; metrics: recall@k, MRR, citation precision; run in CI on every retrieval- or chunking-skill change (offline, recorded fixtures). Quality gate: no merge if recall@10 drops > 5 points.
- **Tenant isolation:** every retrieval runs inside the RLS tenant context; vector and FTS queries are per-user by construction (RLS) — verified by cross-tenant negative tests (Wave 0.9 test plan).

## D. ModelGateway

```mermaid
flowchart TB
    CALL[Agent/skill call<br/>capability profile] --> RES[Profile -&gt; model config<br/>versioned]
    RES --> BUD{Token budget ok?}
    BUD -- no --> QUE[Queue + user notice<br/>graceful degrade]
    BUD -- yes --> METER[Record start: tokens, cost, run]
    METER --> EG{Egress class check}
    EG -- violation --> DENY[Reject call]
    EG -- ok --> PROV[Adapter: OpenAI | Ollama]
    PROV -->|timeout/error| RETRY[Backoff retry x3<br/>idempotent only]
    RETRY --> PROV
    RETRY -->|exhausted| DEG[Fail run / degrade<br/>trace + cost recorded]
    PROV -->|ok| REC[Record: tokens, cost, latency<br/>per user + run]
    REC --> OUT[Structured response + provenance]
    QUE --> PROV
```

- **Provider-neutral interface** (ADR-005): `complete`, `embed`, `stream`, `generate_structured` (P1); adapters: **OpenAI (initial)**, **Ollama (optional, private, X5)**; LiteLLM usable *inside* an adapter, never as the boundary.
- **Capability profiles, not models, in domain code:** `text-gen/standard`, `text-gen/cheap`, `embedding/default`; mapping to concrete model ids is versioned configuration (open X1).
- **Token limits and cost metering:** per-call token caps, per-user per-day budgets (metered against plan limits), cost recorded per call/run/user (ADR-010 telemetry); over-budget → graceful degradation (job queued with status, user informed).
- **Timeout/retry/fallback:** timeout per profile (e.g. 30s standard), exponential backoff, retries only for idempotent calls; fallback changes routing (cheap↔standard) only with cost/privacy-equivalent providers, never silently downgrading privacy posture (egress class).
- **Prompt versioning:** prompts live in-repo as versioned templates (`prompts/<skill>/<name>/vN.txt` + metadata: model profile, variables schema, changelog); skill manifests pin prompt versions; prompt changes are evaluated before merge (prompt regression tests, §G).

## E. Agent tool architecture

```mermaid
flowchart TB
    AG[Agent graph node] --> TREQ[Tool call request<br/>typed Pydantic]
    TREQ --> ALLOW{In agent allow-list?}
    ALLOW -- no --> REJ[Rejected + audit]
    ALLOW -- yes --> VAL[Input schema validation<br/>+ budget guard]
    VAL --> AUTHZ[Deterministic authz check<br/>Principal + RLS tenant]
    AUTHZ --> EXEC[In-process execution<br/>timeout + cost budget]
    EXEC --> AUD[(Audit log: run, skill version,<br/>input/output hash, tokens, latency)]
    EXEC --> OUT[Typed result -&gt; graph state]
    EXEC -->|error| TERM[No auto-retry for<br/>non-idempotent nodes -&gt; FAILED]
```

- **Tool contracts:** every tool = typed function (Pydantic in/out) registered in a per-agent allow-list; graph nodes may only call allow-listed tools.
- **Authorization:** every tool executes with the caller's RLS tenant context; permission checks happen in the deterministic authz service — tools receive a `Principal`, never elevate.
- **Input validation:** schema-validated at the boundary; oversized or malformed payloads rejected before execution (token budget guard).
- **Execution boundaries:** tools run in-process (monolith) with per-tool timeout and cost budget; external calls only via ModelGateway/TokenStorePort/integration adapters; no arbitrary shell/network.
- **Audit logging:** every tool invocation logged (run id, agent, skill version, inputs hash, outputs hash, tokens, cost, latency) to the audit stream (ADR-010).
- **Deterministic integration:** FSRS/scheduler/metering/billing are tools with read-only or command APIs; agents may request, never decide.

## F. Memory and learning intelligence

```mermaid
flowchart TB
    SRC[Source chunks] --> CE[Skill S3: concept extraction<br/>provenance chunk_ids]
    CE --> CG[Skill S6: card generation<br/>editable, versioned]
    CG --> DB[(cards + concepts)]
    DB --> SESSION[Active Recall session runner<br/>DETERMINISTIC card selection]
    SESSION --> GRADE[User grade: again/hard/good/easy]
    GRADE --> FSRS[Skill S8: FSRS pure function<br/>next interval + state]
    FSRS --> DUE[(due queue)]
    DUE --> SCHED[S9/S10 scheduler<br/>DETERMINISTIC plan]
    WEAK[Weak-concept signal<br/>deterministic threshold] --> SCHED
    SCHED --> PLAN[Plan / reschedule proposal]
    MASTERY[Concept mastery<br/>deterministic function] --> ANALYTICS[Analytics]
    CG -.agent proposes only.-> MASTERY
```

- **Knowledge extraction:** Knowledge Agent concept-extraction skill produces concepts with `source_chunk_ids` provenance; concept relationship extraction (is-a, part-of, prerequisite) stored as typed edges (P1: used by mind maps; MVP: stored, minimally surfaced).
- **Memory Card generation:** Memory Agent generates two-sided and cloze cards from concepts, each card carrying `concept_id` + provenance; user edits preserved over regeneration (versioned).
- **Active Recall:** session runner is a deterministic service (card selection by FSRS due state); the recall *prompt variants* come from the agent, the *schedule* never does.
- **FSRS integration:** pure domain service; per-user parameter optimization from review history (deterministic optimizer, scheduled job); golden tests against the FSRS reference implementation.
- **Study Coach interaction:** weak-concept signals (from recall history, deterministic thresholds) feed the scheduler's re-planning input; the agent may narrate the plan.
- **Learning progress:** concept mastery = deterministic function (FSRS state + assessment results); analytics read it, agents never write it directly.

## G. Evaluation and observability

| Layer | Method | Gate |
|---|---|---|
| RAG retrieval | golden sets, recall@k / MRR / citation precision, CI on retrieval changes | no >5pt recall drop |
| RAG generation | groundedness check (citations resolve), refusal correctness, answer quality rubric (sampled, P1) | ≥95% cited answers (KPI) |
| Agents | scenario scripts (recorded runs, deterministic assertions on state effects); eval fixtures per skill | all skill fixtures pass |
| Prompts | versioned; regression suite on prompt change; A/B via version pinning | no fixture regression |
| Tracing/metrics | OTEL spans per graph/node/tool/LLM call; token/cost/latency per run (ADR-010) | dashboards live before launch |
| Failure analysis | DLQ + failed-run replay with trace export; weekly cost/latency review | runbook |

## H. Error and fallback paths

```mermaid
flowchart TB
    J[Job/Agent run] --> C{Critical node ok?}
    C -- no --> R{Retryable?}
    R -- yes, attempts left --> B[Backoff + retry]
    R -- no / exhausted --> DLQ[DLQ + alert + replay tool]
    C -- yes --> V{Output validates?}
    V -- no --> FAIL[Run FAILED, trace saved, no partial persistence]
    V -- yes --> OK[Persist (idempotent) + job status ready]
    LLM[ModelGateway] -->|timeout/error| CB[Retry w/ backoff]
    CB -->|still failing| DEG[Graceful degrade: job status failed - retry available]
    RETR[Retrieval] -->|no hits| NR[No-context outcome: answer from nothing is forbidden - return not found]
```

## I. Governance

- **Decision mapping:** this wave adds **D-033** (hybrid retrieval stack: pgvector ANN + PG FTS with RRF fusion; cross-encoder rerank deferred to P1) and **D-034** (agent activation plan: Knowledge/Memory/Tutor MVP; Visual/Application P1 — graphs and skills designed now, activated by feature flag in P1). Both Proposed — Pending User Approval.
- **Traceability:** FR-KE/FR-MC/FR-SC rows extended to reference 04/14 docs and D-033/D-034.
- **Risks / unresolved:** R16 (retrieval quality below gate), R17 (LLM cost drift per user), R18 (prompt-injection via imported content) registered; X1–X12 unchanged; X13 (chunking parameters) set as tuned-by-eval defaults, X14 (reranker model) deferred with P1.
