# LEARNFLOW-24 · Active Recall Coach

The Streamlit page is available at `/active_recall` on `feat/m3-active-recall-ui`, based on `4a28692`. Under ADR-011 this screen reuses existing patterns from Today’s Learning, the shared navigation, API state components and LearnFlow theme tokens. The purple accent is the existing Active Recall token. No Figma frame was supplied. No existing screen or backend route was redesigned.

## Files

- `streamlit_app/main.py` registers the page and skips the unrelated sidebar due-count request on this route.
- `streamlit_app/app_pages/active_recall.py` contains the responsive practice form, queue, feedback, session summary and loading, error and empty states.
- `streamlit_app/recall.py` handles private reads, evaluation, ordering, validation and scoring. It reuses the Today client’s response parser and pagination model.
- `streamlit_app/recall_fixtures.py` supplies synthetic sample and empty queues.
- `streamlit_app/api.py` retains the problem detail on private 404s so the client can identify a missing snapshot. A numeric TTL of 30 seconds keeps the same cache duration without importing NumPy and pandas for time-string parsing.
- `tests/unit/streamlit_app/test_recall.py` and `tests/e2e/active_recall.cjs` cover the client, screen and browser flow.
- `artifacts/LEARNFLOW-24/README.md` and `screenshots/*.png` contain the validation evidence.

## Data sources and assumptions

The default source is the configured LearnFlow API. The exact values `LEARNFLOW_RECALL_DEV_FIXTURES=sample` and `LEARNFLOW_RECALL_DEV_FIXTURES=empty` select a visibly labelled, network-free development client. Other values leave fixtures off. Sample uses four synthetic study concepts and a deterministic two-keyword evaluator. Empty returns no prompts. Session results live in the current Streamlit session and reset on a source, API base or credential change. Development answers never go to the API.

To preview locally, run `python -m streamlit run streamlit_app/main.py` and choose **Active Recall Coach**. Set the flag before starting Streamlit for a demo. Remove the flag for live requests.

The requested `docs/spec/contracts/todays-learning.md` is absent at this revision. The applicable sources are [Today’s Learning](../../streamlit_app/learning.py), the [Knowledge Engine contract](../../docs/spec/contracts/knowledge-engine.md), [memory routes](../../src/api/routes/memory.py), [concept routes](../../src/api/routes/concepts.py), [exercise routes](../../src/api/routes/exercises.py) and [router registration](../../src/api/main.py).

| API under `/api/v1` | Status and use |
| --- | --- |
| GET `/memory/cards?limit=100&cursor=…` | Implemented. Omit cursor on page one. Select the first new, learning or review card per linked concept across pages. The front is the prompt and the back is the reference. |
| GET `/concepts/{concept_id}/mastery` | Implemented. One private read per selected concept. The list serializer can turn an unknown score into zero. The snapshot route distinguishes a missing snapshot from assessed zero. |
| POST `/exercises/free-recall/evaluate` | Registered stub returning HTTP 501. The screen sends the card ID, concept ID and answer. Live evaluation and mastery persistence require backend implementation. |

The [sprint plan](../../docs/spec/PHASE2-SPRINT2-PLAN.md) lists `/memory/free-recall/evaluate`, which is absent from the memory router. The exercises router also registers `/exercises/memory/free-recall/evaluate` as a second 501 stub. The client makes a single submission to the shorter registered path. The generation stubs are unnecessary because the screen uses existing cards. The FSRS review route accepts a numeric rating and cannot grade a text answer.

The evaluator currently accepts an untyped dictionary. The proposed JSON request is `{"concept_id":"<uuid>","card_id":"<uuid>","answer":"…"}`. The proposed success response is `{"verdict":"partial","mastery_score":0.25}`. Verdict must be correct, partial or incorrect. The required mastery field accepts null or a number from 0 through 1. A malformed success or failed submission leaves progress unchanged and the answer editable for retry.

OD-2 handling preserves null as “not yet assessed” and 0.0 as “0%”. Only the matching `RESOURCE_NOT_FOUND` 404 with detail `Mastery data '<concept_id>' not found` means there is no snapshot. Other 404s, 501s, 503s and transport failures show errors. No error selects a fixture. Assessed prompts sort by ascending mastery, followed by unassessed prompts in source order. The queue stays fixed during the session. Correct earns 1 point, partial 0.5 and incorrect 0. The denominator is the number answered. The last result remains visible until **View summary**.

## Validation environment

Commands ran from the worktree root on Windows with Python 3.12.16, Streamlit 1.69.0, Node 22.15.1, Playwright Core 1.50.1 and Chromium 133.0.6943.16. The existing Python environment was used read-only with bytecode disabled. Temporary files, browser profiles and tool caches were directed into the worktree. The environment lacked parts of protobuf, Click, NumPy and the certifi CA bundle. Temporary copies of locally available protobuf 5.28.1 and Click 8.4.2 were placed on the validation process’s PYTHONPATH. For the browser test, SSL_CERT_FILE pointed at a temporary PEM of Node’s built-in trusted roots. TLS verification remained enabled. No dependencies were installed or upgraded.

The following commands use `python`, `ruff` and `node` for the available executables. `PYTHON` and `CHROMIUM_PATH` are executable paths and `PLAYWRIGHT_CORE` points to the installed module. The pytest flags isolate the frontend from the backend conftest and repository-wide plugins. The browser test launches and shuts down its own loopback Streamlit instances and HTTP test server. It does not require a learner account or write to a database.

### Unit tests

