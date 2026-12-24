# Today's Learning — API Contract

**Status:** Draft — ready for UI integration  
**Jira:** LEARNFLOW-15 (backend), LEARNFLOW-17 (UI)  
**Base URL:** `{host}/api/v1`  
**Auth:** Bearer token (Authorization header) on every request  
**Response format:** Synchronous JSON (OD-3 — Pending user approval); no streaming  
**Content-Type:** `application/json`

---

## Governance notes

The mastery semantics in this contract implement OD-2 and OD-4 recommendations, currently **Pending user approval**:

- **OD-2** — `mastery_score` is `null` (not `0`) when no review data exists for a concept (unassessed). A value of `0.0` means the concept has been assessed and mastery is genuinely zero.
- **OD-4** — Analytics fields (`mastery_score`, trend arrays, stage scores) are `null` or absent when the learner has insufficient stored review data. They are never zero-filled or fabricated.
- **OD-3** — All endpoints return complete synchronous JSON responses. Streaming is deferred post-MVP.

Until OD-2/OD-4 are approved, the UI must render `null` mastery as "Not yet assessed" and must not display it as `0%`.

---

## Common conventions

Pagination uses opaque cursor strings:

```json
{
  "next_cursor": "dXNlcjox...",
  "prev_cursor": null,
  "limit": 20,
  "has_more": true
}
```

Timestamps: ISO 8601 UTC strings (`2024-01-15T09:30:00Z`).  
IDs: UUID v4 strings.  
Error shape: RFC 7807 Problem Detail (see `docs/spec/06-API-ERROR-CONTRACTS.md`).

```json
{
  "type": "https://learnflow.ai/errors/not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "No active topic — import a source first",
  "instance": "/api/v1/sessions/active-topic",
  "trace_id": "abc123"
}
```

---

## 1. Active-topic endpoints

### 1.1 Get active topic

Returns the learner's current active topic. Falls back to the most-recently created source when no explicit selection has been made in this server process.

```
GET /sessions/active-topic
```

**Response 200**

```json
{
  "source_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "topic_name": "Machine Learning",
  "started_at": "2024-01-15T09:00:00Z",
  "user_id": "11111111-1111-1111-1111-111111111111"
}
```

| Field | Type | Nullable | Notes |
|-------|------|----------|-------|
| `source_id` | string (UUID) | No | ID of the ingested source |
| `topic_name` | string | Yes | Defaults to source title when not explicitly set |
| `started_at` | string (ISO 8601) | No | When this topic was selected |
| `user_id` | string (UUID) | No | Authenticated user |

**Response 404** — No sources have been ingested yet.

---

### 1.2 Switch active topic

Sets or switches the active learning topic. Validates that the referenced source belongs to the authenticated user.

```
POST /sessions/start-topic
```

**Request body**

```json
{
  "source_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "topic_name": "Machine Learning"
}
```

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `source_id` | string (UUID) | Yes | Must belong to the authenticated user |
| `topic_name` | string | No | Overrides source title for display; defaults to source title |

**Response 200** — Same shape as `GET /sessions/active-topic`.

**Response 404** — Source not found or does not belong to this user.

---

## 2. Today's Learning plan endpoint

Returns a merged plan for today: the current active topic, recommended activities, stage progression, session progress, and cross-topic due-review information.

```
GET /sessions/today
```

**Response 200**

