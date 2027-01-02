# Next Steps (priority order)
1. User gate: choose embedding path — (a) guarded re-embedding of dev data to 768-dim with index/dimension migration, or (b) per-model embedding storage strategy; then implement behind approval.
2. Backend: fix AI-worker tenant-scoped source lookup (generate_notes dead_letter root cause); add regression test.
3. Resume the live chain on generated records through notes/concepts/cards/ActiveRecall/FSRS/analytics with per-stage assertions (replaces the user-skip).
4. Execute the fresh poison/dead-letter rerun with a new authenticated upload; capture retries, terminal dead_letter, source failed, recovery job, idempotency.
5. Re-verify LEARNFLOW-32 scoped vs global stats on live generated data; then move the ticket to Done.
6. Refresh integrated browser validation against the live stack; keep screenshots current.
7. On green: request PR #36 merge approval, OD-6 acknowledgement, Figma promotion decision; update matrix/report; repackage; close LEARNFLOW-17/M3.
