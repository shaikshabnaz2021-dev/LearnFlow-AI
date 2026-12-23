# 06 — LearnFlow AI — API Resource Design

- **Status:** Wave 0.6 — Draft
- **Version:** 0.1
- **Dependencies:** PRD v0.4, ADR-002, ADR-003, ADR-011, 03-SYSTEM-ARCHITECTURE, 06-DATABASE-ERD.md, 06-DATABASE-SCHEMA.md
- **OpenAPI Contract:** `openapi/openapi.yaml` (generated from FastAPI)

## 1. Design Principles

| Principle | Application |
|-----------|-------------|
| **API-first** | OpenAPI contract is canonical; Streamlit and future clients consume same API |
| **RESTful conventions** | Resource-oriented URLs, standard HTTP methods, proper status codes |
| **Nested vs flat** | Nest when lifecycle is tightly bound (e.g., `/sources/{id}/chunks`); flat when independent |
| **Versioning** | URL version prefix `/api/v1/`; breaking changes = new version |
| **Tenant isolation** | All user-scoped endpoints enforce RLS via `user_id` from JWT; no `user_id` in URLs |
| **Idempotency** | `Idempotency-Key` header for mutating operations; server-generated for jobs |
| **Pagination** | Cursor-based for collections; `Link` header for navigation |
| **Filtering** | Standardized query parameters; RQL-inspired syntax for complex filters |
| **Error contracts** | RFC 9457 ProblemDetail; consistent error codes across endpoints |

## 2. Resource Hierarchy