```json
{
  "date": "2024-01-15",
  "active_topic": {
    "source_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "topic_name": "Machine Learning",
    "started_at": "2024-01-15T09:00:00Z"
  },
  "stage_progression": {
    "current_stage": "Understand",
    "stages": [
      { "name": "Learn",       "status": "completed", "score": 0.85 },
      { "name": "Understand",  "status": "in_progress", "score": null },
      { "name": "Remember",    "status": "locked",    "score": null },
      { "name": "Revise",      "status": "locked",    "score": null },
      { "name": "Apply",       "status": "locked",    "score": null }
    ]
  },
  "session_progress": {
    "sessions_today": 1,
    "minutes_today": 25,
    "sessions_this_week": 4,
    "minutes_this_week": 110,
    "last_session_at": "2024-01-15T08:30:00Z"
  },
  "recommended_activities": [
    {
      "id": "active-recall",
      "method": "active_recall",
      "title": "Active Recall",
      "description": "Test yourself on key concepts to strengthen long-term retention.",
      "icon": "🧠",
      "priority": 1,
      "enabled": true,
      "reason": "You have 5 cards due for review."
    },
    {
      "id": "smart-notes",
      "method": "smart_notes",
      "title": "Smart Notes",
      "description": "Review AI-generated notes and summaries for your current topic.",
      "icon": "📝",
      "priority": 2,
      "enabled": true,
      "reason": "Your average mastery is below 50% — reviewing notes helps consolidate concepts."
    }
  ],
  "due_reviews": {
    "total_due": 5,
    "cross_topic_due": 2,
    "topics": [
      {
        "source_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
        "topic_name": "Deep Learning",
        "due_count": 2
      }
    ],
    "earliest_overdue_at": "2024-01-14T09:00:00Z"
  },
  "plan_items": [
    {
      "id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
      "title": "Review: What is gradient descent?",
      "item_type": "review",
      "concept_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
      "source_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
      "scheduled_start": "2024-01-15T10:00:00Z",
      "scheduled_end": "2024-01-15T10:30:00Z",
      "priority": 1,
      "status": "planned"
    }
  ],
  "total_estimated_minutes": 45
}
```

### Field reference

**`stage_progression`**

| Field | Type | Nullable | Notes |
|-------|------|----------|-------|
| `current_stage` | string | Yes | `null` when no activity recorded yet |
| `stages[].name` | string | No | One of: `Learn`, `Understand`, `Remember`, `Revise`, `Apply` |
| `stages[].status` | string | No | `completed`, `in_progress`, `locked`, or `not_started` |
| `stages[].score` | number (0–1) | Yes | `null` when stage not yet assessed (OD-2/OD-4); `0.0` only when genuinely scored zero |

**`session_progress`**

| Field | Type | Nullable | Notes |
|-------|------|----------|-------|
| `sessions_today` | integer | No | Count of focus sessions started today (UTC) |
| `minutes_today` | integer | No | Sum of `actual_duration_minutes` for today's completed sessions |
| `sessions_this_week` | integer | No | Count for the current ISO week |
| `minutes_this_week` | integer | No | Sum for the current ISO week |
| `last_session_at` | string (ISO 8601) | Yes | `null` when no session recorded |

**`due_reviews`**

| Field | Type | Nullable | Notes |
|-------|------|----------|-------|
| `total_due` | integer | No | Total FSRS-due cards across all topics |
| `cross_topic_due` | integer | No | Due cards belonging to topics other than the active topic |
| `topics` | array | No | Per-topic breakdown; empty array when nothing due |
| `topics[].source_id` | string (UUID) | No | — |
| `topics[].topic_name` | string | Yes | — |
| `topics[].due_count` | integer | No | — |
| `earliest_overdue_at` | string (ISO 8601) | Yes | `null` when nothing is overdue |

**`recommended_activities`** — same shape as `GET /recommendations` items (see §5).

**`plan_items`** — same shape as plan item objects (see §6).

---

## 3. Learning session endpoints

### 3.1 Start a learning session

```
POST /plans/sessions
```

**Request body**

```json
{
  "plan_item_id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
  "concept_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
  "session_type": "review",
  "planned_duration_minutes": 30
}
```

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `plan_item_id` | string (UUID) | No | Associates session with a scheduled plan item |
| `concept_id` | string (UUID) | No | Concept being studied |
| `session_type` | string | No | `pomodoro`, `deep_work`, `review`, or `free`; default `free` |
| `planned_duration_minutes` | integer | No | 5–480 |

**Response 201**