```powershell
python -B -m pytest --noconftest -o addopts= -p no:cacheprovider -q tests/unit/streamlit_app/test_recall.py
python -B -m pytest --noconftest -o addopts= -p no:cacheprovider -q tests/unit/streamlit_app
```

| Run | Outcome | Exit code |
| --- | --- | --- |
| Existing frontend suite, initial | Collection failed on an incomplete NumPy installation during Streamlit TTL parsing | 2 |
| Existing frontend suite, numeric TTL | 44 passed | 0 |
| Recall, first run | 17 passed, 2 failed due to the relative AppTest entrypoint path | 1 |
| Recall, second run | 18 passed, 1 failed because the last HTML node contained styles. Scoped the assertion to the queue | 1 |
| Recall, corrected | 19 passed, 2 importlib metadata deprecation warnings | 0 |
| Full frontend suite with recall | 63 passed, 2 importlib metadata deprecation warnings | 0 |

The tests exercise flag allowlisting, source changes, authenticated pagination, weakest-first selection, missing snapshots, assessed zero, request path and body, blank and duplicate submission, invalid responses, all three results, progress, summary, restart and initial empty state.

### Static checks

```powershell
$files = @("streamlit_app/recall.py", "streamlit_app/recall_fixtures.py", "streamlit_app/app_pages/active_recall.py", "streamlit_app/main.py", "streamlit_app/api.py", "tests/unit/streamlit_app/test_recall.py")
ruff check --output-format concise @files
ruff format @files
ruff check --select PT018 --fix --unsafe-fixes @files
ruff check @files
ruff format --check @files
python -B -m mypy @files
git diff --check
```

Initial Ruff checks exited 1 on a suppressible exception handler and punctuation in the five app files, then 1 on compound assertions after adding the tests. Formatting and the targeted PT018 assertion split exited 0. Final Ruff lint, format check, mypy and Git whitespace check each exited 0. Mypy passed both the five app files and the six-file set.

### Runtime and browser

```powershell
$env:LEARNFLOW_RECALL_DEV_FIXTURES = "sample"
python -B -m streamlit run streamlit_app/main.py --server.headless=true --server.address=127.0.0.1 --server.port=18764 --server.enableAgentApi=true --server.fileWatcherType=none --browser.gatherUsageStats=false
```

The first server launch exited 1 because Click was incomplete. After supplying the temporary dependency, the local agent API returned `ready` for opening `active_recall`, submitting a sample answer and advancing to prompt two. The server was stopped after verification. An initial Chromium launch probe and desktop screenshot smoke check both exited 0.

```powershell
node tests/e2e/active_recall.cjs "$env:PYTHON" "$env:CHROMIUM_PATH"
```

The first Playwright run exited 1 after completing sample and empty coverage. HTTPX could not initialize the live client because certifi’s PEM file was missing. The retry used Node’s trusted roots as described above.

The final Playwright run exited **0**. All 27 screenshots and three live-client retry scenarios passed. The first run logged a Windows connection reset at browser teardown. No Streamlit exception appeared in the final run. Each viewport exercised HTTP 404, 501, 503, a dropped connection, a failed evaluation with the original answer preserved, and a successful retry using the loopback server. Sample and empty modes made zero requests. No signed-in FastAPI or database deployment was exercised.

## Screenshots

Playwright checked the desktop (1440 × 1000), tablet (820 × 1024) and mobile (390 × 844) layouts for overflow before increasing only the capture height to include Streamlit’s inner scrolling content. The first six rows use sample mode. Empty uses the empty fixture. Loading and error use the live client with fixtures off, with the card request held and then answered with HTTP 503. Each link shows the saved PNG dimensions.

| State | Desktop | Tablet | Mobile |
| --- | --- | --- | --- |
| prompt | [1440 × 1005](screenshots/prompt-desktop.png) | [820 × 1477](screenshots/prompt-tablet.png) | [390 × 1530](screenshots/prompt-mobile.png) |
| answer-input | [1440 × 1005](screenshots/answer-input-desktop.png) | [820 × 1477](screenshots/answer-input-tablet.png) | [390 × 1530](screenshots/answer-input-mobile.png) |
| evaluation-result | [1440 × 1191](screenshots/evaluation-result-desktop.png) | [820 × 1663](screenshots/evaluation-result-tablet.png) | [390 × 1742](screenshots/evaluation-result-mobile.png) |
| mastery-feedback | [1440 × 1225](screenshots/mastery-feedback-desktop.png) | [820 × 1697](screenshots/mastery-feedback-tablet.png) | [390 × 1783](screenshots/mastery-feedback-mobile.png) |
| session-progress | [1440 × 1039](screenshots/session-progress-desktop.png) | [820 × 1511](screenshots/session-progress-tablet.png) | [390 × 1597](screenshots/session-progress-mobile.png) |
| summary | [1440 × 1002](screenshots/summary-desktop.png) | [820 × 1215](screenshots/summary-tablet.png) | [390 × 1268](screenshots/summary-mobile.png) |
| empty | [1440 × 1002](screenshots/empty-desktop.png) | [820 × 1026](screenshots/empty-tablet.png) | [390 × 846](screenshots/empty-mobile.png) |
| loading | [1440 × 1002](screenshots/loading-desktop.png) | [820 × 1026](screenshots/loading-tablet.png) | [390 × 846](screenshots/loading-mobile.png) |
| error | [1440 × 1002](screenshots/error-desktop.png) | [820 × 1026](screenshots/error-tablet.png) | [390 × 846](screenshots/error-mobile.png) |
