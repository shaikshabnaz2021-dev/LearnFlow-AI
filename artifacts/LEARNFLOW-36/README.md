# LEARNFLOW-36 validation

Run from the root of `feat/subscription-billing-ui` at base `a0ce0ba`. [Delivery report and backend follow-up](../m3-ui-billing/REPORT.md).

## Test environment

The requested interpreter is Python 3.12.16. Its default packages included pytest 9.2.0 and lacked Streamlit. The runs used existing packages through a process-local `PYTHONPATH` to supply pytest 8.4.2, pytest-asyncio 0.26.0 and Streamlit 1.69.0. Both virtual environments were left unchanged. The cache locations below are machine-specific. With a complete virtual environment, only the worktree root is needed on `PYTHONPATH`.

~~~powershell
$py = '..\m3-backend\.venv\Scripts\python.exe'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONUTF8 = '1'
$env:TMP = Join-Path $PWD '.tmp36'
$env:TEMP = $env:TMP
New-Item -ItemType Directory -Force -Path $env:TMP | Out-Null
$env:STREAMLIT_BROWSER_GATHER_USAGE_STATS = 'false'
$cache = Join-Path $env:LOCALAPPDATA 'uv\cache\archive-v0'
$packages = @(
  $PWD.Path
  (Join-Path $cache 'nwBCwb0OBKOqUaRn')  # pytest-8.4.2
  (Join-Path $cache 'QLIgUmE9FKXniygB')  # pytest_asyncio-0.26.0
  (Join-Path $cache 'LRorWTQt9VMHEIw_')  # redis-8.2.1
  (Join-Path $cache 'ywmusE8-9Gs1KzGZ')  # botocore-1.45.10
  (Join-Path $cache '9uKcmMix86eVN_A-')  # boto3-1.45.10
  (Join-Path $cache 'YlTc7uUQZy803WH4')  # openai-3.76.1
  (Resolve-Path '..\..\.venv\Lib\site-packages').Path  # Streamlit 1.69.0
)
$env:PYTHONPATH = $packages -join ';'
~~~

## Final test runs

~~~powershell
& $py -B -m pytest tests/unit/streamlit_app/test_billing.py -q --tb=short -p no:cacheprovider
& $py -B -m pytest tests/unit/streamlit_app/ -q --tb=short -p no:cacheprovider
~~~

| Suite | Passed | Failed | Warnings | Exit |
| --- | ---: | ---: | ---: | ---: |
| [Billing](pytest-billing.txt) | 25 | 0 | 12 | 0 |
| [All UI](pytest-ui.txt) | 219 | 0 | 60 | 0 |

Warnings came from Python import metadata deprecations. Billing coverage includes gate isolation, HTTP and connection failures, retry, threshold boundaries, overages, inconsistent tiers, both button states, the informational CTA, history, and navigation from Profile.

### Earlier runs and corrections

Each command used the environment above and the same pytest flags.

| Test target after `& $py -B -m pytest` and before `-q --tb=short -p no:cacheprovider` | Outcome |
| --- | --- |
| `tests/unit/streamlit_app/test_profile.py` | 13 passed, exit 0. The successful PATCH was mocked. |
| `tests/unit/streamlit_app/test_recall.py` | 17 passed, 2 failed, exit 1. Retired page navigation timed out. Its regression tests now load that script directly. |
| `tests/unit/streamlit_app/test_recall.py tests/unit/streamlit_app/test_ui_validation.py` | 33 passed, exit 0. The final suite also verified the schedule against the current AI Study Coach. |
| `tests/unit/streamlit_app/test_billing.py` | 16 passed, 7 failed, exit 1 during route development. The custom URL caused AppTest to open Dashboard. Matching the page filename fixed it. The next run passed 23, exit 0. Two additional cases brought the final count to 25. |
| `tests/unit/streamlit_app/` | Initial concurrent run had 211 passed and 6 failed, exit 1 during the same URL correction. The final clean run passed 219. |

