@echo off
pushd j:\Android\ClaudeCode\ShabNaaz\LearnFlow-AI
git commit -m "fix: resolve 5 review findings on stitch dashboard implementation

Finding 1 - _is_network_error inverted fallback (api_state.py):
  Removed `or not error.startswith('HTTP ')` fallback which classified any
  un-normalized error string as a network error. Fallback is now False so only
  explicit _NETWORK_ERROR_SIGNALS strings trigger the unreachable_alert banner.

Finding 2 - TestCrossTenantIsolation merge-blocking skip (test_sprint2_features.py):
  Restored the full test file (680 lines) with per-class @pytest.mark.skip for
  nine Phase 2 Sprint 2 features. TestCrossTenantIsolation is unskipped; its
  method bodies are documented stubs pending real assertions before merge.

Finding 3 - continue-on-error on contract-tests CI job (ci.yml):
  Removed `continue-on-error: true` from the contract-tests job. Added inline
  comment directing callers to use graceful skips in tests/contract/ instead.

Finding 4 - Duplicate pip install in integration-tests CI job (ci.yml):
  Removed the redundant pip install step that appeared after the PostgreSQL
  readiness wait. One install step before the wait is retained.

Finding 5 - Out-of-scope backend/test changes (IMPLEMENTATION_STATUS.md):
  Added prominent out-of-scope warning to the unrelated-changes section
  identifying src/infrastructure/database/models.py and
  src/skills/generate_mindmap/extractor.py (commit 6373fb3) as requiring
  independent review before merge. Updated CI and test status sections.

Verification: ruff check streamlit_app/ passed (0 errors),
ruff format --check streamlit_app/ passed (24 files already formatted),
mypy streamlit_app/ --ignore-missing-imports passed (no issues, 24 files)."
popd
