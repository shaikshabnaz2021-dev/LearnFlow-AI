# LEARNFLOW-16 · Today's Learning

LEARNFLOW-3 / LEARNFLOW-12 · 25 December 2026 · feat/LEARNFLOW-16-todays-learning-ui at 486e353

The Streamlit app now exposes **Today's Learning** directly below Dashboard at /todays_learning. The page reads the active topic on every run, switches by owned source ID, shows the selected topic's activities, starts or resumes a focus session, and saves completion. The review count spans all topics. Smart Revision opens the existing Memory coach queue. No later screens were created. No commit, push or branch change was made.

**Delivery location.** This worktree's permission profile explicitly makes .agents read-only. Creating .agents/tasks/m3-todays-learning-ui returned EPERM. The directly readable evidence is in validation-m3/. The accompanying archive contains this report, raw logs and screenshots under the requested .agents/tasks/m3-todays-learning-ui/ prefix.

## Integration decisions and limits

- The pending docs/spec/contracts/memory-experience.md was absent. I used the checked-in route schemas and the resource, error and pagination guidance in docs/spec/06-API-RESOURCE-DESIGN.md, 06-API-ERROR-CONTRACTS.md and 06-PAGINATION-FILTERING.md. Reconcile the three route changes below with the parallel backend branch before merging.
- **Server persistence.** The previous active topic dictionary was lost on restart. The route now uses a per-user, non-expiring key on the configured Redis service and rechecks database ownership on read. The default for a learner without a valid selection remains the newest owned source. An unavailable store returns 503. API or UI restarts retain the selection while Redis retains its data. Redis restart durability depends on the deployment's persistence and eviction settings. Switching touches no historical plan, focus or review records.
- **Live data.** The screen uses the existing API_BASE_URL and session override, plus the shared bearer-token helper. The existing app reads access_token from Streamlit state but I found no sign-in page here that sets it. No login bypass or hardcoded learner was added. I tested transport and routes in isolation. I did not exercise a signed-in PostgreSQL/Redis deployment, failover or an actual datastore restart.
- **Stage support.** The five-stage method guide uses the dashboard definitions. Explicit stage values drive the current step when provided. The current plan schema lacks a five-stage field, so review maps to Revise, exercise to Apply and ordinary study/focus to Learn. The current backend does not emit the full sequence. For active study or focus sessions without explicit stages, the UI offers a five-step guide. It labels the learner's place as browser-session state and keeps this separate from server-confirmed activity completion. No completed steps or activities are invented for live users. The progress bar counts completed eligible activities for the selected topic today. A focus session corresponds to one activity.
- **Governance flag.** ADR-011 makes Figma canonical. I found no approved LEARNFLOW-16 frame or confirmed Jira reuse declaration in this checkout. The UI specification lists Figma handoff as planned. I reused existing dashboard cards, colors, stage labels, two-column layout, sidebar and shared state components. No raw Stitch output was converted to code. Record pattern reuse or link the approved responsive/state frames before design sign-off. Relevant requirements include FR-SC-5 and FR-MC-4, with SC-01 and SC-05 in 07-UI-UX-DESIGN.md.

## API inventory

All paths below are relative to /api/v1. They exist in this checkout. No guessed M3 URL is called. The app selects one adapter **before** making any page requests.

| Real route | Purpose | Development behavior |
|---|---|---|
| GET /sessions/active-topic | Read current source and topic, show errors including 404 | Per-browser sample selection or no topic |
| GET /sources?limit=100&cursor=… | Read all topic options with encoded opaque cursors | Three sample sources or none |
| POST /sessions/start-topic | Switch by source_id after ownership check | Update the demo selection only |
| GET /plans/today | Filter plan_items by source_id and omit breaks, skipped and rescheduled items | Five sample activities per topic |
| POST /plans/sessions | Start or resume an owned plan item with its UUID and session type | Allocate an isolated example session ID |
| PATCH /plans/items/{id} | Mark the activity completed and close its linked focus session | Advance that topic's sample progress |
| GET /memory/cards/due?limit=1 | Read total_due across all topics, independent of returned page size | 12 or 0 |
| GET /recommendations | Show enabled recommendations in ranked order alongside the static stage guide | Example active recall tip when a topic exists |

LEARNFLOW_TODAY_DEV_FIXTURES accepts only **sample** or **empty**. Unset and all other values select real HTTP. Both development modes have a visible banner, do not contact the API on this page and retain sample state only for the browser session. The Knowledge Engine fallback helper is deliberately excluded because it may substitute fixtures for HTTP failures. Transport errors, malformed data and failed writes surface as errors. The shared sidebar skips its separate unauthenticated count here.

## Files changed

