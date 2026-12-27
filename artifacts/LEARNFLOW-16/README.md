# LEARNFLOW-16 · Today’s Learning

Streamlit route `/todays_learning` on `feat/LEARNFLOW-16-todays-learning-ui` at `486e353`. The page reuses the existing dashboard stage definitions, LearnFlow theme tokens, API client, navigation and status components under ADR-011. It uses a responsive grid with two desktop panels that stack when either panel would be narrower than 320 px.

## Files

These files were already in progress when I inspected the worktree. I extended them and the browser test that appeared during the work.

- `streamlit_app/app_pages/todays_learning.py`
- `streamlit_app/learning.py`
- `streamlit_app/learning_fixtures.py`
- `tests/unit/streamlit_app/test_todays_learning.py`
- `tests/e2e/todays_learning.cjs`

The following shared changes were present at the start and supply navigation, stage definitions and API helpers. I left them in place.

- `streamlit_app/api.py`
- `streamlit_app/main.py`
- `streamlit_app/components/learning_plan.py`
- `streamlit_app/components/sidebar.py`
- `streamlit_app/components/today_learning.py`

I did not edit the concurrent changes to `src/api/routes/{plans,recommendations,sessions}.py`, `tests/unit/test_today_routes.py`, the separate validation-m3 evidence or the existing screens. The results of my runs are in this directory.

## Data and API coverage

By default the page calls the configured API with the current session’s bearer token when available. It bypasses shared learner-data caches and the legacy Knowledge Engine fixture fallback. Only `LEARNFLOW_TODAY_DEV_FIXTURES=sample` or `LEARNFLOW_TODAY_DEV_FIXTURES=empty` selects `learning_fixtures.FixtureAPI` before requests. Both modes show a development notice and use local session state. Sample mode supplies three topics, staged activities, a method recommendation and a global review total. Empty mode has no topics or due cards. Other values leave fixtures off.

The worktree has no `docs/spec/contracts/` directory. The implementation follows the available route schemas, the resource design and the Today View in `docs/spec/07-UI-UX-DESIGN.md`. All eight referenced routes are registered in this checkout under `/api/v1`.

| Method and path | Use |
| --- | --- |
| GET `/sessions/active-topic` | Read active source and topic name. A 404 remains visible and offers topic selection. |
| GET `/sources?limit=100&cursor=…` | Load source choices, omitting the cursor on the first page. |
| POST `/sessions/start-topic` | Change the active source and confirm its ID. |
| GET `/plans/today` | Filter to the active source, excluding breaks, skips and rescheduled items. |
| POST `/plans/sessions` | Start a session linked to the current plan item. |
| PATCH `/plans/items/{item_id}` | Save completion and verify the updated item. |
| GET `/memory/cards/due?limit=1` | Read the server’s cross-topic total, independent of the returned page size. |
| GET `/recommendations` | Display enabled methods and reasons in ranked order. |

The API has no dedicated five-stage persistence field on PlanItemResponse. An explicit stage is honored if supplied. Review maps to Revise and exercise to Apply. For untagged study and focus sessions, the learner advances through a browser-session guide keyed by focus session ID. Guide changes never mark a plan item complete. The progress bar uses completed eligible activities for the selected topic today. The guide position resets on loss of the Streamlit session.

## Validation

Tests ran from the worktree with Python 3.12.16, Streamlit 1.68.0, Node 22.15.1, Playwright Core 1.57.0 and Chromium 133.0.6943.16. The existing Python environment was used read-only with bytecode disabled. Browser profiles and temporary files were directed into the worktree. Set PYTHON and CHROMIUM_PATH to the matching executables and make playwright-core resolvable through NODE_PATH or PLAYWRIGHT_CORE.

See [Python and git commands](checks.txt) and [browser command and output](playwright.txt).

- The frontend baseline passed 16 tests with exit 0. The first combined run passed 20 tests with exit 0. The final isolated suite passed 25 tests with exit 0. Five existing warnings concern pythonjsonlogger and SQLAlchemy metadata.
- mypy, Ruff lint, Ruff formatting and git diff --check each exited 0.
- Streamlit’s local agent API returned ready for the page, session start and activity completion. The next sample stage was Revise.
- The [first extended Playwright run](playwright-initial.txt) exited 1 on an incorrect skeleton selector. The corrected check waits for the topic container’s busy state.
- Final Playwright exit 0. Verified loading, sample, empty, in-progress, completion, changing topics and resuming, all five stages, enabled recommendations, review totals, failed start and retry, HTTP 404/501/503 and transport loss. The Windows asyncio server logged a connection reset during browser teardown. Browser assertions passed and no Streamlit application exception appeared.

Browser tests exercise a running Streamlit app with gated development fixtures and a loopback HTTP test server. The server simulates API responses only inside the test process. No signed-in deployment with PostgreSQL and Redis was exercised. The isolated route tests use test doubles.

## Screenshots

Playwright checked 1440 × 1000, 820 × 1024 and 390 × 844 viewports before expanding the capture height to include the inner scrolling content. Error images show HTTP 503 with fixtures off. Loading shows the active-topic request in progress.

| Screenshot | Pixels |
| --- | ---: |
| [complete-desktop.png](screenshots/complete-desktop.png) | 1440 × 1276 |
| [empty-desktop.png](screenshots/empty-desktop.png) | 1440 × 1117 |
| [empty-mobile.png](screenshots/empty-mobile.png) | 390 × 1609 |
| [empty-tablet.png](screenshots/empty-tablet.png) | 820 × 1508 |
| [error-desktop.png](screenshots/error-desktop.png) | 1440 × 1104 |
| [error-mobile.png](screenshots/error-mobile.png) | 390 × 1563 |
| [error-tablet.png](screenshots/error-tablet.png) | 820 × 1439 |
| [in-progress-desktop.png](screenshots/in-progress-desktop.png) | 1440 × 1342 |
| [loading-desktop.png](screenshots/loading-desktop.png) | 1440 × 1000 |
| [sample-desktop.png](screenshots/sample-desktop.png) | 1440 × 1342 |
| [sample-mobile.png](screenshots/sample-mobile.png) | 390 × 2188 |
| [sample-tablet.png](screenshots/sample-tablet.png) | 820 × 2087 |
