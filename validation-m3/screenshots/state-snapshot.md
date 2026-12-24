# Today's Learning state snapshot

Captured on 25 December 2026, India time. Playwright Core 1.66.1 drove headless Chromium 133.0.6943.16 against Streamlit 1.68.0 at /todays_learning. Desktop began at 1440 × 1000, tablet at 820 × 1024 and mobile at 390 × 844. The loading screenshot uses the original desktop height. For the other captures, the test checked that main content fit each width, then extended only the viewport height to expose Streamlit's internal scrolling region. These are browser PNGs.

- **Sample** uses LEARNFLOW_TODAY_DEV_FIXTURES=sample. Neural networks has two completed activities out of five, Remember is current, and 12 cards are due across all topics. These are synthetic values. The banner identifies development data.
- **Empty** uses LEARNFLOW_TODAY_DEV_FIXTURES=empty. There are no sources, topic, activities or due cards. Static method guidance remains available. The Knowledge Bank link offers a next step.
- **Error** runs with fixtures off. A local HTTP responder returns 503 problem JSON for active topic and due reviews. Both failures are visible. Dependent content is unavailable, static guidance stays visible, and the page offers Refresh. No learner credentials or sample records were served.
- **Complete** follows a real browser sequence in sample mode. Start Remember, complete it, start Revise, switch to Linear regression, return to Neural networks, resume and complete Revise, then start and finish Apply. Progress reaches 5 of 5. The simulated review total is independent of activity completion.

- **Loading** holds the active topic request open while the app renders its skeleton.
- **In progress** shows Remember after starting a sample session, before marking the activity complete.

| PNG | Captured pixels |
|---|---|
| [complete-desktop.png](complete-desktop.png) | 1440 × 1276 |
| [empty-desktop.png](empty-desktop.png) | 1440 × 1117 |
| [empty-mobile.png](empty-mobile.png) | 390 × 1609 |
| [empty-tablet.png](empty-tablet.png) | 820 × 1508 |
| [error-desktop.png](error-desktop.png) | 1440 × 1104 |
| [error-mobile.png](error-mobile.png) | 390 × 1563 |
| [error-tablet.png](error-tablet.png) | 820 × 1439 |
| [in-progress-desktop.png](in-progress-desktop.png) | 1440 × 1342 |
| [loading-desktop.png](loading-desktop.png) | 1440 × 1000 |
| [sample-desktop.png](sample-desktop.png) | 1440 × 1342 |
| [sample-mobile.png](sample-mobile.png) | 390 × 2188 |
| [sample-tablet.png](sample-tablet.png) | 820 × 2087 |

The [Playwright run log](../playwright-current.txt) records viewport checks, interactions and isolation. The test asserts no HTTP calls to its API responder during sample or empty runs.