## Backend check

No server answered at the default local API address. [check_routes.py](check_routes.py) reads the worktree’s FastAPI OpenAPI map and calls the registered recall placeholder directly, without startup, database writes or authentication. The initial import lacked several dependencies. For this check only, the remaining unpacked local uv packages were included before the shared site-packages directory.

~~~powershell
$uiPath = $env:PYTHONPATH
$archives = (Get-ChildItem -LiteralPath $cache -Directory).FullName
$env:PYTHONPATH = (@($packages[0..6]) + $archives + $packages[-1]) -join ';'
$env:AWS_EC2_METADATA_DISABLED = 'true'
& $py -B artifacts/LEARNFLOW-36/check_routes.py
$env:PYTHONPATH = $uiPath
~~~

[Route audit](routes.txt) exited 0. The exact recall handler raised 501. Ten other requested method/path pairs had no exact registration. The report distinguishes missing routes from parameterized or differently named routes. No live profile write was possible.

## Browser validation

Playwright 1.62.1 ran against headless Chrome 159. The cached standalone Chromium shell failed startup due to missing ICU data, so the run used installed Chrome. The harness serves synthetic HTTP responses only on loopback. It does not add fixture modes to the app.

Start three Streamlit processes in separate shells with the test environment above. Set `$port` and `$mode` from each row before running the command.

| Port | Both screen flags | Browser states |
| --- | --- | --- |
| 18536 | `sample` | Loaded |
| 18537 | `empty` | Empty |
| 18538 | Unset or empty string | HTTP 503, Free and Pro via test HTTP server on port 18436 |

~~~powershell
$env:API_BASE_URL = 'http://127.0.0.1:18436'
$env:LEARNFLOW_BILLING_DEV_FIXTURES = $mode
$env:LEARNFLOW_PROFILE_DEV_FIXTURES = $mode
$env:USERPROFILE = $env:TMP
$env:HOME = $env:TMP
& $py -B -m streamlit run streamlit_app/main.py --server.headless=true --server.address=127.0.0.1 --server.port=$port --server.fileWatcherType=none --browser.gatherUsageStats=false
~~~

Run from a fourth shell with the original user profile and worktree-local temporary directory.

