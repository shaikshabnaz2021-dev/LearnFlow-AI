# M3 Closure — Remaining-Work Specification (fast-track final closure)

Source: learnflow-m3-ollama-final-acceptance-review.zip findings + user-approved closure decisions (Option A embedding standardization). Baseline: develop ebd8fa5; PR #36 head feat/m3-ollama-gemini-provider tip e987e17; preserved backend work on fix/m3-closure-preserve ab027ed. Status: IN EXECUTION.

## Remaining work (only these items; M3 feature scope frozen)
1. Reconcile preserved backend work into the provider branch; renumber the colliding web-source-type alembic revision to 018 behind the 017 embedding-version head (single-head graph).
2. Additive 768-dim embedding storage/index migration (revision 019) for nomic-embed-text, preserving legacy 1536-dim vectors for rollback; guarded re-embedding tooling: disposable-DB validation first, pg_dump backup, inventory, resumable/retryable/rollback-capable, dimension and retrieval validation. Apply only to the authorized local dev database. Fail loudly on unsupported provider configs; never truncate/pad/overwrite/mix vectors.
3. Fix AI-worker generate_notes tenant-scoped source lookup (root cause in job claiming/transactions/user_id ownership/RLS visibility/stage readiness) without weakening tenant isolation; regression tests; verified queued→processing→completed transition.
4. Live AI pipeline acceptance on real Ollama (no mocks): upload→extract→chunk→768-dim embed→notes→concepts→cards→Active Recall→FSRS review→analytics/mastery persistence with per-stage persisted assertions, ownership, lineage, embedding-model identity; due-queue exit for future-scheduled cards.
5. Fresh poison/retry/dead-letter/source-failure/recovery evidence plus idempotency and duplicate-prevention replay.
6. LEARNFLOW-32 live validation across generated cards from ≥2 topics (scoped vs global stats, cross-tenant exclusion, review/mastery persistence); then Done.
7. Codex track: UI/API contract audit, state coverage, fixture-free browser scenario preparation, CI workflow repair, Stitch/Figma promotion evidence + screen-level traceability (promotion itself user-gated). Phase 2 browser validation with screenshots after generated records exist.
8. Orchestrator closeout: merge UI branch into provider branch, full mandatory suite on integrated candidate, refreshed review docs separating CURRENT vs HISTORICAL evidence, Jira updates, PR #36 push (kept open), final package learnflow-m3-closure-final-review.zip with correct unique forward-slash entry names under zip/.

## Explicitly out of scope / not approved
Shared-DB migrations, destructive legacy-embedding removal, PR #36 merge before final acceptance, paid provider usage, production deployment, OD-6/migration-013 operations beyond acknowledged local state, generalized multi-model embedding storage/routing, new screens or features, M4 start.