```
/
├── /api/v1/
│   ├── /auth/                    # Authentication (Cognito integration)
│   │   ├── POST   /login
│   │   ├── POST   /refresh
│   │   ├── POST   /logout
│   │   └── GET    /me
│   │
│   ├── /users/
│   │   ├── GET    /me                    # Current user profile
│   │   ├── PATCH  /me                    # Update profile
│   │   ├── GET    /me/subscription       # Current subscription
│   │   ├── POST   /me/subscription       # Create/update subscription (checkout)
│   │   ├── GET    /me/usage              # Current period usage
│   │   └── DELETE /me                    # Account deletion (initiates)
│   │
│   ├── /sources/                 # Knowledge Bank
│   │   ├── POST   /                  # Import source (YouTube, PDF, text, audio)
│   │   ├── GET    /                  # List sources (paginated, filtered)
│   │   ├── GET    /{id}              # Get source details
│   │   ├── PATCH  /{id}              # Update source metadata
│   │   ├── DELETE /{id}              # Delete source (cascades)
│   │   ├── GET    /{id}/status       # Import job status
│   │   ├── GET    /{id}/chunks       # List chunks (paginated)
│   │   ├── GET    /{id}/notes        # Get generated notes
│   │   ├── POST   /{id}/notes        # Regenerate notes
│   │   ├── GET    /{id}/concepts     # Get extracted concepts
│   │   └── POST   /{id}/retry        # Retry failed import
│   │
│   ├── /search/
│   │   ├── GET    /                  # Full-text + semantic search
│   │   └── POST   /                  # Advanced search (complex queries)
│   │
│   ├── /concepts/                # AI Knowledge Engine
│   │   ├── GET    /                  # List concepts (paginated, filtered)
│   │   ├── GET    /{id}              # Get concept details
│   │   ├── GET    /{id}/mastery      # Get mastery details
│   │   └── GET    /{id}/sources      # Source citations for concept
│   │
│   ├── /notes/                   # User-editable notes
│   │   ├── GET    /                  # List notes (paginated)
│   │   ├── GET    /{id}              # Get note
│   │   ├── PATCH  /{id}              # Update note (creates new version)
│   │   ├── GET    /{id}/versions     # List note versions
│   │   └── POST   /{id}/restore      # Restore previous version
│   │
│   ├── /memory/                  # Memory Coach
│   │   ├── /cards/
│   │   │   ├── POST   /              # Create card (manual)
│   │   │   ├── GET    /              # List cards (paginated, filtered)
│   │   │   ├── GET    /{id}          # Get card
│   │   │   ├── PATCH  /{id}          # Update card
│   │   │   ├── DELETE /{id}          # Delete card
│   │   │   ├── GET    /due           # Due cards for review
│   │   │   └── POST   /{id}/review   # Submit review (FSRS)
│   │   ├── /reviews/
│   │   │   ├── GET    /              # Review history (paginated)
│   │   │   └── GET    /stats         # Review statistics
│   │   └── /mastery/
│   │       ├── GET    /              # Concept mastery overview
│   │       └── GET    /weak          # Weak concepts
│   │
│   ├── /plans/                   # Study Coach
│   │   ├── POST   /                  # Create study plan
│   │   ├── GET    /                  # List plans
│   │   ├── GET    /{id}              # Get plan with items
│   │   ├── PATCH  /{id}              # Update plan
│   │   ├── DELETE /{id}              # Delete plan
│   │   ├── POST   /{id}/items        # Add plan item
│   │   ├── GET    /{id}/items        # List plan items
│   │   ├── PATCH  /items/{id}        # Update plan item
│   │   ├── DELETE /items/{id}        # Delete plan item
│   │   ├── POST   /{id}/reschedule   # Propose reschedule
│   │   ├── POST   /{id}/apply-reschedule # Apply reschedule
│   │   ├── GET    /today             # Today's plan (merged + due reviews)
│   │   └── GET    /{id}/export       # Export as ICS
│   │
│   ├── /sessions/                # Focus Sessions
│   │   ├── POST   /                  # Start focus session
│   │   ├── GET    /                  # List sessions (paginated)
│   │   ├── GET    /{id}              # Get session
│   │   ├── PATCH  /{id}              # End session
│   │   └── GET    /stats             # Session statistics
│   │
│   ├── /exercises/               # Application Coach (P1)
│   │   ├── POST   /                  # Generate exercise
│   │   ├── GET    /                  # List exercises (paginated)
│   │   ├── GET    /{id}              # Get exercise
│   │   ├── POST   /{id}/attempt      # Submit attempt
│   │   ├── GET    /{id}/attempts     # List attempts
│   │   └── GET    /{id}/attempts/{aid} # Get attempt details
│   │
│   ├── /analytics/               # Learning Analytics
│   │   ├── GET    /dashboard         # Core dashboard (MVP)
│   │   ├── GET    /dashboard/expanded # Expanded analytics (P1)
│   │   ├── GET    /streak            # Streak data
│   │   ├── GET    /concepts/mastery  # Concept mastery trends
│   │   ├── GET    /reviews/history   # Review history
│   │   ├── GET    /plans/adherence   # Plan adherence
│   │   └── GET    /export            # Export progress report (P2)
│   │
│   ├── /integrations/            # External Integrations (P2+)
│   │   ├── GET    /                  # List connected integrations
│   │   ├── POST   /{provider}/connect # Initiate OAuth
│   │   ├── GET    /{provider}/callback # OAuth callback
│   │   ├── DELETE /{provider}        # Disconnect
│   │   └── POST   /{provider}/sync   # Trigger sync
│   │
│   ├── /jobs/                    # Async Job Status
│   │   ├── GET    /                  # List jobs (paginated, filtered)
│   │   ├── GET    /{id}              # Get job status/result
│   │   ├── POST   /{id}/retry        # Retry failed job
│   │   └── POST   /{id}/cancel       # Cancel pending job
│   │
│   ├── /webhooks/                # Webhook Endpoints
│   │   ├── POST   /stripe            # Stripe webhooks
│   │   ├── POST   /razorpay          # Razorpay webhooks
│   │   ├── POST   /google            # Google webhooks
│   │   └── POST   /notion            # Notion webhooks
│   │
│   └── /admin/                   # Internal Admin (restricted)
│       ├── GET    /users             # User lookup
│       ├── GET    /jobs              # Job inspection
│       └── GET    /feature-flags     # Feature flag status
```

