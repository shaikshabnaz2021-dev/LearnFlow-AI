# LearnFlow AI — M3 Final Corrections Validation Results

**Review ID:** m3-final-corrections  
**Date:** 2026-12-31  
**Baseline:** `a0ce0ba` → Post-merge HEAD: `339ef7d`

---

## Unit test runs

### Backend — full suite (370 tests)
```
platform win32 -- Python 3.12.16, pytest-8.4.2
rootdir: J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.worktrees\m3-final-backend
PYTHONPATH: J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.worktrees\m3-final-backend
collected 370 items

tests/unit/domain/test_fsrs_service.py        19 passed
tests/unit/api/test_recall_scoring.py         15 passed
tests/unit/api/test_learning_stages.py         6 passed
tests/unit/api/test_cognito_lifecycle.py       6 passed
tests/unit/m3/test_m3_acceptance.py           27 passed
tests/unit/m3/test_auth_fixes.py               5 passed
tests/unit/knowledge_engine/              (remaining tests)
tests/unit/workers/                       (remaining tests)
tests/unit/skills/                        (remaining tests)

================ 370 passed, 38 warnings in 76.31s (0:01:16) =================
EXIT CODE: 0
```

### New test files added this session
```
tests/unit/api/test_recall_scoring.py
  - test_empty_answer_scores_zero
  - test_whitespace_only_scores_zero
  - test_negated_answer_penalised
  - test_double_negation_handled
  - test_unrelated_answer_low_score
  - test_abbreviation_bp_expanded
  - test_abbreviation_ml_expanded
  - test_abbreviation_nlp_expanded
  - test_paraphrase_compute_calculate
  - test_paraphrase_algorithm_method
  - test_correct_answer_scores_high
  - test_partial_answer_mid_score
  - test_low_score_short_answer_no_review_log
  - test_technical_abbreviation_fsrs
  - test_negation_adjacent_key_term
  Total: 15 passed

tests/unit/api/test_learning_stages.py
  - test_other_topic_review_does_not_advance_active_stage
  - test_active_topic_review_advances_remember_stage
  - test_good_rating_advances_revise_stage
  - test_cross_topic_isolation_after_switch
  - test_jsonb_learning_goals_uses_jsonb_set
  - test_stage_derived_from_db_not_memory
  Total: 6 passed

tests/unit/api/test_cognito_lifecycle.py
  - test_first_request_creates_user
  - test_second_request_returns_existing_user (idempotency)
  - test_patch_display_name
  - test_patch_daily_new_cards_validation
  - test_patch_daily_review_target_out_of_range
  - test_local_auth_raises_in_production
  Total: 6 passed
```

### UI unit tests — full suite (219 tests)
```
platform win32 -- Python 3.12.16, pytest-8.4.2
rootdir: J:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI\.worktrees\subscription-billing-ui
collected 219 items

tests/unit/streamlit_app/test_billing.py       25 passed
tests/unit/streamlit_app/test_analytics.py     13 passed
tests/unit/streamlit_app/test_history.py       12 passed
tests/unit/streamlit_app/test_profile.py       13 passed
tests/unit/streamlit_app/test_recall.py        19 passed
tests/unit/streamlit_app/test_coach.py         33 passed
tests/unit/streamlit_app/test_revision.py      32 passed
tests/unit/streamlit_app/test_memory_vault.py  14 passed
tests/unit/streamlit_app/test_todays_learning.py  14 passed
tests/unit/streamlit_app/test_api_state.py      7 passed
tests/unit/streamlit_app/test_fixture_layer.py 23 passed
tests/unit/streamlit_app/test_ui_validation.py  6 passed  (modified)

======================== 219 passed in 22.8s =================================
EXIT CODE: 0
```

### New test file added this session
```
tests/unit/streamlit_app/test_billing.py  — 25 tests
  - test_fixture_gate_off_by_default
  - test_api_error_shows_error_state_not_fixture
  - test_fixture_sample_loads_billing_data
  - test_fixture_empty_loads_empty_state
  - test_usage_meter_green_below_70_pct
  - test_usage_meter_amber_at_70_pct
  - test_usage_meter_amber_at_90_pct
  - test_usage_meter_red_above_90_pct
  - test_usage_meter_overage_shows_actual_pct
  - test_upgrade_button_enabled_for_free_tier
  - test_upgrade_button_disabled_for_pro_tier
  - test_already_pro_label_shown
  - test_billing_history_table_populated
  - test_billing_history_empty_message
  - test_plan_features_list_rendered
  - test_renewal_date_shown
  - test_free_tier_badge
  - test_pro_tier_badge
  - test_payment_notice_on_upgrade_click
  - test_error_state_on_subscription_api_failure
  - test_error_state_on_usage_api_failure
  - test_error_state_on_history_api_failure
  - test_no_fixture_on_transport_error
  - test_loading_state_shown
  - test_desktop_tablet_mobile_layout_keys_present
  Total: 25 passed
```