```json
{
  "id": "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee",
  "plan_item_id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
  "concept_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
  "started_at": "2024-01-15T10:00:00Z",
  "ended_at": null,
  "planned_duration_minutes": 30,
  "actual_duration_minutes": null,
  "session_type": "review",
  "metrics": {},
  "created_at": "2024-01-15T10:00:00Z"
}
```

---

### 3.2 End a learning session

```
PATCH /plans/sessions/{session_id}
```

**Request body**

```json
{
  "ended_at": "2024-01-15T10:28:00Z",
  "metrics": {
    "cards_reviewed": 5,
    "correct_answers": 4
  }
}
```

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `ended_at` | string (ISO 8601) | No | Server records `now()` when omitted |
| `metrics` | object | No | Arbitrary key-value session metrics |

**Response 200** — Full session object (same shape as §3.1 response, with `ended_at` and `actual_duration_minutes` populated).

**Response 404** — Session not found or belongs to a different user.

---

### 3.3 List learning sessions (history)

```
GET /plans/sessions
```

**Query parameters**

| Parameter | Type | Default | Notes |
|-----------|------|---------|-------|
| `cursor` | string | — | Opaque pagination cursor |
| `limit` | integer | 20 | 1–100 |

**Response 200**

```json
{
  "items": [ /* session objects */ ],
  "pagination": {
    "next_cursor": "dXNlcjox...",
    "prev_cursor": null,
    "limit": 20,
    "has_more": true
  }
}
```

---

### 3.4 Get a single session

```
GET /plans/sessions/{session_id}
```

**Response 200** — Full session object (same shape as §3.1 response).  
**Response 404** — Session not found.

---

### 3.5 Get session statistics

```
GET /plans/sessions/stats
```

**Response 200**

```json
{
  "total_sessions": 42,
  "total_minutes": 1260,
  "avg_session_minutes": 30.0,
  "sessions_this_week": 5,
  "minutes_this_week": 150
}
```

All integer and float fields are `0` / `0.0` only when there is genuinely no session data — they are counts, not mastery scores, and are never `null`.

---

## 4. Memory card review endpoints (cross-topic due reviews)

The Today's Learning screen surfaces cross-topic due reviews. Review submission uses the existing Memory Coach endpoints.

### 4.1 Get due cards

```
GET /memory/cards/due?limit=50
```

**Query parameters**

| Parameter | Type | Default | Notes |
|-----------|------|---------|-------|
| `limit` | integer | 50 | 1–200 |

**Response 200**

```json
{
  "items": [
    {
      "id": "ffffffff-ffff-ffff-ffff-ffffffffffff",
      "card_type": "basic",
      "front_md": "What is backpropagation?",
      "back_md": "An algorithm for computing gradients...",
      "extra_data": {},
      "status": "review",
      "fsrs_due": "2024-01-15T00:00:00Z",
      "fsrs_stability": 2400,
      "fsrs_difficulty": 5,
      "fsrs_reps": 3,
      "fsrs_lapses": 0,
      "concept_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
      "source_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
      "created_at": "2024-01-10T12:00:00Z",
      "updated_at": "2024-01-13T08:00:00Z"
    }
  ],
  "total_due": 5,
  "by_status": { "review": 3, "learning": 2 }
}
```

FSRS fields: `fsrs_stability` is stored as integer milliseconds × 1000; `fsrs_difficulty` is 1–10 integer; `fsrs_reps` is review count; `fsrs_lapses` is lapse count.

---

### 4.2 Submit a card review

```
POST /memory/cards/{card_id}/review
```

**Request body**

```json
{
  "rating": 3,
  "elapsed_ms": 8500
}
```

| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `rating` | integer | Yes | `1`=Again, `2`=Hard, `3`=Good, `4`=Easy |
| `elapsed_ms` | integer | No | Time spent on this card in ms; default 0 |

**Response 200**

```json
{
  "card": { /* full MemoryCardResponse — same shape as 4.1 items */ },
  "next_due": "2024-01-19T00:00:00Z",
  "stability_change": 1.2,
  "difficulty_change": -0.3,
  "interval_days": 4
}
```

