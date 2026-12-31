# UI integration report

31 December 2026 · `fix/m3-ui-api-integration` · worktree `.worktrees/m3-ui-api-integration`

This report covers the existing uncommitted integration changes and the follow-up fixes verified in this worktree. No endpoints were added. No commits, pushes, payment requests or live learner mutations were made.

## Contract findings

The requested active-recall, learning-history and current-subscription paths are absent from this checkout's `docs/spec/` and generated FastAPI OpenAPI paths. The UI tries the requested reads first. Only a FastAPI missing-route response (404 with the exact default “Not Found” detail) selects an existing equivalent. Authorization failures, validation failures, resource-level 404s and server failures remain visible. A failed write is never retried on another path.

| Requested operation | Existing operation used in this checkout | Important difference |
| --- | --- | --- |
| GET /active-recall/question | GET /memory/cards/due | A batch contains `items` with card UUIDs and `front_md`. The default batch size is 50. |
| POST /active-recall/attempt | POST /exercises/free-recall/evaluate | This model requires `card_id` and `user_answer`. The single-question path assumes a UUID `question_id` and `user_answer`. It uses the question ID even when a separate card ID is present. |
| GET /learning/history | GET /analytics/sessions/history | The response provides `items`, `total`, `limit` and `offset`. The alternate path accepts sessions with a fractional score. |
| Memory analytics | GET /analytics/recall-trends?days=30 | Rates are fractions inside `data`. Card counts, mastery summaries and weak concepts have separate reads. |
| GET /subscriptions/current | GET /auth/me/limits | The registered /auth/me/subscription handler returns 501. The limits read supplies the plan and current usage without contacting a payment provider. |

All business paths above are relative to `/api/v1`. The sprint plan mentions `/memory/free-recall/evaluate`, but OpenAPI registers the typed response under `/exercises/free-recall/evaluate`. The unregistered formats are compatibility assumptions covered by local tests. They could not be verified against a deployed producer.

## Work by task

### 1. Active recall

Updated `streamlit_app/recall.py`, `recall_fixtures.py`, `app_pages/active_recall.py`, `app_pages/active_recall_coach.py`, and the existing exercises route and schema. Both screens distinguish an unscored answer from an incorrect answer. The coach lets the learner retry. Null mastery reads “Not yet assessed” and zero reads “0%”. Removed an earlier duplicate 501 handler that intercepted the typed evaluator. Unevaluable answers skip scheduling and grading. Graded answers persist through review logs and concept snapshots. The review log captures the original FSRS values before the card update. A free-recall card has no exercise template, so the handler no longer attempts an invalid insert into the non-null exercise foreign key.

### 2. History and memory analytics

Updated the history and analytics adapters and pages, plus `src/api/{routes,schemas}/analytics.py`. History shows date, topic, duration, score and review count, with pagination and topic filtering. The local API groups reviews by UTC day and source. Duration comes from summed review time rounded up to minutes. “Not recorded” appears when no elapsed time was recorded, including free-recall reviews logged with zero time. Fixed missing model imports, last-review date parsing, percentage conversion, streak gaps and the 30-day window. History remains available if secondary reads fail. The analytics panel renders daily recall rates separately from counts, topic summaries and weak concepts. Each page has empty and error states. Topic mastery uses the latest snapshot for each linked concept and keeps missing values separate from zero. Unassessed topics no longer receive a low-score flag. A confirmed history offset allows separate sessions with identical displayed values.

### 3. Profile and settings

Updated `streamlit_app/profile.py`, `app_pages/profile_settings.py`, the dashboard header and `src/api/{routes,schemas}/auth.py`. The signed-in profile loads from GET /auth/me. PATCH sends `full_name`, `timezone` and nested `preferences`. I chose weekly study minutes and preferred depth because both have persistent user columns. The existing handler previously accessed nonexistent fields. It now also accepts the original flat preference fields. The form uses the system IANA timezone list, shows 400/422 field messages without echoing raw inputs, invalidates saved form state and reloads the profile after a successful save. The success toast reflects PATCH confirmation. Fixed SQL parameter binding when selecting an active topic and preserved existing learning goals. Both profile reads and updates now handle the session service’s object-shaped storage while returning the documented goals list.

### 4. Development billing

Updated `streamlit_app/billing.py`, `app_pages/subscription_billing.py` and the existing account limits read. The adapter parses plan or tier, optional period end and bounded usage meters. The local limits handler now uses subscription period fields and returns the declared usage keys. Upgrade and downgrade both display “Development mode - billing disabled”. Live payment history is unavailable. No checkout, portal or payment processing is invoked.

### 5. Request and response audit

Checked the Streamlit call sites against registered FastAPI routes, inline models, `src/api/schemas/` and the knowledge-engine and today's-learning specifications. Updated the shared HTTP client, learning, revision and vault parsers, source serializer, knowledge bank, memory coach, concept, note, Q&A and retry components. Malformed envelopes now produce recoverable failures in the typed adapters. Source retry accepts HTTP 202 and reads the existing source status resource. Source-specific concepts preserve null mastery. Review timestamps match the stored timezone. The shared client passes through validation, quota and retry problem details to their consumers.

