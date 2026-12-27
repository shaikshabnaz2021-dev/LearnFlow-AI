# Knowledge Engine API Contract

- **Status:** Draft — Proposed, pending review
- **Branch:** `spec/ke-contracts`
- **Base commit:** `c8167c2`
- **Author:** ke-contract-design subagent
- **Covers:** All Knowledge Engine endpoints, /notes, /concepts, POST /ask, POST /sources/{id}/retry, and worker job contracts for `generate_notes` / `generate_concepts`

---

## Overview

This contract specifies the Knowledge Engine API surfaces that are absent or stubbed at HEAD. It is derived from approved source documents (PRD FR-KE-1–FR-KE-5, `03-SYSTEM-ARCHITECTURE.md` §5.3, `04-AI-RAG-ARCHITECTURE.md` §C, `06-API-RESOURCE-DESIGN.md` lines 49–65, `10-PHASE0-EXIT-REVIEW.md` §3 S2-06) and from code-level inspection of `src/api/routes/`, `src/infrastructure/database/models.py`, and `src/api/schemas/`.

All endpoints sit under the base path `/api/v1`. Authentication uses a JWT Bearer token in the `Authorization` header; the user identity is `request.state.user_id` set by the auth middleware. Every response uses the pagination shape `{"next_cursor": string|null, "prev_cursor": string|null, "limit": int, "has_more": bool}` as established by `SourceListResponse`. Every error uses the RFC 9457 ProblemDetail envelope with LearnFlow extensions (see `docs/spec/06-API-ERROR-CONTRACTS.md`).

---

## 1. Shared Types

### 1.1 Pagination Object

```json
{
  "next_cursor": "string | null",
  "prev_cursor": "string | null",
  "limit": 20,
  "has_more": false
}
```

### 1.2 Error Envelope (RFC 9457 + LearnFlow extensions)

```json
{
  "type": "https://api.learnflow.ai/errors/<error-slug>",
  "title": "Human-readable title",
  "status": 404,
  "detail": "Specific message for this occurrence",
  "instance": "/api/v1/sources/abc/notes",
  "error_code": "RESOURCE_NOT_FOUND",
  "trace_id": "uuid",
  "validation_errors": null,
  "retry_after": null
}
```

### 1.3 Job Status Transitions

```
queued → processing → completed
queued → processing → failed
failed → queued  (via retry, only when attempt < max_attempts)
processing → dead_letter  (after max_attempts exhausted)
```

The `jobs.status` CHECK constraint permits: `queued`, `processing`, `completed`, `failed`, `dead_letter`.

A job is retryable when `status = 'failed'` AND `attempt < max_attempts`. The `generate_notes` and `generate_concepts` job types run on `worker-ai` via the `ai-queue`.

---

## 2. Endpoint Inventory

### 2.1 Sources — Stubbed Handlers (lines 524–602 of `src/api/routes/sources.py`)

#### `GET /sources/{source_id}/notes`

Returns the current (highest-version) AI-generated note for the given source. Each source has at most one "current" note; prior versions are accessible via `GET /notes/{note_id}/versions`.

**Authentication:** Required (Bearer JWT)

**Path parameters:**
- `source_id` — UUID, required

**Request body:** none

**Response `200 OK`:**
```json
{
  "id": "uuid",
  "source_id": "uuid",
  "title": "string",
  "content_md": "string",
  "version": 1,
  "citations": {
    "<claim_id>": "<chunk_uuid>"
  },
  "created_at": "2026-01-01T00:00:00Z",
  "updated_at": "2026-01-01T00:00:00Z"
}
```

**Status codes:**
- `200 OK` — note exists and belongs to the authenticated user's source
- `404 Not Found` — source not found, source belongs to another user (security: no cross-tenant existence leak), or no note has been generated yet
- `401 Unauthorized` — missing or invalid JWT

**Error scenarios:**
- Source exists but no note generated yet → `404` with `error_code: "RESOURCE_NOT_FOUND"`, detail "No notes found for this source. Use POST /sources/{id}/notes to trigger generation."
- Source belongs to another user → `404` (indistinguishable from missing; per D-039 / security invariant)

---

#### `POST /sources/{source_id}/notes`

Enqueues a `generate_notes` AI job for the source. If a note already exists, this creates a new version. The existing note is not deleted until the job completes successfully.

**Authentication:** Required (Bearer JWT)

**Path parameters:**
- `source_id` — UUID, required

**Request body:** empty or `{}`

**Response `202 Accepted`:**
```json
{
  "job_id": "uuid",
  "source_id": "uuid",
  "status": "queued",
  "message": "Note generation job enqueued"
}
```

**Status codes:**
- `202 Accepted` — job enqueued; poll `GET /jobs/{job_id}` for status
- `404 Not Found` — source not found (or cross-tenant)
- `409 Conflict` — a `generate_notes` job for this source is already `queued` or `processing`; `error_code: "STATE_CONFLICT"`, detail "Note generation already in progress for this source."
- `403 Forbidden` — `error_code: "QUOTA_EXHAUSTED"` when daily AI generation quota reached
- `422 Unprocessable Entity` — source status is not `ready` (chunking + embedding must be complete before note generation); `error_code: "STATE_CONFLICT"`, detail "Source must be in 'ready' status before generating notes. Current status: {status}."
- `401 Unauthorized` — missing or invalid JWT

---

#### `GET /sources/{source_id}/concepts`

Returns the list of concepts extracted from the given source.

**Authentication:** Required (Bearer JWT)

**Path parameters:**
- `source_id` — UUID, required