**Response 404** — Card not found.  
**Response 422** — `rating` not in `[1, 2, 3, 4]`.

---

## 5. Learning recommendations endpoint

Returns ranked, deterministic learning method recommendations for the current user and active topic. No AI agent; ranking is rule-based on FSRS due count and mastery scores.

```
GET /recommendations
```

**Response 200**

```json
{
  "items": [
    {
      "id": "active-recall",
      "method": "active_recall",
      "title": "Active Recall",
      "description": "Test yourself on key concepts to strengthen long-term retention.",
      "icon": "🧠",
      "priority": 1,
      "enabled": true,
      "reason": "You have 5 cards due for review."
    },
    {
      "id": "smart-notes",
      "method": "smart_notes",
      "title": "Smart Notes",
      "description": "Review AI-generated notes and summaries for your current topic.",
      "icon": "📝",
      "priority": 2,
      "enabled": true,
      "reason": "Standard recommendation for your learning stage."
    },
    {
      "id": "mind-map",
      "method": "mind_map",
      "title": "Mind Map",
      "description": "Visualise concept relationships and topic structure.",
      "icon": "🗺️",
      "priority": 3,
      "enabled": false,
      "reason": "Coming soon — this method will be unlocked in a future update."
    },
    {
      "id": "application-practice",
      "method": "application_practice",
      "title": "Application Practice",
      "description": "Apply what you've learned through targeted exercises.",
      "icon": "⚡",
      "priority": 4,
      "enabled": false,
      "reason": "Coming soon — this method will be unlocked in a future update."
    }
  ],
  "active_topic": "Machine Learning",
  "due_count": 5
}
```

| Field | Type | Nullable | Notes |
|-------|------|----------|-------|
| `items[].id` | string | No | Stable identifier; use this to route navigation |
| `items[].method` | string | No | Machine-readable method key |
| `items[].enabled` | boolean | No | `false` items are displayed but not actionable |
| `items[].priority` | integer | No | Lower = higher priority; enabled items always precede disabled |
| `active_topic` | string | Yes | `null` when no topic is active |
| `due_count` | integer | No | Total FSRS due cards (never null; `0` when nothing due) |

**Ranking rules**
1. If `due_count > 0`: Active Recall is promoted to priority 1.
2. If average mastery < 0.5: Smart Notes is promoted to priority 2.
3. Mind Map and Application Practice are always returned with `enabled: false` (feature flags not yet live).
4. Enabled items sort before disabled items within equal priority.

---

## 6. Study plan item endpoints

Plan items represent scheduled learning activities. The Today's Learning plan (`GET /sessions/today`) includes today's plan items; individual items can be managed here.

### 6.1 List today's plan items

```
GET /plans/today
```

**Response 200**

```json
{
  "date": "2024-01-15",
  "plan_items": [ /* PlanItemResponse objects */ ],
  "due_reviews": [
    { "card_id": "ffffffff-ffff-ffff-ffff-ffffffffffff", "concept_name": "Backpropagation" }
  ],
  "total_estimated_minutes": 45
}
```

---

### 6.2 Update a plan item status

```
PATCH /plans/items/{item_id}
```

**Request body**

```json
{
  "status": "completed"
}
```

Allowed `status` values: `planned`, `in_progress`, `completed`, `skipped`, `rescheduled`.

**Response 200** — Full `PlanItemResponse`.

```json
{
  "id": "cccccccc-cccc-cccc-cccc-cccccccccccc",
  "plan_id": "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb",
  "concept_id": "dddddddd-dddd-dddd-dddd-dddddddddddd",
  "source_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "item_type": "review",
  "title": "Review: What is gradient descent?",
  "description": null,
  "scheduled_start": "2024-01-15T10:00:00Z",
  "scheduled_end": "2024-01-15T10:30:00Z",
  "priority": 1,
  "status": "completed",
  "actual_session_id": "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee",
  "created_at": "2024-01-14T18:00:00Z",
  "updated_at": "2024-01-15T10:28:00Z"
}
```

---

