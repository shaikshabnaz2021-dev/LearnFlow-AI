# LEARNFLOW-25 · AI Study Coach

Open **AI Study Coach** beside **Today's Learning** in the sidebar, or visit `/study_coach`. Tested 2026-12-29 on `feat/m3-study-coach-ui` from `3f5634f`. The Jira key is supplied for tracking. No Jira issue or design approval was created here.

## Implementation

- [Coach page](../../streamlit_app/app_pages/study_coach.py) and [navigation](../../streamlit_app/main.py). The old plan list remains available as [Study plan](../../streamlit_app/app_pages/study_plan.py) at `/study_plan`, with its original `GET /plans/today` behavior. The existing Smart Revision page is registered at `/smart_revision` for the review link. The Coach and Smart Revision skip the separate cached sidebar due-count request.
- [Client](../../streamlit_app/coach.py), [development fixtures](../../streamlit_app/coach_fixtures.py) and [tests](../../tests/unit/streamlit_app/test_coach.py). No backend changes.
- [ADR-011](../../docs/adr/ADR-011-design-development-workflow.md) handoff category **reuses existing pattern**. The screen uses the existing theme, Today card layout, stage order, shared empty state and Smart Revision mastery formatter. No Stitch output was imported. The stage list stacks at narrow container widths and the advice grid wraps.

## Data boundaries

Both Coach routes exist under `/api/v1` in [the merged sessions router](../../src/api/routes/sessions.py). The client uses the existing API base override and bearer token. It keeps no advice or topic cache. Every visit, refresh and retry repeats the GET and, when a topic exists, the POST.

| Real request | How the UI uses it |
| --- | --- |
| `GET /sessions/today` | Active topic, five stages and scores, total cards due, session counts and minutes for today and this week, and the estimated duration of today's plan. The backend aggregates stages and due counts across topics. |
| `POST /sessions/coach-advice` | Sends only `{"source_id":"<active source UUID>"}`. Reads `advice`, nullable `stage`, `due_count` and `recommended_method`. Shows the service recommendation and method. The study and revision prompts use the method, topic and due count. Pacing uses the GET estimate. No LLM is called. |

The [contract](../../docs/spec/contracts/todays-learning.md) covers today's response and OD-2 in sections 2 and 7. This checkout omits the advice POST from that document, so the [merged request and response schemas](../../src/api/schemas/sessions.py) and route define it. The server currently resolves the authenticated user's active topic itself, even when given a source ID. It does not echo that ID. A change in a different tab between the two requests cannot be verified from the POST response. Refresh reads the current selection again.

- An explicit null stage score displays “Not yet assessed”, zero displays “0%” and an omitted score has no label. Actual zero counts stay visible.
- Only the specific no-active-topic problem on the GET opens the empty screen and skips the POST. Generic 404s, 501s, 503s, transport failures and malformed responses surface an error with **Try again**. No response error can select fixtures.
- Only `LEARNFLOW_COACH_DEV_FIXTURES=sample` (synthetic Neural networks topic and advice) or `LEARNFLOW_COACH_DEV_FIXTURES=empty` (no topic) replaces the client. Both show a development banner. Unset and unrecognized values select the real endpoints. No required endpoint is fixture-only.

## Validation

All commands ran from this worktree. The Python interpreter was the existing read-only `../m3-backend/.venv/Scripts/python.exe` with Python 3.12.16, Streamlit 1.69.0 and pytest 8.4.2. No sibling application source was used. Bytecode writes were disabled. Use the project interpreter as `python` below. Set `PYTHON` to that executable for the capture script. Local tools were Ruff 0.17.6, mypy 1.13.0, Node 22.15.1, Playwright Core 1.50.1 and Chromium 133.0.6943.16. The local mypy module was supplied via `PYTHONPATH` for its command only. Set `NODE_PATH` to the directory containing `playwright-core` and `CHROMIUM_PATH` to an installed Chromium executable when needed.

PowerShell setup for the file lists and temporary output

```powershell
$appFiles = @(
  'streamlit_app/coach.py', 'streamlit_app/coach_fixtures.py',
  'streamlit_app/app_pages/study_coach.py', 'streamlit_app/main.py',
  'streamlit_app/app_pages/study_plan.py'
)
$files = $appFiles + 'tests/unit/streamlit_app/test_coach.py'
$work = New-Item -ItemType Directory -Force .cache/coach-validation
$env:TEMP = $env:TMP = $env:TMPDIR = $work.FullName
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
```