## 3. Resource Definitions

### 3.1 Source Resource

```yaml
# Source (Knowledge Bank)
Source:
  type: object
  properties:
    id: {type: string, format: uuid}
    type: {type: string, enum: [youtube, pdf, text, markdown, audio, video]}
    title: {type: string}
    original_url: {type: string, nullable: true}
    status: {type: string, enum: [queued, extracting, embedding, ready, failed]}
    error_message: {type: string, nullable: true}
    language: {type: string}
    duration_seconds: {type: integer, nullable: true}
    metadata: {type: object}
    chunk_count: {type: integer}
    created_at: {type: string, format: date-time}
    updated_at: {type: string, format: date-time}
    completed_at: {type: string, format: date-time, nullable: true}

SourceCreate:
  type: object
  required: [type, title]
  properties:
    type: {type: string, enum: [youtube, pdf, text, markdown, audio, video]}
    title: {type: string, maxLength: 500}
    original_url: {type: string, format: uri, nullable: true}
    file: {type: string, format: binary, nullable: true}  # For file uploads
    metadata: {type: object}

SourceUpdate:
  type: object
  properties:
    title: {type: string, maxLength: 500}
    metadata: {type: object}
```

### 3.2 Concept Resource

```yaml
Concept:
  type: object
  properties:
    id: {type: string, format: uuid}
    name: {type: string}
    definition: {type: string, nullable: true}
    description: {type: string, nullable: true}
    aliases: {type: array, items: {type: string}}
    relationships: {type: object}  # {concept_id: "relation_type"}
    mastery_score: {type: number, format: float, minimum: 0, maximum: 1}
    source_id: {type: string, format: uuid, nullable: true}
    created_at: {type: string, format: date-time}
    updated_at: {type: string, format: date-time}

ConceptWithSources:
  allOf:
    - $ref: '#/components/schemas/Concept'
    - type: object
      properties:
        source_citations:
          type: array
          items:
            type: object
            properties:
              chunk_id: {type: string, format: uuid}
              relevance: {type: number, format: float}
              content_preview: {type: string}
```

### 3.3 Note Resource

```yaml
Note:
  type: object
  properties:
    id: {type: string, format: uuid}
    title: {type: string}
    content_md: {type: string}
    version: {type: integer}
    citations: {type: object}  # {claim_id: chunk_id}
    source_id: {type: string, format: uuid}
    created_at: {type: string, format: date-time}
    updated_at: {type: string, format: date-time}

NoteVersion:
  type: object
  properties:
    id: {type: string, format: uuid}
    version: {type: integer}
    content_md: {type: string}
    created_at: {type: string, format: date-time}
```

### 3.4 Memory Card Resource

```yaml
MemoryCard:
  type: object
  properties:
    id: {type: string, format: uuid}
    card_type: {type: string, enum: [basic, cloze, reversed]}
    front_md: {type: string}
    back_md: {type: string}
    extra_data: {type: object}
    status: {type: string, enum: [new, learning, review, suspended, buried]}
    fsrs_due: {type: string, format: date-time}
    fsrs_stability: {type: integer}  # milliseconds * 1000
    fsrs_difficulty: {type: integer, minimum: 0, maximum: 10}
    fsrs_reps: {type: integer}
    fsrs_lapses: {type: integer}
    concept_id: {type: string, format: uuid, nullable: true}
    source_id: {type: string, format: uuid, nullable: true}
    created_at: {type: string, format: date-time}
    updated_at: {type: string, format: date-time}

CardReview:
  type: object
  required: [rating]
  properties:
    rating: {type: integer, enum: [1, 2, 3, 4], description: "1=Again, 2=Hard, 3=Good, 4=Easy"}
    elapsed_ms: {type: integer, default: 0}

CardReviewResponse:
  type: object
  properties:
    card: {$ref: '#/components/schemas/MemoryCard'}
    next_due: {type: string, format: date-time}
    stability_change: {type: number}
    difficulty_change: {type: number}
```

