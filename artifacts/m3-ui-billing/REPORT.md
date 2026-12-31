# LEARNFLOW-36 · Subscription & Billing and UI integration

Branch `feat/subscription-billing-ui` at base `a0ce0ba`. No commit, branch change or push.

## Delivery

The new page at `/subscription_billing` shows a plan badge, renewal information, feature bullets, usage meters, API call count and payment history. Free users can open the payment integration notice. Pro users see a disabled **Already Pro** button. No payment is initiated.

The page uses existing Stitch card, chip and progress styles and the shared loading, error and empty patterns under ADR-011. Green means below 70%, amber includes 70% and 90%, and red means above 90%. Overages keep the actual percentage while the bar stops at 100%.

## Navigation

Dashboard → Today’s Learning → Knowledge Bank → Memory Vault → Smart Revision → Active Recall Coach → AI Study Coach → Learning History → Memory Analytics → Profile & Settings → Subscription & Billing.

Removed the old `active_recall.py` and `study_plan.py` registrations. The current pages are `active_recall_coach.py` and `study_coach.py`. Dashboard remains the landing page. Home, Notes, Concepts, Ask, Memory coach and System status remain reachable by URL or in-app link with hidden sidebar entries. Profile’s Free upgrade link now opens billing in the same session.

## Validation

| Check | Passed | Failed | Exit |
| --- | ---: | ---: | ---: |
| [Billing tests](../LEARNFLOW-36/pytest-billing.txt) | 25 | 0 | 0 |
| [All UI unit tests](../LEARNFLOW-36/pytest-ui.txt) | 219 | 0 | 0 |

The specified Python 3.12.16 interpreter ran both suites with Streamlit 1.69.0 and pytest 8.4.2 from existing read-only dependency paths. The full suite emitted 60 import metadata deprecation warnings. See the [validation log](../LEARNFLOW-36/README.md) for commands and environment details.

## Screenshots

[Playwright](../LEARNFLOW-36/playwright.txt) passed 30 screen, state and viewport combinations (exit 0). All 47 PNGs in `artifacts/LEARNFLOW-36/screenshots/` passed dimension checks. Additional views cover scrolled content and the Free upgrade notice. The [validation log](../LEARNFLOW-36/README.md) also links the Profile captures.

| State | Desktop 1280×800 | Tablet 768×1024 | Mobile 375×812 |
| --- | --- | --- | --- |
| loaded | [View](../LEARNFLOW-36/screenshots/billing-loaded-desktop.png) · [bottom](../LEARNFLOW-36/screenshots/billing-loaded-desktop-bottom.png) | [View](../LEARNFLOW-36/screenshots/billing-loaded-tablet.png) | [View](../LEARNFLOW-36/screenshots/billing-loaded-mobile.png) · [bottom](../LEARNFLOW-36/screenshots/billing-loaded-mobile-bottom.png) |
| empty | [View](../LEARNFLOW-36/screenshots/billing-empty-desktop.png) | [View](../LEARNFLOW-36/screenshots/billing-empty-tablet.png) | [View](../LEARNFLOW-36/screenshots/billing-empty-mobile.png) · [bottom](../LEARNFLOW-36/screenshots/billing-empty-mobile-bottom.png) |
| error | [View](../LEARNFLOW-36/screenshots/billing-error-desktop.png) | [View](../LEARNFLOW-36/screenshots/billing-error-tablet.png) | [View](../LEARNFLOW-36/screenshots/billing-error-mobile.png) |
| free-tier | [View](../LEARNFLOW-36/screenshots/billing-free-tier-desktop.png) · [notice](../LEARNFLOW-36/screenshots/billing-free-tier-desktop-notice.png) | [View](../LEARNFLOW-36/screenshots/billing-free-tier-tablet.png) · [notice](../LEARNFLOW-36/screenshots/billing-free-tier-tablet-notice.png) | [View](../LEARNFLOW-36/screenshots/billing-free-tier-mobile.png) · [bottom](../LEARNFLOW-36/screenshots/billing-free-tier-mobile-bottom.png) · [notice](../LEARNFLOW-36/screenshots/billing-free-tier-mobile-notice.png) |
| pro-tier | [View](../LEARNFLOW-36/screenshots/billing-pro-tier-desktop.png) | [View](../LEARNFLOW-36/screenshots/billing-pro-tier-tablet.png) | [View](../LEARNFLOW-36/screenshots/billing-pro-tier-mobile.png) · [bottom](../LEARNFLOW-36/screenshots/billing-pro-tier-mobile-bottom.png) |

## Backend findings

Checked the FastAPI OpenAPI paths generated from this worktree and the registered recall handler. The default local service on port 8080 was unavailable. These findings describe this checkout. No deployed service or persistent account was modified.

| Screen | Requested endpoints, relative to `/api/v1` | Evidence and outstanding work |
| --- | --- | --- |
| Subscription & Billing | `GET /users/me`, `GET /billing/subscription`, `GET /billing/usage`, `GET /billing/history` | No matching routes. Implement all four contracts. The real client performs private reads by default. Only explicit `LEARNFLOW_BILLING_DEV_FIXTURES=sample` or `empty` selects demo data. |
| Active Recall Coach | `POST /exercises/free-recall/evaluate` | Registered handler raised HTTP 501. Retained the existing real client and opt-in recall fixtures. Implement the scored response at this path. The separate `/exercises/memory/free-recall/evaluate` route updates review state and has a different contract. |
| Learning History | `GET /sessions/history`, `GET /analytics/streaks`, `GET /analytics/recall-trends` | All three are absent. Implement session pagination, streaks and daily recall rates. Retained the existing client and opt-in history fixtures. |
| Memory Analytics | `GET /analytics/mastery-summary`, `GET /memory/cards/stats` | Neither is registered. The card detail route treats `stats` as a card ID. Add explicit routes, including stats before the parameterized route. The existing client also needs `/memory/cards/weak-concepts` for nonempty results. Retained opt-in analytics fixtures. |
| Profile & Settings | `GET /users/me`, `PATCH /users/me` | Both are absent. The separate `/auth/me` read returns a different schema and its PATCH handler raises 501. The client already sends the four editable fields to `/users/me`. Save was verified against a test double. Real persistence remains unverified until the backend supports this contract. |

HTTP errors, transport failures and invalid responses show retryable errors. No error selects a fixture. The billing client uses usage-specific quotas first, then matching plan limits. Confirm the review quota period with the backend before launch, especially if it supplies only a daily target for a multi-day count.

## Files

| Change | Files |
| --- | --- |
| New billing implementation | `streamlit_app/billing.py`, `streamlit_app/billing_fixtures.py`, `streamlit_app/app_pages/subscription_billing.py` |
| Navigation and profile link | `streamlit_app/main.py`, `streamlit_app/app_pages/profile_settings.py` |
| New coverage | `tests/unit/streamlit_app/test_billing.py` |
| Existing coverage | `tests/unit/streamlit_app/test_recall.py` runs the retired practice page in isolation. `tests/unit/streamlit_app/test_ui_validation.py` checks the current coach schedule. |
| Evidence | `artifacts/LEARNFLOW-36/` contains README, route audit, Playwright harness, run logs and screenshots. `artifacts/m3-ui-billing/REPORT.md` is this report. |