Test subprocesses also used the scratch directory for HOME and USERPROFILE. Git used the original worktree environment.

| Final command | Outcome | Exit code |
| --- | --- | --- |
| `python -B -m pytest -q tests/unit/streamlit_app/test_coach.py --tb=short -p no:cacheprovider` | 33 passed | 0 |
| `python -B -m pytest -q tests/unit/streamlit_app --tb=short -p no:cacheprovider` | 123 passed | 0 |
| `python -B -m pytest -q tests/unit --tb=short -p no:cacheprovider` | 232 passed, 38 warnings | 0 |
| `ruff check --output-format=concise --no-cache $files` | All checks passed | 0 |
| `ruff format --check --no-cache $files` | 6 files formatted | 0 |
| `python -B -m mypy --follow-imports=silent --cache-dir=.cache/coach-validation/mypy $appFiles` | No issues in 5 files | 0 |
| `git diff --check` | No whitespace errors. Git emitted a Windows line-ending notice. | 0 |
| `node artifacts/LEARNFLOW-25/capture.cjs` | 18 PNGs, three refresh confirmations, three fixture-off failures and retries | 0 |

### Earlier runs

- Before edits, the same Streamlit suite exited 1 with 86 passed and 4 failed. All four failures were Smart Revision AppTests because its page was missing from navigation. They pass with registration. The initial Coach-only run exited 0 with 31 passed, before adding first-session and malformed-context tests.
- Initial `ruff check --output-format=concise --no-cache $appFiles` exited 1 for punctuation and imports. `ruff check --fix --output-format=concise --no-cache $appFiles` and `ruff format --no-cache $appFiles` exited 0. With tests added, the same lint command for `$files` exited 1 for compound assertions and a multi-statement raises block. Edits and `ruff format --no-cache $files` (exit 0) resolved them.
- Sample-client and AppTest navigation smoke checks and the Chromium launch probe exited 0. The first combined capture and type-check tool call timed out before returning process statuses. Both commands were repeated successfully. The final screenshots replace that initial set.

### Coverage and limits

The tests check bearer headers and the exact JSON body with HTTPX MockTransport, real-client failure handling, the fixture gate, a topic change on refresh, stale content removal, retry, zero and null scores, first-session data and missing or malformed responses. No authenticated live learner account was used.

The [Playwright script](capture.cjs) starts three loopback Streamlit processes on ports 8625–8627 in sample, empty and fixture-off mode. Each uses the following command with its assigned port.

```text
python -B -m streamlit run streamlit_app/main.py --server.headless=true --server.address=127.0.0.1 --server.port=<port> --server.fileWatcherType=none --browser.gatherUsageStats=false
```

A loopback HTTP server delays a 503 by 3.5 seconds to capture the actual loading state and verify retry. It serves no learner data. The script asserts exactly six GETs, one initial failure and one retry per viewport. It checks the five stages, session and pacing text, refresh confirmation by keyboard or touch, horizontal overflow, page errors and absence of fixture content on failure.

## Screenshots

The first three rows use **sample**. The advice shots are panel crops. Mobile refresh is scrolled to the action. The empty row uses **empty**. Loading and error have fixtures off.

| State | Desktop · 1440 × 1024 | Tablet · 820 × 1180 | Mobile · 390 × 844 |
| --- | --- | --- | --- |
| Context strip | [desktop](screenshots/desktop-context.png) | [tablet](screenshots/tablet-context.png) | [mobile](screenshots/mobile-context.png) |
| Advice panel | [desktop](screenshots/desktop-advice.png) | [tablet](screenshots/tablet-advice.png) | [mobile](screenshots/mobile-advice.png) |
| Refresh confirmation | [desktop](screenshots/desktop-refresh.png) | [tablet](screenshots/tablet-refresh.png) | [mobile](screenshots/mobile-refresh.png) |
| Loading | [desktop](screenshots/desktop-loading.png) | [tablet](screenshots/tablet-loading.png) | [mobile](screenshots/mobile-loading.png) |
| No active topic | [desktop](screenshots/desktop-empty.png) | [tablet](screenshots/tablet-empty.png) | [mobile](screenshots/mobile-empty.png) |
| HTTP 503 | [desktop](screenshots/desktop-error.png) | [tablet](screenshots/tablet-error.png) | [mobile](screenshots/mobile-error.png) |