| Path | Purpose |
|---|---|
| streamlit_app/main.py | Register the page and allow automatic sidebar collapse on small screens. |
| streamlit_app/app_pages/todays_learning.py | Topic picker, activities, progress, session controls, revision and method panels, loading, empty and error states. |
| streamlit_app/learning.py | Validate responses, isolate learner reads, paginate sources and call real mutations. |
| streamlit_app/learning_fixtures.py | Implement explicitly gated, browser-local development scenarios. |
| streamlit_app/api.py | Reuse the existing client for uncached authenticated GETs and authenticated PATCH/POST requests. |
| streamlit_app/components/learning_plan.py | Expose the same five stage and method definitions to both pages. |
| streamlit_app/components/sidebar.py | Route the former placeholder action to Today, improve CTA contrast and avoid a duplicate due request. |
| streamlit_app/components/today_learning.py | Route Dashboard's nonfunctional Switch Topic control to Today and correct the stale availability notice. |
| src/api/routes/sessions.py | Persist topic selection outside the API process and verify ownership. |
| src/api/routes/recommendations.py | Resolve the same saved topic and count eligible review/learning cards consistently. |
| src/api/routes/plans.py | Read scheduled plan rows separately from due reviews. Use validated UUIDs, lock and verify ownership on start, reuse an open session and close it on completion. |
| tests/unit/streamlit_app/test_todays_learning.py | Verify gating, failures, history, auth, cursor encoding, filtering, counts and mutations. |
| tests/unit/test_today_routes.py | Isolated route tests with mocked database and Redis connections. |
| tests/e2e/todays_learning.cjs | Standalone Playwright regression and screenshot capture with three headless Streamlit instances and a loopback HTTP 503 responder. |
| validation-m3/ | This report, snapshot note, twelve PNG captures and verbatim validation logs. |

## Incidental defects

Fixed the Dashboard switch that only set a placeholder flag and the sidebar CTA that said selection was unavailable. The sidebar's near-white CTA text previously sat on a very light background. The Dashboard still labels its most recent import preview. Its other cards were not rebuilt. The old plan route used review-card IDs as invalid PlanItemResponse objects, and session creation attempted to parse already validated UUIDs. The route fixes above address those failures.

Observed without modifying the other pages: Knowledge Bank, Notes and Concepts refresh controls call get_endpoint.clear() on an undecorated function. The existing cached GET helper does not forward a bearer token. The Dashboard Smart Revision and Memory coach counts use returned list length, which can undercount a limited result. Existing Knowledge Engine failure-triggered fixtures remain outside this page. No changes to Knowledge Bank, Notes, Concepts or Q&A page files.

## Worktree coordination

During validation another process wrote .codex-task.md, revised the page, activity schema and Playwright suite, and produced its own artifacts/ tree. Those edits were preserved. The updated implementation includes an adaptive two-column grid, descriptions, the in-session stage guide and all enabled recommendations. I reran the frontend suite, browser tests and type checker against the revised files, including the additional check that session creation returned a matching plan item ID. The earlier frontend-final.txt, mypy.txt and playwright-final.txt logs remain for comparison.

## Validation

Python 3.12.16 from the repository's existing .venv, Streamlit 1.68.0. Run from the worktree root. Raw output is linked below.

| Command or check | Exit | Result |
|---|---:|---|
| python -m pytest tests/unit/streamlit_app before changes | 0 | [7 passed in 2.71s](frontend-baseline.txt). No pre-existing frontend failures. |
| python -m pytest tests/unit/streamlit_app after changes | 0 | [21 passed in 7.14s](frontend-current.txt) |
| python -m pytest tests/unit/test_today_routes.py | 0 | [4 passed, 5 warnings in 7.63s](route-tests.txt). Existing pythonjsonlogger deprecation and SQLAlchemy metadata warnings. |
| python -m mypy --follow-imports=silent on the 11 changed app and route modules | 0 | [No issues](mypy-current.txt) |
| python -m ruff check and python -m ruff format --check on all 13 changed Python files | 0 / 0 | All checks passed and all files formatted after fixes. |
| node tests/e2e/todays_learning.cjs with the Python and Chromium executable paths | 1 then 0 | [Initial run](playwright-initial.txt) read the sample before streamed HTML settled. Added explicit content waits. [Original rerun](playwright-final.txt) passed all states, flow, isolation and viewport checks. |
| Expanded Playwright suite after concurrent changes | 1 then 0 | [First expanded run](playwright-grid.txt) used the wrong skeleton selector. [Revised suite](playwright-expanded.txt) verified loading, the normal client against a loopback responder, retry after a rejected write, all five steps, 404/501/503 errors and connection loss. |
| Current Playwright suite | 0 | [Final browser run](playwright-current.txt) includes the additional in-progress capture and progress checks. |
| git diff --check | 0 | No whitespace errors. |

For reproduction, set PLAYWRIGHT_CORE to the installed playwright-core module directory if it is outside Node's normal resolution paths. Run `node tests/e2e/todays_learning.cjs "<python executable>" "<chromium executable>" "validation-m3/screenshots"`. The final test also uses an isolated HTTP stub for loading, a rejected start, retry, guided progression and data-area failures. No remote account is involved. The test creates and stops its own loopback servers. The Streamlit agent API also returned ready for all three states and exposed Complete activity after starting a sample session. An exploratory Windows asyncio connection reset occurred when a browser tab disconnected. A similar Windows connection reset was logged at shutdown after the expanded suite passed.

## Screenshot inventory

[State snapshot and links to all twelve PNGs](screenshots/state-snapshot.md). Sample, empty and HTTP 503 each have desktop, tablet and mobile captures at widths of 1440, 820 and 390 pixels. Three additional desktop captures show loading, an active session and completion after switching away and back. No horizontal overflow was measured in the tested viewports.