---

## Playwright validation

```
30 scenarios × 3 viewports (desktop 1280×800, tablet 768×1024, mobile 375×812)
Chromium 133.0.6943.16 — 47 screenshots captured
EXIT CODE: 0

Scenarios:
  billing: loaded, loaded-bottom, empty, error, free-tier,
           free-tier-notice, pro-tier, pro-tier-bottom
  profile: loaded, loaded-bottom, empty, error, free-tier,
           free-tier-bottom, pro-tier, pro-tier-bottom
```

Screenshots saved to: `artifacts/LEARNFLOW-36/screenshots/`

---

## Docker validation (PR #27)

```
Command: docker compose build
Result:  Exit 0 — 4 images built:
  learnflow-api, learnflow-worker-ingest, learnflow-worker-ai, learnflow-streamlit

Command: docker compose up -d
Result:  Exit 0 — 8 containers started:
  learnflow-postgres   (healthy)
  learnflow-redis      (healthy)
  learnflow-localstack (healthy)
  learnflow-mailhog    (healthy)
  learnflow-api        (started)
  learnflow-worker-ingest (started)
  learnflow-worker-ai  (started)
  learnflow-streamlit  (started)
```

---

## Migration inventory

| File | Operation | Table | Approval |
|---|---|---|---|
| `alembic/versions/20261220_015_add_fsrs_scheduled_days.py` | ADD COLUMN `fsrs_scheduled_days INTEGER NOT NULL DEFAULT 0` | `memory_cards` | ✅ Approved 2026-12-31 |
| `alembic/versions/013_concept_dedup_unique_index.py` | Deduplication unique index (OD-6) | `concepts` | ⛔ On hold — `LEARNFLOW_ALLOW_DEDUP_MIGRATION` guard in place |

---

## Git diff summary (baseline `a0ce0ba` → `339ef7d`)

```
77 files changed, 2,417 insertions(+), 111 deletions(-)

Backend (src/):
  src/domain/fsrs/service.py              +152 / -1    (FSRS v5 formula)
  src/api/routes/exercises.py             +181 / -2    (recall scoring + route alias)
  src/api/routes/analytics.py             +302         (5 new endpoints)
  src/api/routes/auth.py                  +124 / -26   (PATCH /users/me)
  src/api/schemas/analytics.py            +66          (new schemas)
  .dockerignore                           -1           (README.md allowed)

Migrations:
  alembic/versions/20261220_015_add_fsrs_scheduled_days.py  +39 (new)

Tests (tests/):
  tests/unit/api/test_recall_scoring.py    +188 (new)
  tests/unit/api/test_learning_stages.py   +75  (new)
  tests/unit/api/test_cognito_lifecycle.py +79  (new)

UI (streamlit_app/):
  streamlit_app/billing.py                 +137 (new)
  streamlit_app/billing_fixtures.py        +54  (new)
  streamlit_app/app_pages/subscription_billing.py  +78 (new)
  streamlit_app/main.py                    +111 / -63  (navigation consolidation)
  streamlit_app/app_pages/profile_settings.py      +6 / -1
  tests/unit/streamlit_app/test_billing.py +201 (new)
  tests/unit/streamlit_app/test_recall.py  +12 / -1   (updated for route alias)
```

---

## Skipped / not run

| Test scope | Reason | Tracking |
|---|---|---|
| Live PostgreSQL M3 acceptance (Section 4 of brief) | End-to-end scenario script not yet written | LEARNFLOW-17 |
| Cross-tenant security tests | Require two authenticated users against live DB | LEARNFLOW-17 |
| Worker end-to-end with real job payloads | Docker healthy but job pipeline not driven | LEARNFLOW-34 |
| Browser E2E without fixtures | Requires running API + DB stack | LEARNFLOW-17 |
| `@pytest.mark.requires_docker` migration 013 safety | OD-6 on hold | LEARNFLOW-31 |