## 7. Mastery semantics (mandatory)

This section is normative. The UI must implement these rules.

### 7.1 null vs 0 distinction (OD-2 — Pending user approval)

| Value | Meaning | UI treatment |
|-------|---------|--------------|
| `mastery_score: null` | Concept has never been assessed; no review data exists | "Not yet assessed" — do not render as a percentage |
| `mastery_score: 0.0` | Concept has been assessed; genuine score is zero | "0%" — the learner has reviewed and not retained |
| `mastery_score: 0.85` | 85% mastery from real review data | "85%" |

### 7.2 Analytics null policy (OD-4 — Pending user approval)

Fields that require sufficient stored review data to be meaningful return `null` when that data is absent:

- `stages[].score` — `null` until the stage has at least one scored session
- Stage trend arrays — `null` or omitted when fewer than 2 data points exist
- `session_progress.last_session_at` — `null` when no session recorded

Fields that are counts derived from live database queries (e.g. `due_count`, `total_due`, `sessions_today`) return `0` when the count is genuinely zero; they never return `null`.

### 7.3 Fabrication prohibition

The API never zero-fills, interpolates, or fabricates analytics values to make responses look more complete. If the data does not exist in the database, the field is `null` or the array is empty. This applies to:
- Mastery scores
- Stage scores  
- Trend history arrays
- Review history

---

## 8. Error reference

| Scenario | Status | `type` suffix |
|----------|--------|---------------|
| No active topic (no sources ingested) | 404 | `not-found` |
| Source not found / wrong owner | 404 | `not-found` |
| Session not found | 404 | `not-found` |
| Card not found | 404 | `not-found` |
| Invalid FSRS rating | 422 | `validation-error` |
| Unauthenticated | 401 | `unauthorized` |
| Insufficient permission | 403 | `forbidden` |
| Endpoint not yet implemented | 501 | `not-implemented` |

---

## 9. UI integration notes (LEARNFLOW-17)

- **Active topic on page load:** Call `GET /sessions/active-topic`. If 404, show empty state prompting topic import. Do not call `POST /sessions/start-topic` automatically.
- **Today's plan:** Call `GET /sessions/today` once on mount. Merge `plan_items` and `due_reviews` into the activity list.
- **Stage progression:** Read from `GET /sessions/today` → `stage_progression`. Do not derive stage from card counts; use the API value.
- **Cross-topic due reviews:** `due_reviews.cross_topic_due > 0` triggers the cross-topic review badge. Per-topic breakdown is in `due_reviews.topics`.
- **Starting a session:** `POST /plans/sessions` on user action. Store returned `session_id`. On exit, `PATCH /plans/sessions/{session_id}` with `ended_at`.
- **Fixture behaviour:** When this endpoint returns 501 or the API is unavailable, the UI must activate explicitly-enabled development fixtures (`LEARNFLOW_DEV_FIXTURES=true`). Fixture data must be visually labelled and must not be shown in production.
- **Null mastery:** Render `null` as "Not yet assessed" (text, no percentage ring). Never coerce to `0`.

---

## 10. Endpoint summary

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/sessions/active-topic` | Get current active topic |
| `POST` | `/sessions/start-topic` | Switch active topic |
| `GET` | `/sessions/today` | Today's Learning plan (topic, activities, stages, progress, cross-topic reviews) |
| `POST` | `/plans/sessions` | Start a learning session |
| `PATCH` | `/plans/sessions/{session_id}` | End a learning session |
| `GET` | `/plans/sessions` | List session history |
| `GET` | `/plans/sessions/{session_id}` | Get single session |
| `GET` | `/plans/sessions/stats` | Session statistics |
| `GET` | `/plans/today` | Today's plan items (Study Coach) |
| `PATCH` | `/plans/items/{item_id}` | Update plan item status |
| `GET` | `/memory/cards/due` | Get FSRS-due cards for review |
| `POST` | `/memory/cards/{card_id}/review` | Submit card review (FSRS) |
| `GET` | `/recommendations` | Ranked learning method recommendations |
