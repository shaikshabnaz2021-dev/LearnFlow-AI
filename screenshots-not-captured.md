# Playwright capture limits

On 31 December 2026, Playwright opened http://localhost:8501 in Chrome. Streamlit responded, but it could not find the entrypoint at `/app/streamlit_app/main.py`. The [startup error](validation-screenshots/localhost-script-error.png) prevented page captures on that server.

A separate headless Streamlit 1.69.0 preview ran this worktree’s `streamlit_app/main.py` on http://127.0.0.1:18501. Playwright used fresh pages, with no fixtures, intercepted responses or synthetic learner data. The default API address at 127.0.0.1:8080 refused connections. Port 8000 timed out. The earlier worktree run also recorded a PostgreSQL authentication failure when starting the backend. No service configuration or credentials were changed.

## Captured states

| Screen | Phone | Tablet | Desktop |
| --- | --- | --- | --- |
| Active recall coach | [375 px](validation-screenshots/active-recall-coach-unavailable-375.png) | [768 px](validation-screenshots/active-recall-coach-unavailable-768.png) | [1440 px](validation-screenshots/active-recall-coach-unavailable-1440.png) |
| Learning history | [375 px](validation-screenshots/learning-history-unavailable-375.png) | [768 px](validation-screenshots/learning-history-unavailable-768.png) | [1440 px](validation-screenshots/learning-history-unavailable-1440.png) |
| Memory analytics | [375 px](validation-screenshots/memory-analytics-unavailable-375.png) | [768 px](validation-screenshots/memory-analytics-unavailable-768.png) | [1440 px](validation-screenshots/memory-analytics-unavailable-1440.png) |
| Profile settings | [375 px](validation-screenshots/profile-settings-unavailable-375.png) | [768 px](validation-screenshots/profile-settings-unavailable-768.png) | [1440 px](validation-screenshots/profile-settings-unavailable-1440.png) |
| Subscription billing | [375 px](validation-screenshots/subscription-billing-unavailable-375.png) | [768 px](validation-screenshots/subscription-billing-unavailable-768.png) | [1440 px](validation-screenshots/subscription-billing-unavailable-1440.png) |

All 15 captures show the service-unavailable state. At each size, both the document and main pane had zero excess horizontal scroll width. After a retry on each page at 375 px, one visible alert remained and no Streamlit exception appeared. The preview was stopped and the listener on port 18501 closed.

## Outstanding evidence

Authenticated, populated, empty-account, post-save, evaluation and plan-action states still need a working API and an authenticated session. Unit tests exercise those UI paths separately. They did not supply data to the browser.
