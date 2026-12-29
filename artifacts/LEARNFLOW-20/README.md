# LEARNFLOW-20 · Smart Revision

Validated on 2026-12-27 in `feat/m3-smart-revision-ui` at base `486e353`. Open **Smart Revision** in the sidebar or use **Start Revision** on the Dashboard. The route is `/smart_revision`. Press **F** or activate the flip button with Enter, Space, a click, or a tap. Rating buttons appear only on the answer side.

## API and data boundaries

The contract is absent from this checkout. Sections 4 and 7 of `docs/spec/contracts/todays-learning.md` were read from the M3 backend worktree. Both routes are registered in this base revision by [main.py](../../src/api/main.py) and implemented in [memory.py](../../src/api/routes/memory.py). No required route is missing on develop at this base. The UI uses the existing versioned API base and bearer credentials, with uncached learner reads.

| Request under `/api/v1` | Use |
| --- | --- |
| `GET /memory/cards/due` | One session uses the default batch of up to 50 cards, earliest `fsrs_due` first. A completed batch offers another if more are due. |
| `GET /memory/cards/due?limit=1` | Read `total_due` across topics on load and after confirmed reviews. A failed count can be retried without resubmitting a review. |
| `POST /memory/cards/{card_id}/review` | Send integer `rating` (Again 1, Hard 2, Good 3, Easy 4) and `elapsed_ms`. Verify the returned card ID. Use `next_due` for individual dates and group by UTC date for the summary. |

OD-2 is pending. An explicit null `mastery_score` displays “Not yet assessed”, zero displays “0%”, and an omitted field hides that label. The current base card schema omits mastery.

Only `LEARNFLOW_REVISION_DEV_FIXTURES=sample` (four synthetic cards) and `LEARNFLOW_REVISION_DEV_FIXTURES=empty` (no due cards) select [development fixtures](../../streamlit_app/revision_fixtures.py). Both show a visible banner and keep reviews local to the session. Unset or unrecognized values select the API. HTTP errors, transport failures and invalid responses never select fixtures. Changing the source, token or API base clears the previous batch.

## Validation

Commands ran from the worktree root. Python 3.12.16, Streamlit 1.69.0 and pytest 8.4.2 came from the existing read-only interpreter at `../m3-backend/.venv/Scripts/python.exe`. No sibling application code was imported. Bytecode writes were disabled. Temporary files and browser profiles were directed inside this worktree. Node 22.15.1 ran Playwright 1.57.0 with installed Chromium 133.0.6943.16. Ruff was 0.16.2.

| Command | Final outcome | Exit |
| --- | --- | --- |
| `python -B -m pytest -q tests/unit/streamlit_app --tb=short -p no:cacheprovider` | 39 passed, including 32 Smart Revision cases | 0 |
| `python -B -m pytest -q tests/unit --tb=short -p no:cacheprovider` | 113 passed, 34 warnings | 0 |
| `ruff check --output-format=concise --no-cache $files` | All checks passed | 0 |
| `ruff format --check --no-cache $files` | All 9 files formatted | 0 |
| `git diff --check` | No whitespace errors | 0 |
| `node artifacts/LEARNFLOW-20/capture.cjs` | 18 PNGs across three viewports, including a fixture-off transport failure and retry | 0 |

Earlier runs of the same pytest commands passed at 33 and 38 Streamlit tests and 107 and 112 full-suite tests (each exit 0) as coverage was added. The initial Ruff lint and format checks exited 1 for import order, an unused import, punctuation and formatting. After editing and running `ruff format --no-cache $files` (exit 0), both checks passed. The first capture run exited 0 but caught the loading skeleton during retry. The final run captures the settled error before retry and checks the error again afterward. The mobile summary is scrolled slightly to include all due dates.

PowerShell file list for the Ruff commands above

```powershell
$files = @(
  'streamlit_app/revision.py', 'streamlit_app/revision_fixtures.py',
  'streamlit_app/app_pages/smart_revision.py', 'streamlit_app/components/revision_session.py',
  'tests/unit/streamlit_app/test_revision.py', 'streamlit_app/components/sidebar.py',
  'streamlit_app/components/smart_revision.py', 'streamlit_app/api.py', 'streamlit_app/main.py'
)
```

The [capture script](capture.cjs) starts three headless Streamlit instances on loopback ports 8620–8622 and shuts them down after testing. Set `PYTHON` to the project interpreter, `NODE_PATH` if Playwright is installed outside the project, and `CHROMIUM_PATH` if using a separate Chromium executable. The script runs the equivalent of the following command for each port with sample, empty and unset fixture modes respectively.

```text
python -B -m streamlit run streamlit_app/main.py --server.headless=true --server.address=127.0.0.1 --server.port=<port> --server.fileWatcherType=none --browser.gatherUsageStats=false
```

The browser run exercises keyboard, pointer and touch interactions, all four ratings, progress, estimated dates, a 2.50/4 average, absence of ratings before reveal, and horizontal overflow checks. The error case uses `API_BASE_URL=http://127.0.0.1:1` with fixtures unset. Unit tests exercise HTTP 404, 501 and 503, failed confirmations and malformed payloads. Successful API responses were tested through mocked client calls. No authenticated learner records were read or written against a live backend.

## Screenshots

| State | Desktop · 1440 × 1024 | Tablet · 820 × 1180 | Mobile · 390 × 844 |
| --- | --- | --- | --- |
| card front | [desktop](screenshots/desktop-card-front.png) | [tablet](screenshots/tablet-card-front.png) | [mobile](screenshots/mobile-card-front.png) |
| card back | [desktop](screenshots/desktop-card-back.png) | [tablet](screenshots/tablet-card-back.png) | [mobile](screenshots/mobile-card-back.png) |
| rating buttons | [desktop](screenshots/desktop-rating-buttons.png) | [tablet](screenshots/tablet-rating-buttons.png) | [mobile](screenshots/mobile-rating-buttons.png) |
| session summary | [desktop](screenshots/desktop-session-summary.png) | [tablet](screenshots/tablet-session-summary.png) | [mobile](screenshots/mobile-session-summary.png) |
| empty | [desktop](screenshots/desktop-empty.png) | [tablet](screenshots/tablet-empty.png) | [mobile](screenshots/mobile-empty.png) |
| error | [desktop](screenshots/desktop-error.png) | [tablet](screenshots/tablet-error.png) | [mobile](screenshots/mobile-error.png) |
