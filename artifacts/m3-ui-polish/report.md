# M3-T4-UI-POLISH · LOW-U13

Branch `codex/m3-ui-polish` · baseline `ebd8fa5ec53a1f6f106cbd3b89b6883f79c194d1` · uncommitted

## Change and desktop evidence

Only `streamlit_app/components/sidebar.py` changed in the app. The global sidebar rule forces near-white text on all descendants. Sign out used a light secondary button at rest. Its new widget key scopes `var(--lf-primary-container)` to the button outside hover and active states. No new tokens, layout changes, or navigation edits. Study New Topic already uses the dark primary background and was left unchanged.

[Desktop sidebar screenshot](screenshots/desktop-sidebar.png) · `artifacts/m3-ui-polish/screenshots/desktop-sidebar.png`. The report and PNG are the only evidence files.

Chromium 133 rendered the real Streamlit entrypoint at 1440 × 1200 CSS pixels. A loopback fixture supplied synthetic login and empty dashboard responses. External HTTPS resources were blocked. The screenshot is a 300 × 1200 sidebar capture. Clicking Sign out returned to the login screen.

| Control at rest | Computed background before → after | Text contrast before → after | Size before and after |
| --- | --- | --- | --- |
| Sign out | #FBFCFD → #1E3A8A | 1.02:1 → 8.71:1 | 260 × 40 px |
| Study New Topic | #00236F unchanged | 11.75:1 unchanged | 260 × 40 px |

Both controls retained their original positions. Ratios use sRGB relative luminance after compositing the computed 90% white label over the background. Focus used the same navy fill. Hover and pressed retained their original translucent fills over the navy sidebar.

## Page registration

All 17 entries in `streamlit_app/main.py` have unique URL paths and existing page files. Dashboard is the default. Hidden entries remain reachable by route. Ask is the Q&A page.

| Page | Configured URL path | Sidebar |
| --- | --- | --- |
| Dashboard | `dashboard` | visible |
| Today's Learning | `todays_learning` | visible |
| Knowledge Bank | `knowledge_bank` | visible |
| Memory Vault | `memory_vault` | visible |
| Smart Revision | `smart_revision` | visible |
| Memory coach | `memory_coach` | hidden |
| Active Recall Coach | `active_recall_coach` | visible |
| AI Study Coach | `study_coach` | visible |
| Learning History | `learning_history` | visible |
| Memory Analytics | `memory_analytics` | visible |
| Profile & Settings | `profile_settings` | visible |
| Subscription & Billing | `subscription_billing` | visible |
| Home | `home` | hidden |
| Notes | `notes` | hidden |
| Concepts | `concepts` | hidden |
| Ask | `qa` | hidden |
| System status | `system_status` | hidden |

## Validation

Commands ran from `J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.worktrees\m3-ui-polish`. The worktree has no usable virtualenv. The two pytest runs collected 238 tests each and produced the same 65 failing test IDs. For the baseline run I temporarily restored the original sidebar, verified it against HEAD, then restored the fix byte for byte.

