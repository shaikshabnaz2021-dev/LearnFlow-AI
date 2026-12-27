# OD-6: Concept Deduplication Proposal

> **Status: Pending user approval**
> This document is a proposal only. No schema change has been applied to any shared database.
> All approval actions require explicit user instruction per the review governance policy.

---

## 1. Problem: SELECT-then-INSERT race in `ConceptRepository.upsert_concept`

### Race window

`ConceptRepository.upsert_concept` uses a SELECT-then-INSERT pattern:

```
Session A:  SELECT … WHERE user_id=X AND name='Concept' → [] (no row)
Session B:  SELECT … WHERE user_id=X AND name='Concept' → [] (A not yet committed)
Session A:  INSERT INTO concepts (user_id, name, …) → row 1, flushed
Session B:  INSERT INTO concepts (user_id, name, …) → row 2, flushed
Session A:  COMMIT → row 1 visible
Session B:  COMMIT → row 2 visible  ← DUPLICATE
```

The window exists because migration 002 (`20261218_002_knowledge_tables.py`) creates
only a **non-unique** index `idx_concepts_user_name` on `(user_id, name)`. There is
no UNIQUE constraint, so the database cannot prevent duplicate rows at the storage
level.

### Evidence

From FEAT-004 concurrency investigation (`.agents/tasks/le18-ke-closure/evidence/concurrency-concepts.md`):

- The SELECT-then-INSERT interleaving is reproduced in the evidence file (Section 4).
- The ai_worker processes concept generation jobs concurrently via `asyncio.gather`
  in `src/workers/ai_worker.py`. Two concurrent AI-worker goroutines processing notes
  for the same source can both reach `upsert_concept` before either commits.
- Application-level enqueue deduplication (FEAT-004: `SELECT … FOR UPDATE` on the
  source row) prevents duplicate **jobs**, but does not prevent duplicate **concepts**
  when the AI worker calls `upsert_concept` concurrently for different concept names
  that happen to collide.

### Duplicate-data SQL analysis

The following query identifies existing duplicates:

```sql
SELECT user_id, name, COUNT(*) cnt
FROM concepts
GROUP BY user_id, name
HAVING COUNT(*) > 1
ORDER BY cnt DESC;
```

**Status:** NOT RUN — The `learnflow_test` disposable database was not available in
this environment (Docker Compose stack not started; `test` role not provisioned).
No fabricated count is recorded.

### Orphaned-row risk

When two `Concept` rows share `(user_id, name)`, foreign-key references in
`memory_cards.concept_id` and `concept_source_links.concept_id` can point to either
row. Deleting one row without re-pointing those references creates orphaned records
(the FK uses `ON DELETE CASCADE` for `concept_source_links`, causing silent data
loss; `memory_cards.concept_id` is nullable and silently becomes NULL after a cascade).

---

## 2. Proposal

### 2a. Add a unique constraint on `(user_id, name)`

Add `UNIQUE (user_id, name)` to the `concepts` table, enforced at the database level.
This eliminates the race without application-level locking.

### 2b. Backfill duplicates before adding the constraint

Before creating the constraint, delete duplicate rows while preserving referential
integrity:

1. Identify losers (all rows except the one with the highest `updated_at`, ties
   broken by `id ASC` to pick the oldest UUID as survivor).
2. Re-point `memory_cards.concept_id` from loser IDs to the survivor ID.
3. Re-point `concept_source_links.concept_id` from loser IDs to the survivor ID.
4. Delete loser rows.

### 2c. Replace SELECT-then-INSERT with INSERT … ON CONFLICT

After the constraint exists, replace the SELECT-then-INSERT in
`ConceptRepository.upsert_concept` with:

```sql
INSERT INTO concepts (id, user_id, name, description, difficulty_level, …)
VALUES (:id, :user_id, :name, :description, :difficulty_level, …)
ON CONFLICT (user_id, name)
DO UPDATE SET
    description = EXCLUDED.description,
    difficulty_level = EXCLUDED.difficulty_level,
    updated_at = now()
RETURNING *;
```

This is an atomic upsert that cannot produce duplicates regardless of concurrency.

---

## 3. Migration

### Alembic revision

**File:** `alembic/versions/20261219_013_concept_dedup_unique_index.py`

```
revision = '013_concept_dedup_unique_index'
down_revision = '012_pgvector_setup'
```

### Upgrade procedure (SQL)

The upgrade runs three backfill `op.execute()` calls followed by `op.create_index`:

