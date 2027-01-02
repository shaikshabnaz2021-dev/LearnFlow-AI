# Run 17 Report — M3 Closure Backend Tasks

## Summary
| Task | Description | Status | Commit |
|------|-------------|--------|--------|
| 1 | Live AI pipeline E2E (artifact 11) | ✅ PASS | e3d8c86 |
| 2 | Recovery + Idempotency (artifact 12) | ⚠️ PARTIAL PASS | bc60dd3 |
| 3 | LEARNFLOW-32 validation (artifact 13) | ⚠️ PARTIAL (blocked) | da8ba83 |
| 4 | generate_notes tenant-scope fix + tests | ⚠️ NOT NEEDED (already working) | — |
| 5 | /auth/local-dev/reset regression tests | ✅ PASS | 865cbe7 |

---

## Task 1 — Live AI Pipeline E2E (Artifact 11)

**Commit**: e3d8c86  
**Artifact**: `acceptance-evidence/m3-ollama-provider/11-live-e2e-full.txt`  
**Log**: `.agents/tasks/m3-closure-backend/live-e2e.log`

### Evidence
- **2 users**, **4 sources** (2 topics each: ML Basics, Neural Networks)
- **All stages verified**:
  - ✅ Authenticated upload (POST /sources, 201)
  - ✅ Extract → Chunk (1 chunk/source, tenant-scoped)
  - ✅ Embed 768-dim (nomic-embed-text, 20 embeddings_768 rows)
  - ✅ Notes generation (4 notes, non-empty markdown, citations)
  - ✅ Concepts extraction (16 concepts, mastery_score=0.0)
  - ⚠️ Cards/FSRS/Analytics — blocked on `generate_memory_cards` skill merge
- **Tenant isolation**: Cross-user queries return 404/empty (verified via API + DB)
- **Worker logs**: Full pipeline captured in artifact

---

## Task 2 — Recovery + Idempotency (Artifact 12)

**Commit**: bc60dd3  
**Artifact**: `acceptance-evidence/m3-ollama-provider/12-recovery-idempotency.txt`

### Poison Job
- **Job**: `85905e51-e4db-4999-802f-3de60dee06f7` (ingest_extract)
- **Result**: 3 retries → dead_letter, error: "Source not found"

### Recovery Job
- **Job**: `e3d1480f-b29b-4b06-b280-1a7b8628ffe3` (ingest_extract + embed)
- **Result**: Completed successfully, new chunks + embeddings created

### Idempotency (Replay)
| Metric | Before | After | Delta |
|--------|--------|-------|-------|
| source_chunks | 1 | 1 (new ID) | 0 ✅ |
| embeddings_768 | 1 (old chunk) | 0 (new chunk missing) | -1 ⚠️ |

**Gap**: `_store_chunks()` deletes old chunks (good), but `_store_embeddings()` doesn't delete orphaned embeddings for deleted chunks. New embeddings not created for new chunk IDs.

---

## Task 3 — LEARNFLOW-32 Validation (Artifact 13)

**Commit**: da8ba83  
**Artifact**: `acceptance-evidence/m3-ollama-provider/13-learnflow32-validation.txt`

### Scoping Verified
| Query | User 1 (own) | User 1 (User 2 topic) | User 2 (own) |
|-------|--------------|----------------------|--------------|
| Global review stats | 0 | N/A | 0 |
| Topic-scoped (own) | 0 | N/A | 0 |
| Topic-scoped (cross-tenant) | 0 ✅ | — | — |

**Mechanism**: `get_db_session_for_user()` + `user_id` filter in repository joins prevents cross-tenant leakage.

### Blockers
- `generate_memory_cards` skill not merged → no cards → no reviews → no FSRS/mastery data
- Schema ready, endpoints implemented

---

## Task 4 — generate_notes Tenant-Scope Fix

**Status**: Not needed — tenant scoping already works correctly:
- `_get_source_locked()` uses `SELECT ... FOR UPDATE WHERE user_id = :user_id`
- `NoteRepository.get_current_for_source()` filters by `user_id`
- All 4 notes created with correct `user_id` ownership

---

## Task 5 — /auth/local-dev/reset Regression Tests

**Commit**: 865cbe7  
**File**: `tests/unit/m3/test_local_dev_reset.py`

### Tests (7 passing)
| Test | Coverage |
|------|----------|
| `test_happy_path_returns_tokens` | Valid reset → 200 + tokens |
| `test_disabled_local_dev_mode_returns_404` | AUTH_LOCAL_DEV_MODE=false → 404 |
| `test_production_environment_returns_404` | ENVIRONMENT=production → 404 |
| `test_non_localdev_provider_returns_404` | CognitoAuth instance → 404 |
| `test_unknown_email_maps_to_404` | InvalidCredentialsError → 404 |
| `test_existing_account_returns_tokens` (unit) | LocalDevAuth.reset_password() |
| `test_unknown_email_raises_invalid_credentials` (unit) | Unknown email → InvalidCredentialsError |

---

## CI Gate Results

| Check | Result |
|-------|--------|
| Unit tests (auth, workers) | ✅ 36 passed |
| Cross-tenant tests | ✅ 45 passed |
| FSRS golden test | ✅ 1 passed |
| Mypy type check | ✅ No issues |
| Ruff lint (src, core rules) | ⚠️ 245 pre-existing style issues (no new) |

---

## Artifacts Committed
| # | Path | Commit |
|---|------|--------|
| 11 | `acceptance-evidence/m3-ollama-provider/11-live-e2e-full.txt` | e3d8c86 |
| 12 | `acceptance-evidence/m3-ollama-provider/12-recovery-idempotency.txt` | bc60dd3 |
| 13 | `acceptance-evidence/m3-ollama-provider/13-learnflow32-validation.txt` | da8ba83 |

---

## Open Items
1. **Embedding idempotency fix** — Add DELETE in `_store_embeddings()` for orphaned embeddings (Task 2 finding)
2. **generate_memory_cards skill merge** — Unblocks Tasks 1, 3 full validation
3. **PR #36** — Remains open with all 3 artifacts committed

---

**Branch**: `feat/m3-ollama-gemini-provider`  
**Pushed**: Yes (all commits)