**Query parameters:**
- `cursor` — string, optional, pagination cursor
- `limit` — integer, 1–100, default 20

**Response `200 OK`:**
```json
{
  "items": [
    {
      "id": "uuid",
      "source_id": "uuid",
      "name": "string",
      "definition": "string | null",
      "description": "string | null",
      "aliases": ["string"],
      "relationships": { "<concept_id>": "<relation_type>" },
      "mastery_score": 0.0,
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    }
  ],
  "pagination": {
    "next_cursor": "string | null",
    "prev_cursor": "string | null",
    "limit": 20,
    "has_more": false
  }
}
```

**Status codes:**
- `200 OK` — zero or more concepts (empty list when none generated yet)
- `404 Not Found` — source not found (or cross-tenant)
- `401 Unauthorized`

---

#### `POST /sources/{source_id}/retry`

Retries a failed source import job. This is distinct from `POST /sources/{source_id}/notes`: it retries the _ingest pipeline_ (`ingest_extract` / `ingest_chunk` / `ingest_embed`), not AI generation.

**Authentication:** Required (Bearer JWT)

**Path parameters:**
- `source_id` — UUID, required

**Request body:**
```json
{
  "force": false
}
```
- `force` — boolean, optional, default `false`. When `true`, allows re-queuing even if `attempt >= max_attempts` by resetting the counter. Requires `force: true` to be explicit; never coerced silently.

**Job state transitions permitted:**
- `failed` with `attempt < max_attempts` → `queued` (normal retry)
- `failed` with `attempt >= max_attempts` AND `force: true` → `queued` with `attempt` reset to 0 and `max_attempts` preserved

**Response `202 Accepted`:**
```json
{
  "id": "uuid",
  "job_id": "uuid",
  "status": "queued",
  "message": "Source import retry enqueued"
}
```

**Job fields updated on retry:**
- `status`: `queued`
- `locked_by`: `null`
- `locked_at`: `null`
- `error_message`: `null`
- `attempt`: unchanged (or reset to `0` when `force: true`)
- `updated_at`: now

**Status codes:**
- `202 Accepted` — retry enqueued
- `404 Not Found` — source not found (or cross-tenant); `error_code: "RESOURCE_NOT_FOUND"`
- `409 Conflict` — source is not in `failed` status; `error_code: "STATE_CONFLICT"`, detail "Source import can only be retried when status is 'failed'. Current status: {status}."
- `409 Conflict` — job exhausted max attempts and `force` not set; `error_code: "STATE_CONFLICT"`, detail "Max retry attempts reached ({max_attempts}). Set force=true to override."
- `401 Unauthorized`
- `422 Unprocessable Entity` — `force` is not a boolean

---

### 2.2 Notes Resource (`/notes`)

#### `GET /notes`

Lists all notes for the authenticated user, paginated.

**Authentication:** Required

**Query parameters:**
- `cursor` — string, optional
- `limit` — integer, 1–100, default 20
- `source_id` — UUID, optional filter by source
- `sort` — string, default `-updated_at`; allowed values: `updated_at`, `-updated_at`, `created_at`, `-created_at`, `title`, `-title`

**Response `200 OK`:**
```json
{
  "items": [
    {
      "id": "uuid",
      "source_id": "uuid",
      "title": "string",
      "content_md": "string",
      "version": 1,
      "citations": { "<claim_id>": "<chunk_uuid>" },
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    }
  ],
  "pagination": {
    "next_cursor": "string | null",
    "prev_cursor": "string | null",
    "limit": 20,
    "has_more": false
  }
}
```

**Status codes:**
- `200 OK` — zero or more notes
- `401 Unauthorized`
- `422 Unprocessable Entity` — invalid `sort` value or malformed UUID in `source_id`

---

#### `GET /notes/{note_id}`

Returns a single note by ID.

**Authentication:** Required

**Path parameters:**
- `note_id` — UUID, required

**Response `200 OK`:** same shape as single item in `GET /notes`

**Status codes:**
- `200 OK`
- `404 Not Found` — note not found or belongs to another user
- `401 Unauthorized`

---

#### `PATCH /notes/{note_id}`

Updates a note's content. Per FR-KE-4, every edit creates a new version row; the note's `version` counter increments and the previous content is preserved as a version record (using `parent_note_id` chain in the `notes` table). The current row's `content_md`, `title`, and `citations` are updated in place; the prior row is kept with its original content referenced by `parent_note_id`.

**Authentication:** Required

**Path parameters:**
- `note_id` — UUID, required

**Request body:**
```json
{
  "title": "string | null",
  "content_md": "string | null",
  "citations": { "<claim_id>": "<chunk_uuid>" }
}
```
At least one field must be provided. All fields are optional (PATCH semantics: only provided fields are updated).

**Validation rules:**
- `title`: string, 1–500 characters, whitespace-stripped; required if provided (not empty string)
- `content_md`: string, 1–50000 characters; required if provided
- `citations`: object where keys are non-empty strings and values are UUID strings; optional

**Response `200 OK`:** updated note in the same shape as `GET /notes/{id}`

**Status codes:**
- `200 OK`
- `404 Not Found`
- `422 Unprocessable Entity` — no updatable fields in body, or field constraint violated
- `401 Unauthorized`

[OPEN DECISION OD-1: Version storage mechanism — specs require preserving prior versions on PATCH, and the `notes` table uses `parent_note_id` (self-referential FK) to chain versions. This creates a linked list; `GET /notes/{id}/versions` traverses the chain. Options: (a) keep `parent_note_id` chain as-is — simple but requires recursive CTE for version listing; (b) add a separate `note_versions` table with `note_id` FK and `version_number` — cleaner query, requires a migration; (c) store versions in JSONB `previous_versions` column — no joins, but loses referential integrity. Requires user approval before schema change. The current `notes` model only has `parent_note_id`; no `note_versions` table exists.]