### 3.5 Study Plan Resource

```yaml
StudyPlan:
  type: object
  properties:
    id: {type: string, format: uuid}
    name: {type: string}
    description: {type: string, nullable: true}
    goals: {type: array, items: {type: object}}
    start_date: {type: string, format: date-time}
    end_date: {type: string, format: date-time, nullable: true}
    weekly_availability: {type: object}  # {"mon": [{"start": "09:00", "end": "11:00"}]}
    session_duration_minutes: {type: integer, default: 30}
    status: {type: string, enum: [active, paused, completed, archived]}
    created_at: {type: string, format: date-time}
    updated_at: {type: string, format: date-time}

PlanItem:
  type: object
  properties:
    id: {type: string, format: uuid}
    plan_id: {type: string, format: uuid}
    item_type: {type: string, enum: [study, review, focus, break]}
    title: {type: string}
    description: {type: string, nullable: true}
    scheduled_start: {type: string, format: date-time}
    scheduled_end: {type: string, format: date-time}
    priority: {type: integer, minimum: 1, maximum: 5, default: 3}
    status: {type: string, enum: [planned, in_progress, completed, skipped, rescheduled]}
    concept_id: {type: string, format: uuid, nullable: true}
    source_id: {type: string, format: uuid, nullable: true}
    actual_session_id: {type: string, format: uuid, nullable: true}
    created_at: {type: string, format: date-time}
    updated_at: {type: string, format: date-time}

TodayPlan:
  type: object
  properties:
    date: {type: string, format: date}
    plan_items: {type: array, items: {$ref: '#/components/schemas/PlanItem'}}
    due_reviews: {type: array, items: {$ref: '#/components/schemas/MemoryCard'}}
    total_estimated_minutes: {type: integer}
```

### 3.6 Application Exercise Resource (P1)

```yaml
ApplicationExercise:
  type: object
  properties:
    id: {type: string, format: uuid}
    exercise_type: {type: string, enum: [scenario, coding, essay, mcq, project, mindmap, infographic]}
    prompt_md: {type: string}
    rubric: {type: object}  # Structured evaluation criteria
    difficulty: {type: string, enum: [beginner, applied, interview]}
    expected_answer_shape: {type: object, nullable: true}  # JSON Schema
    concept_id: {type: string, format: uuid}
    created_at: {type: string, format: date-time}

ExerciseAttempt:
  type: object
  properties:
    id: {type: string, format: uuid}
    answer_md: {type: string}
    evaluation: {type: object}  # {scores: {}, feedback: "", passed: boolean}
    mastery_delta: {type: number, format: float}
    attempted_at: {type: string, format: date-time}
    duration_seconds: {type: integer, nullable: true}

ExerciseAttemptSubmit:
  type: object
  required: [answer_md]
  properties:
    answer_md: {type: string}
```

### 3.7 Analytics Resources

```yaml
AnalyticsDashboard:
  type: object
  properties:
    streak_days: {type: integer}
    total_reviews: {type: integer}
    total_study_minutes: {type: integer}
    recall_strength_trend: {type: array, items: {type: object}}  # [{date, strength}]
    concept_mastery_distribution: {type: object}  # {mastery_range: count}
    plan_adherence_rate: {type: number, format: float}
    weak_concepts_count: {type: integer}
    reviews_this_week: {type: integer}
    cards_due_today: {type: integer}

ConceptMasteryTrend:
  type: object
  properties:
    concept_id: {type: string, format: uuid}
    concept_name: {type: string}
    mastery_history: {type: array, items: {type: object}}  # [{date, mastery_score}]
    current_mastery: {type: number, format: float}
    total_reviews: {type: integer}
    successful_reviews: {type: integer}
```