```sql
-- Step 1: Re-point memory_cards to survivors
WITH ranked AS (
    SELECT id, user_id, name,
           ROW_NUMBER() OVER (PARTITION BY user_id, name ORDER BY updated_at DESC, id ASC) rn
    FROM concepts
),
winners AS (
    SELECT user_id, name, id AS winner_id FROM ranked WHERE rn = 1
),
losers AS (
    SELECT r.id AS loser_id, w.winner_id
    FROM ranked r
    JOIN winners w ON r.user_id = w.user_id AND r.name = w.name
    WHERE r.rn > 1
)
UPDATE memory_cards
SET concept_id = losers.winner_id
FROM losers
WHERE memory_cards.concept_id = losers.loser_id;

-- Step 2: Re-point concept_source_links to survivors
WITH ranked AS (
    SELECT id, user_id, name,
           ROW_NUMBER() OVER (PARTITION BY user_id, name ORDER BY updated_at DESC, id ASC) rn
    FROM concepts
),
winners AS (
    SELECT user_id, name, id AS winner_id FROM ranked WHERE rn = 1
),
losers AS (
    SELECT r.id AS loser_id, w.winner_id
    FROM ranked r
    JOIN winners w ON r.user_id = w.user_id AND r.name = w.name
    WHERE r.rn > 1
)
UPDATE concept_source_links
SET concept_id = losers.winner_id
FROM losers
WHERE concept_source_links.concept_id = losers.loser_id;

-- Step 3: Delete loser rows
WITH ranked AS (
    SELECT id,
           ROW_NUMBER() OVER (PARTITION BY user_id, name ORDER BY updated_at DESC, id ASC) rn
    FROM concepts
)
DELETE FROM concepts WHERE id IN (SELECT id FROM ranked WHERE rn > 1);

-- Step 4: Create unique index
CREATE UNIQUE INDEX uk_concepts_user_name ON concepts (user_id, name);
```

### Downgrade procedure

```sql
DROP INDEX IF EXISTS uk_concepts_user_name;
```

### Important

- This migration must **not** be applied to any shared database.
- Testing uses a disposable `learnflow_od6_test` database only.
- Backfill SQL is idempotent: if no duplicates exist, no rows are modified.

---

## 4. Test

**File:** `tests/integration/test_od6_migration.py`

**Marker:** `pytest.mark.integration`

**Test assertions:**

1. Insert two `Concept` rows with identical `(user_id, name)` without the unique
   constraint (migration 013 not yet applied).
2. Execute the backfill CTE SQL directly via `session.execute(text(...))`.
3. Verify only one concept row remains for that `(user_id, name)`.
4. Create the unique index via `session.execute(text('CREATE UNIQUE INDEX ...'))`.
5. Verify that inserting another duplicate raises `IntegrityError`.
6. Drop the index (downgrade).
7. Verify that inserting a duplicate succeeds after downgrade (no constraint).

**Run command (disposable database only):**

```
DATABASE_URL=postgresql+asyncpg://test:test@localhost:5432/learnflow_test \
  J:/Android/ClaudeCode/ShabNaaz/LearnFlow-AI/.venv/Scripts/python.exe \
  -m pytest tests/integration/test_od6_migration.py -q
```

**Result:** Recorded in `.agents/tasks/le18-ke-closure/evidence/od6-migration-test.md`.

---

## 5. Quota gaps for LEARNFLOW-13

The following quota enforcement stubs were found in the codebase. Each always passes
and must be replaced with real enforcement in M4 (tracked under LEARNFLOW-13).

| Location | Stub | Deferred to |
|---|---|---|
| `src/application/services/knowledge_service.py` ~line 70 | `_check_ai_generation_quota(self, user_id, resource)` — always passes; `QuotaExhaustedError` import kept alive by `_ = (user_id, resource, QuotaExhaustedError)` | M4 / LEARNFLOW-13 |
| `src/api/routes/qa.py` ~line 59 | `_check_ask_quota(user_id)` — always passes; `RateLimitQuotaExhaustedError` import kept alive by `_ = (user_id, RateLimitQuotaExhaustedError)` | M4 / LEARNFLOW-13 |
| `src/application/services/source_service.py` ~line 327 | `_get_user_source_limit(self, user_id)` — always returns `10` (hardcoded free-tier default); no plan-table lookup | M4 / LEARNFLOW-13 |
| `src/api/routes/sources.py` | No explicit rate-limit or billing check for source creation beyond the hardcoded count limit above | M4 / LEARNFLOW-13 |
| `src/api/routes/notes.py` | No notes-generation quota check | M4 / LEARNFLOW-13 |
| `src/api/routes/concepts.py` | No concepts-generation quota check | M4 / LEARNFLOW-13 |

**None of these gaps are addressed in this feature.** All deferred to M4 / LEARNFLOW-13.

---

## 6. Approval status

| Item | Status |
|---|---|
| OD-6 unique constraint proposal | **Pending user approval** |
| Alembic revision 013 (committed, unmerged) | **Pending user approval before merge or application** |
| Migration tests at `tests/integration/test_od6_migration.py` | Committed; executed only against disposable database |
| Application-code change (`upsert_concept` → `INSERT … ON CONFLICT`) | **Not implemented; pending user approval of OD-6** |

This document is committed on `feat/ke-closure` for review. No schema change has been
applied to the shared `learnflow` database or any other non-disposable database.
PR merge requires explicit user approval.