---

#### `GET /notes/{note_id}/versions`

Lists all versions of a note in reverse chronological order.

**Authentication:** Required

**Path parameters:**
- `note_id` — UUID, required. Must be the _current_ (highest-version) note ID.

**Query parameters:**
- `cursor` — string, optional
- `limit` — integer, 1–50, default 20

**Response `200 OK`:**
```json
{
  "items": [
    {
      "id": "uuid",
      "version": 3,
      "title": "string",
      "content_md": "string",
      "created_at": "2026-01-01T00:00:00Z"
    }
  ],
  "pagination": {
    "next_cursor": "string | null",
    "prev_cursor": "string | null",
    "limit": 20,
    "has_more": false
  }
}
```

**Status codes:**
- `200 OK` — one or more versions (the current version is always version 1 or more)
- `404 Not Found`
- `401 Unauthorized`

---

#### `POST /notes/{note_id}/restore`

Restores a previous version of a note by creating a new version row whose content matches the target version. Does not delete any existing version rows.

**Authentication:** Required

**Path parameters:**
- `note_id` — UUID, required (the current note ID, not the version ID)

**Request body:**
```json
{
  "version": 2
}
```
- `version` — integer, required, ≥ 1; must correspond to an existing version in the note's version chain

**Response `200 OK`:** the updated (restored) note, same shape as `GET /notes/{id}`, with `version` incremented to the new current version number

**Status codes:**
- `200 OK`
- `404 Not Found` — note not found, or specified version does not exist
- `422 Unprocessable Entity` — `version` missing or ≤ 0
- `401 Unauthorized`

---

### 2.3 Concepts Resource (`/concepts`)

#### `GET /concepts`

Lists all concepts for the authenticated user, paginated.

**Authentication:** Required

**Query parameters:**
- `cursor` — string, optional
- `limit` — integer, 1–100, default 20
- `source_id` — UUID, optional filter
- `sort` — string, default `-created_at`; allowed values: `created_at`, `-created_at`, `updated_at`, `-updated_at`, `name`, `-name`, `mastery_score`, `-mastery_score`

**Response `200 OK`:**
```json
{
  "items": [
    {
      "id": "uuid",
      "source_id": "uuid | null",
      "name": "string",
      "definition": "string | null",
      "description": "string | null",
      "aliases": ["string"],
      "relationships": { "<concept_id>": "<relation_type>" },
      "mastery_score": 0.75,
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    }
  ],
  "pagination": {
    "next_cursor": "string | null",
    "prev_cursor": "string | null",
    "limit": 20,
    "has_more": false
  }
}
```

**Status codes:**
- `200 OK`
- `401 Unauthorized`
- `422 Unprocessable Entity` — invalid query parameters

---

#### `GET /concepts/{concept_id}`

Returns a single concept by ID.

**Authentication:** Required

**Path parameters:**
- `concept_id` — UUID, required

**Response `200 OK`:** same shape as single item in `GET /concepts`

**Status codes:**
- `200 OK`
- `404 Not Found`
- `401 Unauthorized`

---

#### `GET /concepts/{concept_id}/mastery`

Returns mastery details for a concept, including the most recent mastery snapshot and review history summary.

**Authentication:** Required

**Path parameters:**
- `concept_id` — UUID, required

**Response `200 OK`:**
```json
{
  "concept_id": "uuid",
  "concept_name": "string",
  "mastery_score": 0.75,
  "total_reviews": 12,
  "successful_reviews": 9,
  "last_reviewed": "2026-01-01T00:00:00Z",
  "trend": "improving | stable | declining"
}
```

**Status codes:**
- `200 OK`
- `404 Not Found` — concept not found, or no mastery data yet (returns 404 when no `concept_mastery_snapshots` row exists; a default-zero response is not returned to avoid misleading data)
- `401 Unauthorized`

[OPEN DECISION OD-2: Mastery endpoint when no snapshot exists — options: (a) return `404` as above; (b) return `200` with all-zero values and a `"status": "not_started"` indicator. Option (a) is simpler and consistent with "no data = not found". Option (b) is friendlier for UI that always renders a mastery card. Requires user decision.]

---

#### `GET /concepts/{concept_id}/sources`

Returns the source chunks that cite this concept, via `concept_source_links`.

**Authentication:** Required

**Path parameters:**
- `concept_id` — UUID, required

**Query parameters:**
- `cursor` — string, optional
- `limit` — integer, 1–100, default 20

**Response `200 OK`:**
```json
{
  "concept_id": "uuid",
  "concept_name": "string",
  "source_citations": [
    {
      "chunk_id": "uuid",
      "source_id": "uuid",
      "source_title": "string",
      "relevance": 0.95,
      "content_preview": "string (first 300 chars of chunk content)"
    }
  ],
  "pagination": {
    "next_cursor": "string | null",
    "prev_cursor": "string | null",
    "limit": 20,
    "has_more": false
  }
}
```

**Status codes:**
- `200 OK` — zero or more citations
- `404 Not Found`
- `401 Unauthorized`

---

### 2.4 Grounded Q&A (`POST /ask`)

Implements FR-KE-5 (ask-your-docs grounded Q&A). This is a synchronous interactive endpoint backed by the Tutor Agent graph (per `03-SYSTEM-ARCHITECTURE.md` §5.3 and `04-AI-RAG-ARCHITECTURE.md` §C). The endpoint invokes `RetrievalPort.hybrid_search` (RRF: pgvector + FTS, k=60 per D-033) followed by context construction and `ModelGateway.complete`.