~~~powershell
$runtime = Get-Content -Raw (Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\selected-framework')
$playwright = Join-Path $runtime.Trim() 'dependencies\node\node_modules\playwright'
$chrome = 'C:\Program Files\Google\Chrome\Application\chrome.exe'
node artifacts/LEARNFLOW-36/capture.cjs $playwright $chrome
~~~

The initial run stopped on a duplicate text match during the profile save rerun. Selecting the upgrade link by role resolved it. [Final run](playwright.txt) exited 0 with all 30 combinations passing. The checks covered sidebar order, page overflow, development labels, meters, CTA behavior, the exact PATCH payload, save confirmation and same-session navigation. The 47 PNGs passed dimension checks. Extra captures show lower content or the payment notice. Windows logged connection resets on browser disconnect. No Streamlit page exceptions appeared. Validation processes were stopped after capture.

### Subscription & Billing

| State | Desktop 1280×800 | Tablet 768×1024 | Mobile 375×812 |
| --- | --- | --- | --- |
| loaded | [View](screenshots/billing-loaded-desktop.png) · [bottom](screenshots/billing-loaded-desktop-bottom.png) | [View](screenshots/billing-loaded-tablet.png) | [View](screenshots/billing-loaded-mobile.png) · [bottom](screenshots/billing-loaded-mobile-bottom.png) |
| empty | [View](screenshots/billing-empty-desktop.png) | [View](screenshots/billing-empty-tablet.png) | [View](screenshots/billing-empty-mobile.png) · [bottom](screenshots/billing-empty-mobile-bottom.png) |
| error | [View](screenshots/billing-error-desktop.png) | [View](screenshots/billing-error-tablet.png) | [View](screenshots/billing-error-mobile.png) |
| free-tier | [View](screenshots/billing-free-tier-desktop.png) · [notice](screenshots/billing-free-tier-desktop-notice.png) | [View](screenshots/billing-free-tier-tablet.png) · [notice](screenshots/billing-free-tier-tablet-notice.png) | [View](screenshots/billing-free-tier-mobile.png) · [bottom](screenshots/billing-free-tier-mobile-bottom.png) · [notice](screenshots/billing-free-tier-mobile-notice.png) |
| pro-tier | [View](screenshots/billing-pro-tier-desktop.png) | [View](screenshots/billing-pro-tier-tablet.png) | [View](screenshots/billing-pro-tier-mobile.png) · [bottom](screenshots/billing-pro-tier-mobile-bottom.png) |

### Profile & Settings

| State | Desktop 1280×800 | Tablet 768×1024 | Mobile 375×812 |
| --- | --- | --- | --- |
| loaded | [View](screenshots/profile-loaded-desktop.png) · [bottom](screenshots/profile-loaded-desktop-bottom.png) | [View](screenshots/profile-loaded-tablet.png) · [bottom](screenshots/profile-loaded-tablet-bottom.png) | [View](screenshots/profile-loaded-mobile.png) · [bottom](screenshots/profile-loaded-mobile-bottom.png) |
| empty | [View](screenshots/profile-empty-desktop.png) | [View](screenshots/profile-empty-tablet.png) | [View](screenshots/profile-empty-mobile.png) |
| error | [View](screenshots/profile-error-desktop.png) | [View](screenshots/profile-error-tablet.png) | [View](screenshots/profile-error-mobile.png) |
| free-tier | [View](screenshots/profile-free-tier-desktop.png) · [bottom](screenshots/profile-free-tier-desktop-bottom.png) | [View](screenshots/profile-free-tier-tablet.png) · [bottom](screenshots/profile-free-tier-tablet-bottom.png) | [View](screenshots/profile-free-tier-mobile.png) · [bottom](screenshots/profile-free-tier-mobile-bottom.png) |
| pro-tier | [View](screenshots/profile-pro-tier-desktop.png) · [bottom](screenshots/profile-pro-tier-desktop-bottom.png) | [View](screenshots/profile-pro-tier-tablet.png) · [bottom](screenshots/profile-pro-tier-tablet-bottom.png) | [View](screenshots/profile-pro-tier-mobile.png) · [bottom](screenshots/profile-pro-tier-mobile-bottom.png) |

## Static checks

The installed Ruff executable and mypy module were used. The stale mypy executable shim could not launch, so the requested Python ran the module with the existing tools directory appended to the import path.

~~~powershell
$files = @('streamlit_app/billing.py', 'streamlit_app/billing_fixtures.py', 'streamlit_app/app_pages/subscription_billing.py', 'streamlit_app/main.py', 'tests/unit/streamlit_app/test_billing.py', 'tests/unit/streamlit_app/test_recall.py', 'tests/unit/streamlit_app/test_ui_validation.py', 'streamlit_app/app_pages/profile_settings.py')
$toolsDir = Join-Path $HOME '.pyenv\pyenv-win\versions\3.12.10'
& (Join-Path $toolsDir 'Scripts\ruff.exe') check --no-cache --output-format concise @files
& (Join-Path $toolsDir 'Scripts\ruff.exe') format --check --no-cache @files
$env:PYTHONPATH += ';' + (Join-Path $toolsDir 'Lib\site-packages')
& $py -B -m mypy --cache-dir .tmp36/mypy --follow-imports=silent @files
git diff --check -- streamlit_app tests
~~~

Ruff identified import ordering, compound assertions and formatting during development. After correction, both Ruff checks and mypy passed on all eight Python implementation and test files. The Git whitespace check exited 0.