| Command | Exit | Result |
| --- | ---: | --- |
| `git status --short --branch` | 0 | Correct branch. Initially clean. Git warned that the global ignore file was inaccessible. |
| `git rev-parse HEAD` | 0 | Matched the requested baseline. |
| `J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.venv\Scripts\python.exe -m pytest tests/unit/streamlit_app` | 1 | Patched tree · 173 passed, 65 failed, 64 warnings in 36.48s. |
| `git diff --exit-code -- streamlit_app/components/sidebar.py` | 0 | Baseline sidebar matched HEAD before the comparison run. |
| `J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.venv\Scripts\python.exe -m pytest tests/unit/streamlit_app` | 1 | Baseline · 173 passed, 65 failed, 64 warnings in 29.39s. |
| `J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.venv\Scripts\python.exe -m mypy streamlit_app/components/sidebar.py` | 1 | Module absent from the shared environment. |
| `J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.venv\Scripts\python.exe -m ruff check streamlit_app/components/sidebar.py` | 1 | Module absent from the shared environment. |
| `J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.venv\Scripts\python.exe -m ruff format --check streamlit_app/components/sidebar.py` | 1 | Module absent from the shared environment. |
| `C:/Users/admin/.pyenv/pyenv-win/versions/3.12.10/Scripts/ruff.exe check streamlit_app/components/sidebar.py` | 0 | All checks passed. |
| `C:/Users/admin/.pyenv/pyenv-win/versions/3.12.10/Scripts/ruff.exe format --check streamlit_app/components/sidebar.py` | 0 | Already formatted. |
| `J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.venv\Scripts\python.exe -c "import sys, runpy; sys.path.append('C:/Users/admin/.pyenv/pyenv-win/versions/3.12.10/Lib/site-packages'); runpy.run_module('mypy',run_name='__main__')" streamlit_app/components/sidebar.py` | 0 | No issues in 1 source file. Used the installed mypy package with the project Python. |
| `git diff --exit-code -- streamlit_app/main.py` | 0 | Registration file unchanged. |
| `git diff --check` | 0 | No whitespace errors. |
| `node artifacts/m3-ui-polish/sidebar-check.cjs J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.venv\Scripts\python.exe C:/Users/admin/AppData/Local/ms-playwright/chromium-1155/chrome-win/chrome.exe` | 0 | Before change. Measured both controls and tested sign-out. |
| `node artifacts/m3-ui-polish/sidebar-check.cjs J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.venv\Scripts\python.exe C:/Users/admin/AppData/Local/ms-playwright/chromium-1155/chrome-win/chrome.exe artifacts/m3-ui-polish/screenshots/desktop-sidebar.png` | 0 | After change. Captured the sidebar and checked focus, hover, press and sign-out. |

The temporary Node probe drove Playwright’s cached Chromium over the Chrome DevTools Protocol. Python Playwright was unavailable (import exited 1). Two earlier browser probes timed out with no normal exit code. The newer headless shell failed to load ICU data and the older build had GPU process failures in multiprocess mode. The successful runs used single-process headless Chromium. The temporary probe and browser profiles were removed.

### Registration and test diagnostics

Both Python checks below exited 0. The first verified registration. The second reproduced the unauthenticated screen reached by an analytics test.

```powershell
$python = 'J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.venv\Scripts\python.exe'
$code = @'
import ast, pathlib
base = pathlib.Path('streamlit_app')
tree = ast.parse((base / 'main.py').read_text(encoding='utf-8'))
nav, = [x for x in ast.walk(tree) if isinstance(x, ast.Call) and ast.unparse(x.func) == 'st.navigation']
routes = []
for p in nav.args[0].elts:
    assert ast.unparse(p.func) == 'st.Page'
    opts = {k.arg: ast.literal_eval(k.value) for k in p.keywords}
    assert (base / p.args[0].value).is_file()
    routes.append(opts['url_path'])
    print(opts['title'], opts['url_path'], opts.get('visibility','visible'))
assert len(routes) == len(set(routes)) == 17
assert set('dashboard todays_learning knowledge_bank memory_vault notes concepts qa smart_revision memory_analytics learning_history profile_settings'.split()) <= set(routes)
'@
& $python -c $code
$code = @'
from streamlit.testing.v1 import AppTest
app = AppTest.from_file('streamlit_app/main.py', default_timeout=30)
app.switch_page('app_pages/memory_analytics.py').run()
print([t.value for t in app.title], [b.label for b in app.button], len(app.metric), len(app.exception))
'@
& $python -c $code
```

## Unresolved concerns

- The frontend suite remains red on the baseline and patch. The sample analytics check showed “Welcome to LearnFlow AI”, Sign in and Create account, zero metrics and no app exception. This explains the sampled missing metrics. The other failures were not individually diagnosed. Tests and authentication were left unchanged.
- The screenshot verifies desktop rendering and sign-out with a local API fixture. Live backend authentication was not tested.
- The sandbox denied writes to `.agents/tasks/m3-ui-polish` and the approval request failed before a shell command ran. The report and screenshot are under `artifacts/m3-ui-polish` in the same worktree.