### 3.8 Job Resource

```yaml
Job:
  type: object
  properties:
    id: {type: string, format: uuid}
    job_type: {type: string}
    status: {type: string, enum: [queued, processing, completed, failed, dead_letter]}
    payload: {type: object}
    result: {type: object, nullable: true}
    attempt: {type: integer}
    max_attempts: {type: integer}
    error_message: {type: string, nullable: true}
    queued_at: {type: string, format: date-time}
    started_at: {type: string, format: date-time, nullable: true}
    completed_at: {type: string, format: date-time, nullable: true}
    created_at: {type: string, format: date-time}
    updated_at: {type: string, format: date-time}
```

### 3.9 User/Subscription Resources

```yaml
UserProfile:
  type: object
  properties:
    id: {type: string, format: uuid}
    email: {type: string, format: email}
    full_name: {type: string, nullable: true}
    avatar_url: {type: string, nullable: true}
    timezone: {type: string}
    locale: {type: string}
    weekly_time_budget_minutes: {type: integer}
    learning_goals: {type: array, items: {type: object}}
    interests: {type: array, items: {type: string}}
    preferred_depth: {type: string, enum: [summary, standard, deep]}
    created_at: {type: string, format: date-time}

Subscription:
  type: object
  properties:
    id: {type: string, format: uuid}
    plan: {type: string, enum: [free, pro]}
    provider: {type: string, enum: [razorpay, stripe, manual]}
    current_period_start: {type: string, format: date-time}
    current_period_end: {type: string, format: date-time}
    cancelled_at: {type: string, format: date-time, nullable: true}
    cancel_at_period_end: {type: boolean}

UsageMeter:
  type: object
  properties:
    period_start: {type: string, format: date}
    period_end: {type: string, format: date}
    sources_imported: {type: integer}
    storage_bytes: {type: integer}
    ai_note_generations: {type: integer}
    mind_maps_generated: {type: integer}
    infographics_generated: {type: integer}
    memory_cards_created: {type: integer}
    active_recall_sessions: {type: integer}
    application_exercises: {type: integer}
```

### 3.10 Error Response (RFC 9457 ProblemDetail)

```yaml
ProblemDetail:
  type: object
  required: [type, title, status, detail]
  properties:
    type: {type: string, format: uri, description: "Error type URI"}
    title: {type: string, description: "Short, human-readable summary"}
    status: {type: integer, description: "HTTP status code"}
    detail: {type: string, description: "Human-readable explanation"}
    instance: {type: string, format: uri, description: "Request-specific URI"}
    error_code: {type: string, description: "Application-specific error code"}
    validation_errors: {type: array, items: {type: object}, nullable: true}
    trace_id: {type: string, description: "Distributed trace ID for debugging"}

ValidationError:
  type: object
  properties:
    field: {type: string}
    message: {type: string}
    code: {type: string}
```

## 4. Common Query Parameters

### 4.1 Pagination

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `cursor` | string | null | Opaque cursor for next page |
| `limit` | integer | 20 | Page size (max 100) |
| `sort` | string | `-created_at` | Sort field with optional `-` prefix for desc |

**Response Headers:**
```
Link: <https://api.example.com/api/v1/sources?cursor=abc123&limit=20>; rel="next"
X-Total-Count: 150  # Optional, for first page only
```

### 4.2 Filtering (RQL-inspired)

| Parameter | Syntax | Example |
|-----------|--------|---------|
| `filter[field]` | Exact match | `filter[status]=ready` |
| `filter[field][op]` | Operator match | `filter[created_at][gte]=2026-01-01` |
| `filter[field][in]` | In list | `filter[type][in]=youtube,pdf` |
| `filter[field][nin]` | Not in list | `filter[status][nin]=failed,queued` |
| `filter[field][contains]` | Text contains | `filter[title][contains]=machine learning` |
| `filter[field][range]` | Range (dates/numbers) | `filter[duration_seconds][range]=600,3600` |