| Other request family | Fields or parameters checked |
| --- | --- |
| Source import, lists, details and retry | Form fields `source_type`, `title`, `original_url`, cursor and limit, source ID, boolean `force`, GET /sources/{id}/status |
| Notes and concepts | IDs, version history, note patch `title` and `content_md`, integer restore `version`, mastery and citations |
| Grounded Q&A | `question` up to 2,000 characters, optional UUID list `source_ids`, integer `k` |
| Sessions, plans and recommendations | `source_id` for topic and advice, `plan_item_id` and `session_type` for focus sessions, item `status`, active topic, today and recommendations reads |
| Revision, vault, dashboard and probes | Card and concept IDs, `rating`, `elapsed_ms`, cursor and limit, total due, review statistics, weak concepts, dashboard, streak, health and readiness |

### 6. Playwright evidence

[Port 8501 diagnostics](screenshots-not-captured.md) and [screenshots](validation-screenshots/) document the attempt and separate worktree preview. The supplied server could not find its entrypoint. No fixtures were used for browser evidence. Live API requests on port 8000 timed out, and a separate backend start failed PostgreSQL authentication. No credentials or running container settings were changed. Populated data, real persistence and authenticated end-to-end flows remain unverified.

### 7. Responsive layout

Updated both Streamlit config files, shared theme styles, dashboard metrics, header, memory coach, history, analytics, profile, billing and recall controls. Reused the design reference's navy, teal, outline, 10 px radius and spacing values through the existing tokens and theme. Columns stack on phones, the five learning stages and review metrics reflow within the dashboard, and long labels can wrap. Playwright measured document and main-content widths at 375, 768 and 1440 px on all five affected screens. No horizontal overflow appeared in the captured unavailable states. Populated layouts still need live visual verification.

## Verification

- **289 tests passed with 7 warnings.** The selection covers Streamlit AppTest screens, typed request and response validation, both evaluation outcomes, persistence calls for graded reviews, missing and zero mastery, history pagination, profile reload and validation, active-topic storage, development billing notices, and M3 acceptance cases. These isolated tests use the repository’s test doubles. Browser capture used none.
- Ruff lint and formatting passed for all 43 changed Python files. Mypy passed for all 28 changed Streamlit files. Git whitespace checks passed.
- Generated the FastAPI OpenAPI document locally and checked the UI's request paths, query parameters and request bodies. Backend integrations still need live database verification.
- Playwright recorded one entrypoint error on port 8501 and 15 worktree captures. The [capture index](screenshots-not-captured.md) links each page and viewport. Every mobile retry returned to a visible error banner. The temporary preview was stopped.

Reproduce the test selection from the worktree using Python 3.12 and the project dependencies. The configuration isolates these unit tests from the root database setup.

```powershell
python -B -m pytest -q -o addopts= --confcutdir=tests/unit/streamlit_app tests/unit/streamlit_app tests/unit/api/test_recall_scoring.py tests/unit/test_today_routes.py tests/unit/m3/test_auth_fixes.py tests/unit/m3/test_m3_acceptance.py
```

## Remaining issues

- The running instance on port 8501 needs a valid app mount or entrypoint. The API and authenticated learner session were unavailable, so the screenshots verify failure states only. Profile persistence, graded reviews, subscription data, and populated responsive layouts have no live end-to-end confirmation.
- Four requested paths have no local producer. Their external wire formats require confirmation against a deployment exposing those paths. The existing versioned routes in the table above are the locally verifiable contracts.
- Learning history in this checkout represents daily per-source review groups. Free-recall logs currently record zero elapsed time. Payment processing stays disabled.

## Changed files

- `.streamlit/` — `config.toml`
- `src/api/routes/` — `analytics.py`, `auth.py`, `exercises.py`, `memory.py`, `sessions.py`, `sources.py`
- `src/api/schemas/` — `analytics.py`, `auth.py`, `exercises.py`
- `streamlit_app/.streamlit/` — `config.toml`
- `streamlit_app/` — `analytics.py`, `api.py`, `billing.py`, `history.py`, `learning.py`, `profile.py`, `recall.py`, `recall_fixtures.py`, `revision.py`, `vault.py`
- `streamlit_app/app_pages/` — `active_recall.py`, `active_recall_coach.py`, `knowledge_bank.py`, `learning_history.py`, `memory_analytics.py`, `memory_coach.py`, `profile_settings.py`, `subscription_billing.py`
- `streamlit_app/components/` — `concept_viewer.py`, `header.py`, `learning_plan.py`, `learning_progress.py`, `memory_vault.py`, `notes_viewer.py`, `qa_interface.py`, `smart_revision.py`, `source_retry.py`
- `streamlit_app/theme/` — `styles.py`
- `tests/unit/streamlit_app/` — `test_analytics.py`, `test_billing.py`, `test_history.py`, `test_profile.py`, `test_recall.py`
- `tests/unit/` — `test_today_routes.py`
- Worktree evidence — `UI-INTEGRATION-REPORT.md`, `screenshots-not-captured.md` and 16 PNG files in `validation-screenshots/`.
