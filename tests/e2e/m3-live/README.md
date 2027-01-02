# LEARNFLOW-17 · Phase 2 live checks

Run from the repository root **after** the integrated local stack publishes generated content. Use an existing local learner whose study data is cleared for evidence. The runner signs in through both the real UI and the API. It reads records, opens details, flips a card and filters history. It never signs up, seeds data, changes notes, submits answers or rates reviews.

Use a Node installation with `playwright-core` and its matching Chromium browser. For an isolated install in PowerShell use the following commands.

```powershell
npm.cmd install --prefix .agents/tasks/m3-closure-ui/browser --no-save playwright-core
$env:PLAYWRIGHT_CORE = (Resolve-Path .agents/tasks/m3-closure-ui/browser/node_modules/playwright-core).Path
node "$env:PLAYWRIGHT_CORE/cli.js" install chromium
```

Set `M3_EMAIL` and `M3_PASSWORD` privately in the process environment. Leave all fixture flags off in both Streamlit and the test shell. The runner rejects fixture modes in its environment and checks the UI for fixture banners. Point `M3_UI_URL` and `M3_API_URL` at the same local stack (defaults `http://127.0.0.1:8501/` and `http://127.0.0.1:8080/api/v1/`). Set `M3_CHROMIUM` for an existing browser executable if needed.

- Set `M3_SOURCE_ID` to a ready source on the first Knowledge Bank page with a current note and linked concepts. It defaults to the newest ready source on that page.
- The learner needs an active topic, enabled recommendations, generated cards including one due card, and at least one recorded review. A day without scheduled activities is valid. Missing prerequisites fail the affected scenario.
- Run `node tests/e2e/m3-live/run.cjs` for all eight scenarios, or append one or more file stems such as `notes-concepts smart-revision`. Keep the stack stable during the run. The runner reuses a login and resizes the same page to limit API traffic.
- Expect 30 PNGs for ten views. Notes and Concepts use the Knowledge Bank detail path, then full notes. Analytics and History use separate navigation entries. Desktop starts at 1440×960, tablet at 768×1024 and mobile at 375×812. Height grows to include Streamlit's internal scroll panel.
- Output defaults to the ignored `.agents/tasks/m3-closure-ui/screenshots/` or set `M3_CAPTURE_DIR`. The runner masks account labels. Review every image for personal information, clipping, stale content and correctness before committing evidence in Phase 2. A partial directory is not a pass.
