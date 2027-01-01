# M3 Track C | Live UI validation

**9 Playwright checks passed, 0 failed.** The final run on 31 December 2026 captured 24 unique screenshots at 1440, 768 and 375 CSS pixels. The separate verification script passed all three checks. One backend queue discrepancy remains open.

## Evidence

[Playwright output](playwright.log) covers the final run from 15:14:22 through 15:16:09 UTC. [API requests](requests.log) lists timestamps, methods, paths, status codes and trace IDs for that interval. [Database checks](persistence.log) confirm the profile, imports, card state and review rows for the final learner through read-only queries. [Image manifest](verification.log) includes dimensions and SHA-256 values.

| Screen | Live observation | 1440 | 768 | 375 |
| --- | --- | --- | --- | --- |
| Today's Learning | Active PostgreSQL topic, two scheduled activities and five due cards | [Desktop](screenshots/todays-learning-desktop.png) | [Tablet](screenshots/todays-learning-tablet.png) | [Mobile](screenshots/todays-learning-mobile.png) |
| Knowledge Bank | Two imported Markdown documents with source metadata | [Desktop](screenshots/knowledge-bank-desktop.png) | [Tablet](screenshots/knowledge-bank-tablet.png) | [Mobile](screenshots/knowledge-bank-mobile.png) |
| Memory Vault | Five cards from two sources | [Desktop](screenshots/memory-vault-desktop.png) | [Tablet](screenshots/memory-vault-tablet.png) | [Mobile](screenshots/memory-vault-mobile.png) |
| Smart Revision | Five due cards and a revealed answer | [Desktop](screenshots/smart-revision-desktop.png) | [Tablet](screenshots/smart-revision-tablet.png) | [Mobile](screenshots/smart-revision-mobile.png) |
| Active Recall | Two browser submissions scored 100% each. Capture shows the first result | [Desktop](screenshots/active-recall-desktop.png) | [Tablet](screenshots/active-recall-tablet.png) | [Mobile](screenshots/active-recall-mobile.png) |
| History | Two session rows, one review per topic | [Desktop](screenshots/history-desktop.png) | [Tablet](screenshots/history-tablet.png) | [Mobile](screenshots/history-mobile.png) |
| Analytics | Five cards, three new and two in review. Two topic rows | [Desktop](screenshots/analytics-desktop.png) | [Tablet](screenshots/analytics-tablet.png) | [Mobile](screenshots/analytics-mobile.png) |
| Profile | After save, hard reload and sign-in, both the form and GET /auth/me showed Database Reader and 245 minutes, changed from LearnFlow Reader and 300 | [Desktop](screenshots/profile-desktop.png) | [Tablet](screenshots/profile-tablet.png) | [Mobile](screenshots/profile-mobile.png) |

The ninth check covers browser login, authenticated dashboard rendering and a single Smart Revision link. Playwright navigated via the sidebar, then resized the same live tab for each capture. Heights expand to show the page. No screenshot editing, intercepted responses, direct database writes or development data switches were used.

## Environment and commands

The existing API on port 8000 timed out twice. Its startup log showed the same broken profile handler as the worktree. [Setup commands and diagnostics](setup.log) show the Compose invocations using this repository's docker-compose.yml and [local override](compose.yml). They ran the mounted worktree on loopback ports 18003 and 18503 with the existing healthy PostgreSQL, Redis and LocalStack services. The shared containers were left running. Only m3-c-api and m3-c-ui were stopped after validation.

[Runtime checks](environment.log) show the Streamlit version, API readiness, mounts, migration revision and empty fixture environment lists on the host and in both containers. The repository's local authentication provider issued real bearer tokens for a newly registered learner. Credentials were generated in memory. The runner uploaded docs/spec/06-PAGINATION-FILTERING.md and docs/spec/06-RLS-DESIGN.md, started topics and created a plan, activities and manually authored study cards through HTTP. Development runs also created isolated learner records in the local database.

To repeat from the worktree root with the same stopped containers and local dependencies available:

```powershell
$e = '.agents/tasks/m3-final-unblock-ui'
docker start m3-c-api m3-c-ui
curl.exe -fsS --retry 15 --retry-connrefused --retry-delay 1 http://127.0.0.1:18003/ready
$env:NODE_PATH = "$PWD/.cache/node_modules"
node "$e/live.cjs"
```

The [runner](live.cjs) uses Playwright Core 1.66.0 with installed Chrome because the preinstalled Playwright package and Chromium shell failed to load. The final Node process exited 0. It waits for the next auth quota window before the reload and signs in again because a hard reload clears Streamlit session state. The profile values are also checked independently via API and SQL.

The request log was extracted with `docker logs --since 2026-12-31T15:14:22.525Z --until 2026-12-31T15:16:09.185Z m3-c-api`, selecting only completed request records. Update the log and time bounds when repeating. `py -3 .agents/tasks/m3-final-unblock-ui/verify.py` exited 0. There were 74 HTTP 200s, 11 HTTP 201s and two supported route probes returning 404. The existing adapters immediately fetched /memory/cards/due and /analytics/sessions/history successfully after /active-recall/question and /learning/history returned 404. No 401, 429 or 5xx occurred in the final run.

## Changes and checks

The requested cherry-pick completed as f4faf7e on 538ab8a, including the five previously staged m3-ui-integration files. Their historical results are excluded from this run. No later commit or push was made.

- streamlit_app/main.py keeps all routes, places Smart Revision once between Memory Vault and the hidden Memory coach, uses the requested exemption set and preserves the Dashboard title guard. Successful session verification lasts up to 15 seconds in the same tab, scoped to the API base and token digest. This prevents repeated reruns exhausting the auth budget. Each protected API operation still sends its bearer token.
- streamlit_app/api.py clears the verification on a 401. No learner responses are shared.
- src/api/routes/auth.py removes invalid merge fragments and applies nested preferences and row-level security in the same transaction.
- src/api/routes/memory.py and plans.py pass the authenticated user into service dependencies. Plan creation serializes availability to JSON.
- src/api/routes/analytics.py makes timedelta available to the live recall trend endpoint.

[Final static checks](static.log) passed for all six files. Ruff ignored EXE002 because Docker exposed the Windows bind mount as executable while Git records 100644. [Earlier diagnostics](static-before-cleanup.log) show the initial lint, formatting and type failures. Development probes also exposed HTTP 500 on card and plan creation and HTTP 429 during the post-answer rerun. A preliminary run stopped before browser login when the API returned a future review first. The final run created the reviews in the browser and tracked the inconsistency separately.

## Open issues and coverage limits

- After both reviews, GET /memory/cards/due reported total_due 3 but returned five items. The two reviewed cards were scheduled for 4 January 2027. The repository query includes review and learning statuses regardless of due time. Scheduling was left to the backend track. The successful recall check covers grading and the counter only.
- Both real imports remained queued. Ingest and AI workers, generated notes and concept mastery were not exercised. Manual cards have no concept assessment. One day of reviews gives a single trend point, so the line charts have no visible segment. The history rows, analytics counters, state chart and topic rows are populated.
- The sidebar sign-out button has low contrast on desktop. No visual redesign was made.
- AWS Cognito, the full pytest suite and existing development-data or simulated onboarding browser scripts were not run. The authenticated Playwright runner here uses the live API only.