**Operators:** `eq`, `ne`, `gt`, `gte`, `lt`, `lte`, `in`, `nin`, `contains`, `startswith`, `endswith`, `range`, `is_null`, `is_not_null`

### 4.3 Field Selection (Sparse Fields)

```
GET /api/v1/sources?fields=id,title,status,created_at
```

## 5. HTTP Status Codes

| Code | Usage |
|------|-------|
| 200 | Successful GET, PATCH, PUT |
| 201 | Successful POST (resource created) |
| 202 | Accepted (async job started) |
| 204 | Successful DELETE, no content |
| 400 | Bad request (validation error) |
| 401 | Unauthorized (invalid/missing token) |
| 403 | Forbidden (valid token, insufficient scope) |
| 404 | Not found (resource doesn't exist or cross-tenant) |
| 409 | Conflict (idempotency key reuse, version conflict) |
| 422 | Unprocessable entity (semantic validation error) |
| 429 | Too many requests (rate limited) |
| 500 | Internal server error |
| 503 | Service unavailable (dependency down) |

## 6. Rate Limiting Headers

| Header | Description |
|--------|-------------|
| `X-RateLimit-Limit` | Request limit in current window |
| `X-RateLimit-Remaining` | Remaining requests in window |
| `X-RateLimit-Reset` | Unix timestamp when window resets |
| `Retry-After` | Seconds until next request allowed (on 429) |

## 7. Idempotency

```
POST /api/v1/sources
Idempotency-Key: uuid-v4-generated-by-client
Content-Type: application/json

{...}
```

- Required for all mutating operations (POST, PATCH, DELETE)
- Server stores key + response for 24 hours
- Duplicate key returns original response (200/201)
- Jobs automatically generate idempotency keys from payload hash

## 8. Authentication & Authorization

### 8.1 JWT Bearer Token

```
Authorization: Bearer <cognito_access_token>
```

- Token verified locally via Cognito JWKS
- `sub` claim mapped to `user_id` (UUID)
- Token expiry enforced; refresh via `/auth/refresh`

### 8.2 Scopes

| Scope | Endpoints |
|-------|-----------|
| `learnflow:read` | All GET endpoints |
| `learnflow:write` | POST, PATCH, DELETE (user data) |
| `learnflow:admin` | `/admin/*` endpoints |

## 9. API Versioning Strategy

| Version | Status | Deprecation |
|---------|--------|-------------|
| v1 | Current (MVP) | — |
| v2 | Future | v1 supported 12 months after v2 GA |

- Breaking changes only in new version
- Additive changes (new fields, optional params) in same version
- `Accept: application/vnd.learnflow.v1+json` header for explicit versioning

## 10. Traceability to PRD FR Groups

| FR Group | Primary Endpoints |
|----------|-------------------|
| FR-KB (Knowledge Bank) | `/sources`, `/search` |
| FR-KE (AI Knowledge Engine) | `/concepts`, `/notes`, `/sources/{id}/notes` |
| FR-VS (Visual, P1) | `/exercises` (mindmap, infographic types) |
| FR-SC (Study Coach) | `/plans`, `/plans/{id}/items`, `/plans/today`, `/sessions` |
| FR-MC (Memory Coach) | `/memory/cards`, `/memory/cards/{id}/review`, `/memory/reviews`, `/memory/mastery` |
| FR-AC (Application, P1) | `/exercises`, `/exercises/{id}/attempt` |
| FR-LA (Analytics) | `/analytics/dashboard`, `/analytics/*` |
| FR-PL (Platform) | `/auth/*`, `/users/me`, `/users/me/subscription`, `/users/me/usage`, `/integrations/*`, `/jobs`, `/webhooks/*` |