[OPEN DECISION OD-3: Synchronous vs streaming — `10-PHASE0-EXIT-REVIEW.md` §3 S2-06 says "Streaming response with citations"; `04-AI-RAG-ARCHITECTURE.md` §D references `stream` as a ModelGateway capability; `03-SYSTEM-ARCHITECTURE.md` §5.3 uses "response with chunk citations" without specifying streaming; PRD FR-KE-5 says "grounded Q&A" with no streaming qualifier. Options: (a) synchronous JSON — `200 OK` with full answer; easier to implement, simpler frontend contract; (b) SSE streaming — `text/event-stream`, each chunk emitted as a data event, citations emitted as a final event; matches S2-06 wording; (c) chunked JSON transfer — keep `application/json` but stream the HTTP body. Recommendation if user approves streaming: option (b) SSE with a stable JSON fallback for environments that don't support SSE. This contract specifies **synchronous JSON (option a)** as the base, with an SSE shape noted separately. User approval required before implementing streaming. Implementors must not silently choose streaming.]

**Authentication:** Required

**Method/Path:** `POST /ask`

**Request body:**
```json
{
  "question": "string",
  "source_ids": ["uuid"],
  "k": 10
}
```
- `question` — string, required, 1–2000 characters, whitespace-stripped
- `source_ids` — array of UUIDs, optional; when provided, restricts retrieval to those sources; all must belong to the authenticated user (non-owned IDs silently excluded)
- `k` — integer, optional, 1–50, default 10; number of chunks to retrieve before context assembly

**Response `200 OK` (answer found):**
```json
{
  "answer": "string",
  "citations": [
    {
      "chunk_id": "uuid",
      "source_id": "uuid",
      "source_title": "string",
      "passage": "string",
      "confidence": 0.87
    }
  ],
  "retrieved_chunk_count": 10,
  "model_profile": "text-gen/standard",
  "insufficient_evidence": false,
  "question": "string"
}
```

**Response `200 OK` (insufficient evidence):**
When the retrieval returns fewer than `min_evidence_chunks` relevant passages (threshold configurable, default 1), or when the answer-validation skill determines no citation can be mapped to the retrieved set:
```json
{
  "answer": "I couldn't find enough information in your sources to answer this question.",
  "citations": [],
  "retrieved_chunk_count": 0,
  "model_profile": "text-gen/standard",
  "insufficient_evidence": true,
  "question": "string"
}
```

The insufficient-evidence outcome is **always HTTP 200** (not 404 or 422). It is a valid first-class Q&A outcome per `04-AI-RAG-ARCHITECTURE.md` ("'not found in your sources' is a first-class outcome"). The client must check `insufficient_evidence: true` to show the appropriate UI state (empty state, prompt to add more sources).

**Citation structure:**
- `chunk_id` — UUID of the source chunk used in context
- `source_id` — UUID of the source the chunk belongs to
- `source_title` — human-readable source title (denormalized from `sources.title`)
- `passage` — the verbatim chunk content used (not truncated); client uses for citation modal per D-047
- `confidence` — float 0.0–1.0, the RRF score of the chunk normalized to [0,1]; not an LLM-generated confidence

**Answer validation:**
Per `04-AI-RAG-ARCHITECTURE.md`, every answer claim must map to a chunk in `citations[].chunk_id`. If the ModelGateway response contains claims without matching chunk IDs in the retrieved set, those claims are stripped before the response is returned. If stripping leaves no supported answer, the response degrades to `insufficient_evidence: true`.

**Status codes:**
- `200 OK` — always, for both answered and insufficient-evidence outcomes
- `401 Unauthorized`
- `422 Unprocessable Entity` — `question` missing or empty, `k` out of range, non-UUID in `source_ids`
- `429 Too Many Requests` — user has exhausted their AI generation quota
- `503 Service Unavailable` — ModelGateway provider unavailable after retries; `error_code: "PROVIDER_UNAVAILABLE"`; body includes `retry_after` seconds

**SSE streaming shape (not yet approved; noted for future reference per OD-3):**
If streaming is approved, the endpoint returns `Content-Type: text/event-stream`. Each token is emitted as:
```
data: {"type":"token","delta":"word "}
```
Citations are emitted as a final event:
```
data: {"type":"citations","citations":[...]}
data: {"type":"done","insufficient_evidence":false}
```

---

## 3. Notes / Concepts Persistence Mapping

The table below maps every field in the response schemas above to database columns in the `notes`, `concepts`, and `concept_source_links` tables as they exist at HEAD (migration `012_pgvector_setup`).

### 3.1 Notes Table Mapping

| Response field | DB column (`notes`) | Status |
|---|---|---|
| `id` | `notes.id` UUID PK | ✅ Exists |
| `source_id` | `notes.source_id` UUID FK | ✅ Exists |
| `user_id` (implicit, RLS) | `notes.user_id` UUID FK | ✅ Exists |
| `title` | `notes.title` TEXT | ✅ Exists |
| `content_md` | `notes.content_md` TEXT | ✅ Exists |
| `version` | `notes.version` INTEGER | ✅ Exists |
| `citations` | `notes.citations` JSONB | ✅ Exists |
| `created_at` | `notes.created_at` TIMESTAMPTZ | ✅ Exists |
| `updated_at` | `notes.updated_at` TIMESTAMPTZ | ✅ Exists |
| version list (prior versions) | `notes.parent_note_id` self-ref FK | ✅ Exists (linked list pattern) |

**No missing columns in the notes table** for the fields specified above. The version history is encoded as a `parent_note_id` chain; `GET /notes/{id}/versions` must traverse this chain via a recursive CTE or application-layer loop.

[OPEN DECISION OD-1 (repeated): Version traversal strategy — the linked-list approach works but a separate `note_versions` table would be cleaner for pagination. See OD-1 above.]

### 3.2 Concepts Table Mapping

| Response field | DB column (`concepts`) | Status |
|---|---|---|
| `id` | `concepts.id` UUID PK | ✅ Exists |
| `source_id` | `concepts.source_id` UUID FK nullable | ✅ Exists |
| `user_id` (implicit, RLS) | `concepts.user_id` UUID FK | ✅ Exists |
| `name` | `concepts.name` TEXT | ✅ Exists |
| `definition` | `concepts.definition` TEXT nullable | ✅ Exists |
| `description` | `concepts.description` TEXT nullable | ✅ Exists |
| `aliases` | `concepts.aliases` JSONB (array) | ✅ Exists |
| `relationships` | `concepts.relationships` JSONB (object) | ✅ Exists |
| `mastery_score` | `concepts.mastery_score` NUMERIC(3,2) | ✅ Exists |
| `created_at` | `concepts.created_at` TIMESTAMPTZ | ✅ Exists |
| `updated_at` | `concepts.updated_at` TIMESTAMPTZ | ✅ Exists |

**No missing columns** for the concept list / detail endpoints.

### 3.3 Concept Source Links Table Mapping

| Response field (`/concepts/{id}/sources`) | DB column | Status |
|---|---|---|
| `concept_id` | `concept_source_links.concept_id` UUID PK | ✅ Exists |
| `chunk_id` | `concept_source_links.chunk_id` UUID FK | ✅ Exists |
| `relevance` | `concept_source_links.relevance` NUMERIC(3,2) | ✅ Exists |
| `source_id` (from join) | `source_chunks.source_id` via chunk JOIN | ✅ Exists (join required) |
| `source_title` (from join) | `sources.title` via chunk → source JOIN | ✅ Exists (double join required) |
| `content_preview` | `source_chunks.content` (first 300 chars) | ✅ Exists |

### 3.4 Mastery Snapshot Mapping (`GET /concepts/{id}/mastery`)

| Response field | DB column (`concept_mastery_snapshots`) | Status |
|---|---|---|
| `concept_id` | `concept_mastery_snapshots.concept_id` FK | ✅ Exists |
| `mastery_score` | `concept_mastery_snapshots.mastery_score` NUMERIC(3,2) | ✅ Exists |
| `total_reviews` | `concept_mastery_snapshots.total_reviews` INT | ✅ Exists |
| `successful_reviews` | `concept_mastery_snapshots.successful_reviews` INT | ✅ Exists |
| `last_reviewed` | `concept_mastery_snapshots.snapshot_at` TIMESTAMPTZ | ✅ Exists |
| `trend` | ❌ Not in DB | **[OPEN DECISION OD-4]** |
| `concept_name` | `concepts.name` via JOIN | ✅ Exists (join required) |

[OPEN DECISION OD-4: `trend` field in mastery response — the `concept_mastery_snapshots` table stores point-in-time snapshots but has no `trend` column. Options: (a) compute trend at query time by comparing the two most recent snapshots (requires a subquery or window function); (b) add a `trend` column (`improving | stable | declining`) updated by the worker on each snapshot write; (c) drop the `trend` field from the API response and add it in P1 expanded analytics. Recommendation: option (c) for MVP — omit `trend` from the response or return `null`; add it in P1 when the analytics pipeline is built. Requires user approval.]

### 3.5 Q&A Response Mapping

| Response field (`POST /ask`) | Storage | Status |
|---|---|---|
| `answer` | Not persisted (ephemeral) | ✅ By design (audit log via telemetry, D-026) |
| `citations[].chunk_id` | `source_chunks.id` read-only | ✅ Exists |
| `citations[].source_id` | `source_chunks.source_id` | ✅ Exists |
| `citations[].source_title` | `sources.title` via join | ✅ Exists |
| `citations[].passage` | `source_chunks.content` | ✅ Exists |
| `citations[].confidence` | Computed from RRF score | ✅ Computed |
| `model_profile` | Returned from `ModelGateway.complete` | ✅ Computed |
| `retrieved_chunk_count` | Computed from `RetrievalPort` result | ✅ Computed |
| `insufficient_evidence` | Computed by answer-validation skill | ✅ Computed |

[OPEN DECISION OD-5: Q&A interaction persistence — `04-AI-RAG-ARCHITECTURE.md` says "persistence of interaction (audit, cost)" but no `qa_interactions` or `ask_logs` table exists in the current 29-entity ERD. Options: (a) write each Q&A exchange to `audit_logs` JSONB with `event_type: 'qa_ask'` — no schema change; (b) create a new `qa_interactions` table with `question`, `answer`, `citation_chunk_ids[]`, `model_profile`, `tokens_used`, `user_id`, `created_at` — cleaner queryable history, but requires a migration; (c) log only to CloudWatch/OpenTelemetry traces (D-026) — no DB record. Option (a) is lowest friction for MVP. Requires user approval before any schema change.]

---

## 4. Retry Semantics (`POST /sources/{source_id}/retry`)

### 4.1 State Machine

The retry handler operates on the `jobs` table row whose `job_type` is the most recent ingest job (`ingest_extract`) for the given `source_id`.

```
Current job status    force param    Result
─────────────────     ───────────    ──────────────────────────────────────
failed                false          queued if attempt < max_attempts; else 409
failed                true           queued, attempt reset to 0
queued                any            409 STATE_CONFLICT (already queued)
processing            any            409 STATE_CONFLICT (already running)
completed             any            409 STATE_CONFLICT (source is not failed)
dead_letter           false          409 STATE_CONFLICT (exhausted; use force)
dead_letter           true           queued, attempt reset to 0
```

The source's own `status` field also changes: `failed → queued` when the job is re-queued.

### 4.2 Job Fields Updated

```sql
UPDATE jobs
SET status = 'queued',
    locked_by = NULL,
    locked_at = NULL,
    error_message = NULL,
    attempt = CASE WHEN :force THEN 0 ELSE attempt END,
    updated_at = now()
WHERE id = :job_id
  AND user_id = :user_id;

UPDATE sources
SET status = 'queued',
    error_message = NULL,
    updated_at = now()
WHERE id = :source_id
  AND user_id = :user_id;
```

Both updates must be in the same transaction; if either fails the transaction rolls back and a `500` is returned.

### 4.3 Error Handling

| Failure | Recovery | Caller receives |
|---|---|---|
| Source not found (or cross-tenant) | Fatal | `404 RESOURCE_NOT_FOUND` |
| Source not in failed state | Fatal (business rule) | `409 STATE_CONFLICT` |
| Max attempts reached and force=false | Fatal (business rule) | `409 STATE_CONFLICT` |
| DB update fails | Logged at ERROR, non-retryable from client perspective | `500 INTERNAL_ERROR` with `trace_id` |
| SQS enqueue fails after DB update | Outbox relay will re-enqueue (D-022/D-032); transactional outbox pattern | `202` returned; relay picks up within poll interval |

---

## 5. Worker Job Contracts

### 5.1 `generate_notes` Job

**Queue:** `ai-queue`  
**Worker:** `worker-ai` (module `src.workers.ai_worker`, currently absent — see reconciliation report §5 B-9)

#### 5.1.1 Input Payload (`jobs.payload`)

```json
{
  "source_id": "uuid",
  "user_id": "uuid",
  "force_regenerate": false
}
```
- `source_id` — UUID of the source to generate notes for
- `user_id` — UUID of the owning user; worker sets RLS tenant context from this value
- `force_regenerate` — boolean; when `false`, the worker checks whether a note already exists and skips if one does (idempotency); when `true`, always creates a new version

#### 5.1.2 Processing Steps

1. Worker reads the job row; sets `status = 'processing'`, `started_at = now()`, `locked_by = worker_instance_id`.
2. Sets `SET LOCAL app.current_user_id = payload.user_id` before any DB read/write.
3. Calls `RetrievalPort.hybrid_search` to fetch the top-k chunks for the source (all chunks, not query-based, using a source-scoped retrieval).
4. Calls `ModelGateway.complete` with the `generate_notes` skill prompt, passing chunks as context.
5. Parses structured output: `{title, content_md, citations: {claim_id: chunk_id}}`.
6. Writes the note row to the `notes` table (new version if one exists, incrementing `version` and setting `parent_note_id`).
7. Writes `status = 'completed'`, `result = {note_id: "uuid", version: N}`, `completed_at = now()` to the jobs row.
8. Updates `sources.status` to `ready` if it was `embedding` (notes are generated post-embedding).

#### 5.1.3 Output Payload (`jobs.result` on success)

```json
{
  "note_id": "uuid",
  "source_id": "uuid",
  "version": 1
}
```

#### 5.1.4 Error Payload (`jobs.result` on failure, `jobs.status = 'failed'`)

```json
{
  "error_code": "JOB_FAILED | JOB_TIMEOUT | PROVIDER_UNAVAILABLE",
  "message": "string",
  "retryable": true,
  "details": {
    "step": "retrieval | model_call | db_write",
    "provider_error": "string | null"
  },
  "trace_id": "uuid"
}
```

#### 5.1.5 Status Transitions

```
queued → processing  (worker picks up job)
processing → completed  (note written successfully)
processing → failed  (any step raises unrecoverable error; attempt < max_attempts → eligible for retry)
failed → queued  (retry via POST /sources/{id}/notes or POST /jobs/{id}/retry)
processing → dead_letter  (attempt == max_attempts on this run)
```

#### 5.1.6 Idempotency

The job's `idempotency_key` is `generate_notes:{source_id}:{timestamp_epoch}`. Re-triggering for the same source creates a new job row (new idempotency key), not a duplicate. The worker checks whether a note already exists for the source; if `force_regenerate = false` and a note exists, the worker writes `status = 'completed'` with the existing `note_id` without calling the LLM. This prevents duplicate AI spend on accidental re-trigger.

#### 5.1.7 Error Handling per Step

| Step | Failure condition | Recoverable | Action |
|---|---|---|---|
| DB read (fetch source) | Source deleted between job enqueue and processing | Fatal | Mark `failed`, write error payload, do not retry |
| `RetrievalPort.hybrid_search` | FTS SQL error (see B-8 in reconciliation report) | Fatal until B-8 fixed | Mark `failed`; `retryable: false` |
| `ModelGateway.complete` | Provider 429 / 5xx | Recoverable | Retry up to 3× with exponential backoff inside the gateway; if exhausted, mark job `failed`, `retryable: true` |
| `ModelGateway.complete` | Token budget exceeded | Fatal | Mark `failed`, `error_code: "QUOTA_EXHAUSTED"`, `retryable: false`; notify user |
| DB write (notes row) | Unique constraint / serialization | Recoverable | Retry once; if still fails, mark `failed` |
| DB write (jobs row) | Connection error | Recoverable | Worker retries the job pick-up; visibility timeout ensures at-least-once delivery |

---

### 5.2 `generate_concepts` Job

**Queue:** `ai-queue`  
**Worker:** `worker-ai`

#### 5.2.1 Input Payload (`jobs.payload`)

```json
{
  "source_id": "uuid",
  "user_id": "uuid",
  "force_regenerate": false
}
```

#### 5.2.2 Processing Steps

1. Worker reads the job; sets `processing`, RLS context.
2. Fetches all chunks for the source from `source_chunks`.
3. Calls `ModelGateway.complete` with the `generate_concepts` skill prompt (from `src/skills/generate_concepts/`).
4. Parses structured output: array of `{name, definition, description, aliases, relationships: {concept_id: relation_type}}`.
5. For each concept:
   a. Upserts a `concepts` row (match on `user_id + name` for dedup; if exists and `force_regenerate=false`, skips).
   b. For each cited chunk in the concept's citations, upserts a `concept_source_links` row `(concept_id, chunk_id, relevance)`.
6. Writes `status = 'completed'`, `result = {concept_count: N, concept_ids: ["uuid"]}`.

#### 5.2.3 Output Payload (`jobs.result` on success)

```json
{
  "source_id": "uuid",
  "concept_count": 12,
  "concept_ids": ["uuid"]
}
```

#### 5.2.4 Error Payload (`jobs.result` on failure)

Same shape as `generate_notes` error payload (§5.1.4), with `step` values: `"chunk_fetch | model_call | concept_upsert | link_upsert"`.

#### 5.2.5 Status Transitions

Same as `generate_notes` (§5.1.5).

#### 5.2.6 Idempotency

Idempotency key: `generate_concepts:{source_id}:{timestamp_epoch}`. Concept upsert uses `(user_id, name)` as the natural key; re-running does not duplicate concepts, only updates `description`/`aliases`/`relationships` if changed and `force_regenerate=true`.

[OPEN DECISION OD-6: Concept deduplication key — the `concepts` table has no unique constraint on `(user_id, name)`. Upserting on this pair requires either: (a) a unique index migration on `(user_id, name)`; (b) a SELECT-then-INSERT/UPDATE pattern in the worker; (c) always inserting new rows and treating each generation as independent (duplicates allowed). Option (a) is cleanest and aligns with the intent; requires a migration. Option (b) works without schema change but has a race condition under concurrent generation. Requires user approval before schema change.]

#### 5.2.7 Error Handling per Step

Same matrix as `generate_notes` (§5.1.7), with the concept-upsert and link-upsert steps being recoverable (retry once on DB error).

---

### 5.3 Worker Read/Write Pattern for `jobs` Table

Both workers use this pattern for all job types:

```python
# 1. Acquire job atomically (advisory lock pattern)
SELECT id, payload, attempt, max_attempts
FROM jobs
WHERE status = 'queued'
  AND job_type IN ('generate_notes', 'generate_concepts')
ORDER BY queued_at
LIMIT 1
FOR UPDATE SKIP LOCKED;

# 2. Mark processing
UPDATE jobs
SET status = 'processing',
    locked_by = :worker_instance_id,
    locked_at = now(),
    started_at = COALESCE(started_at, now()),
    attempt = attempt + 1,
    updated_at = now()
WHERE id = :job_id;

# 3. Set tenant context (before any user data access)
SET LOCAL app.current_user_id = :user_id;

# 4a. On success: mark completed
UPDATE jobs
SET status = 'completed',
    result = :result_json,
    completed_at = now(),
    locked_by = NULL,
    locked_at = NULL,
    updated_at = now()
WHERE id = :job_id;

# 4b. On failure: mark failed or dead_letter
UPDATE jobs
SET status = CASE
    WHEN attempt >= max_attempts THEN 'dead_letter'
    ELSE 'failed'
END,
    result = :error_json,
    locked_by = NULL,
    locked_at = NULL,
    error_message = :error_message,
    updated_at = now()
WHERE id = :job_id;
```

The visibility timeout for `generate_notes` is 300 seconds (5 min); for `generate_concepts` is 180 seconds (3 min). These exceed the worst-case ModelGateway call duration per the gateway timeout of 30 seconds × 3 retries + margin.

---

## 6. Open Decisions

| ID | Description | Conflict / Gap | Options (brief) | Status |
|---|---|---|---|---|
| OD-1 | Version storage for notes | `notes` table uses `parent_note_id` linked list; no `note_versions` table | (a) keep linked list (recursive CTE); (b) add `note_versions` table (migration); (c) JSONB | **Proposed — pending user approval** |
| OD-2 | Mastery endpoint when no snapshot | `concept_mastery_snapshots` may be empty for a concept | (a) return 404; (b) return 200 with zero values | **Proposed — pending user approval** |
| OD-3 | Streaming vs JSON for `POST /ask` | S2-06 says "streaming"; §5.3 architecture says "response with citations" (ambiguous); PRD says "grounded Q&A" | (a) synchronous JSON (this contract's default); (b) SSE streaming | **Proposed — pending user approval** |
| OD-4 | `trend` field in mastery response | No DB column; would require computation or migration | (a) compute from two snapshots; (b) add column; (c) omit for MVP | **Proposed — pending user approval** |
| OD-5 | Q&A interaction persistence | No `qa_interactions` table in 29-entity ERD | (a) `audit_logs` JSONB; (b) new table; (c) telemetry only | **Proposed — pending user approval** |
| OD-6 | Concept dedup key | No unique constraint on `(user_id, name)` in `concepts` | (a) unique index migration; (b) SELECT-then-INSERT; (c) allow duplicates | **Proposed — pending user approval** |
| OD-7 | FTS retrieval defect in `RetrievalPort` | Reconciliation report B-8: `fts_search` / `hybrid_search` reference a non-existent `sc.fts_vector` column; FTS bind passes raw `&`-joined string where a tsquery is required | Must be fixed before `generate_notes` or `POST /ask` can function | **Blocking — requires code fix before KE endpoints can be tested** |
| OD-8 | `worker-ai` module absence | Reconciliation report B-9: `src/workers/ai_worker.py` does not exist | Must be created before `generate_notes` / `generate_concepts` jobs can run | **Blocking — requires code creation** |

---

## 7. Traceability Table

| Contract Item | FR-KE IDs | Decision IDs | Source spec + section |
|---|---|---|---|
| `GET /sources/{id}/notes` | FR-KE-1, FR-KE-3 | D-020, D-028 | `06-API-RESOURCE-DESIGN.md` lines 56–57 |
| `POST /sources/{id}/notes` | FR-KE-1, FR-KE-4 | D-020, D-022, D-028, D-031 | `06-API-RESOURCE-DESIGN.md` lines 56–57 |
| `GET /sources/{id}/concepts` | FR-KE-2, FR-KE-3 | D-020, D-028 | `06-API-RESOURCE-DESIGN.md` line 58 |
| `POST /sources/{id}/retry` | FR-KB-4 | D-022 | `06-API-RESOURCE-DESIGN.md` line 60; reconciliation §5 |
| `GET /notes` | FR-KE-1, FR-KE-4 | D-040 | `06-API-RESOURCE-DESIGN.md` lines 62–66 |
| `GET /notes/{id}` | FR-KE-1, FR-KE-4 | D-040 | `06-API-RESOURCE-DESIGN.md` line 63 |
| `PATCH /notes/{id}` | FR-KE-4 | D-040, D-042 | `06-API-RESOURCE-DESIGN.md` line 64 |
| `GET /notes/{id}/versions` | FR-KE-4 | D-040 | `06-API-RESOURCE-DESIGN.md` line 65 |
| `POST /notes/{id}/restore` | FR-KE-4 | D-040 | `06-API-RESOURCE-DESIGN.md` line 66 |
| `GET /concepts` | FR-KE-2 | D-040 | `06-API-RESOURCE-DESIGN.md` lines 50–53 |
| `GET /concepts/{id}` | FR-KE-2 | D-040 | `06-API-RESOURCE-DESIGN.md` line 51 |
| `GET /concepts/{id}/mastery` | FR-KE-2 | D-040, D-043 | `06-API-RESOURCE-DESIGN.md` line 52 |
| `GET /concepts/{id}/sources` | FR-KE-2, FR-KE-3 | D-040 | `06-API-RESOURCE-DESIGN.md` line 53 |
| `POST /ask` | FR-KE-5 | D-020, D-021, D-033, D-034 | PRD §4.2 FR-KE-5; `03-SYSTEM-ARCHITECTURE.md` §5.3; `04-AI-RAG-ARCHITECTURE.md` §C; exit-review S2-06 |
| Worker: `generate_notes` | FR-KE-1, FR-KE-3 | D-020, D-021, D-022, D-028, D-031 | reconciliation §5; `03-SYSTEM-ARCHITECTURE.md` §6 |
| Worker: `generate_concepts` | FR-KE-2, FR-KE-3 | D-020, D-021, D-022, D-028, D-031 | reconciliation §5; `03-SYSTEM-ARCHITECTURE.md` §6 |

**FR-KE coverage:**
- FR-KE-1 (structured notes generation): ✅ covered by `GET/POST /sources/{id}/notes`, `GET/PATCH /notes/{id}`, worker `generate_notes`
- FR-KE-2 (concept extraction + links): ✅ covered by `GET /sources/{id}/concepts`, `/concepts` resource, worker `generate_concepts`
- FR-KE-3 (citations on all generated content): ✅ covered by `citations` field in note response, `concept_source_links` in concept sources endpoint, citation array in `POST /ask`
- FR-KE-4 (editable notes, versioning): ✅ covered by `PATCH /notes/{id}`, `GET /notes/{id}/versions`, `POST /notes/{id}/restore`
- FR-KE-5 (ask-your-docs grounded Q&A): ✅ covered by `POST /ask`
- FR-KE-6 (ModelGateway routing): ✅ enforced at worker/gateway layer; `model_profile` surfaced in `POST /ask` response; no additional endpoint needed
- FR-KE-7 (cross-source synthesis): ⬜ **P2 — out of scope for this contract**

---

## 8. Out of Scope

The following are explicitly out of scope for this contract:

- FR-KE-7 (cross-source synthesis) — P2
- Analytics endpoints (`/analytics/concepts/mastery` etc.) — covered by `06-API-RESOURCE-DESIGN.md` §LA
- Memory card generation (`generate_cards` worker) — not a KE gap; not a 501 stub
- Application Coach endpoints (`/exercises`) — P1, separate contract
- Visual Learning Studio endpoints — P1, separate contract
- Cross-tenant security fixes (B-7 in reconciliation report) — security track, separate from API contract
- RLS enforcement fixes (C-4, C-5, C-6 in reconciliation report) — security track
- `worker-ai` module creation (OD-8) — implementation task; this document specifies the contract, not the code
- FTS retrieval defect fix (OD-7, B-8) — implementation task
