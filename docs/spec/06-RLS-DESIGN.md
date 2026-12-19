# 06 — LearnFlow AI — Tenant Isolation & Row-Level Security Design

- **Status:** Wave 0.6 — Draft
- **Version:** 0.1
- **Dependencies:** ADR-003, PRD §6.1, NFR-4, 03-SYSTEM-ARCHITECTURE §3, 06-DATABASE-SCHEMA.md
- **Binding Rule**: All user-owned data MUST be protected by RLS; cross-tenant negative tests are merge-blocking

## 1. Design Principles

| Principle | Implementation |
|-----------|----------------|
| **Defense in depth** | RLS at database layer + transaction-scoped context + application-layer validation |
| **No BYPASSRLS** | No database role (api, worker, admin) has `BYPASSRLS` attribute |
| **Transaction-scoped context** | `SET LOCAL app.current_user_id` per request/job; `LOCAL` ensures reset on transaction end |
| **Denormalized user_id** | On high-volume tables (`source_chunks`, `plan_items`) for RLS performance without joins |
| **Cross-tenant negative tests** | Mandatory for every repository method and API endpoint touching user data |
| **Audit trail** | All RLS-relevant operations logged via `audit_logs` |

## 2. RLS Architecture

### 2.1 Context Setting Pattern

```sql
-- At start of EVERY database transaction that touches user data:
BEGIN;
SELECT set_tenant_context('user-uuid-here');  -- Sets app.current_user_id for this transaction
-- ... perform queries ...
COMMIT;  -- LOCAL setting automatically cleared
```

### 2.2 Context Functions

```sql
-- Set tenant context (called by API middleware / worker job startup)
CREATE OR REPLACE FUNCTION set_tenant_context(p_user_id uuid)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    -- LOCAL = transaction-scoped, automatically reset on COMMIT/ROLLBACK
    PERFORM set_config('app.current_user_id', p_user_id::text, true);
END $$;

-- Clear context (defensive, called at transaction end)
CREATE OR REPLACE FUNCTION clear_tenant_context()
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    PERFORM set_config('app.current_user_id', '', true);
END $$;

-- Get current tenant (for debugging/auditing)
CREATE OR REPLACE FUNCTION current_tenant()
RETURNS uuid LANGUAGE plpgsql AS $$
BEGIN
    RETURN current_setting('app.current_user_id', true)::uuid;
END $$;
```

### 2.3 RLS Policy Function

```sql
-- Single reusable policy function for all user-owned tables
CREATE OR REPLACE FUNCTION rls_user_policy() RETURNS boolean AS $$
BEGIN
    -- Returns true if current_setting matches the row's user_id
    -- The 'true' parameter means "return NULL if setting not set" (fail closed)
    RETURN current_setting('app.current_user_id', true)::uuid = user_id;
END $$ LANGUAGE plpgsql SECURITY DEFINER;

-- Alternative inline policy (for tables where function call overhead matters):
-- CREATE POLICY user_isolation ON table_name
-- FOR ALL USING (user_id = current_setting('app.current_user_id', true)::uuid);
```

## 3. Tables with RLS (All User-Owned Tables)

| Table | RLS Enabled | Policy Type | Notes |
|-------|-------------|-------------|-------|
| `users` | ✅ | `rls_user_policy()` | Self-referential; user sees only own row |
| `subscriptions` | ✅ | `rls_user_policy()` | |
| `usage_meters` | ✅ | `rls_user_policy()` | |
| `sources` | ✅ | `rls_user_policy()` | |
| `source_chunks` | ✅ | `rls_user_policy()` | Denormalized `user_id` |
| `concepts` | ✅ | `rls_user_policy()` | |
| `notes` | ✅ | `rls_user_policy()` | |
| `memory_cards` | ✅ | `rls_user_policy()` | |
| `review_logs` | ✅ | `rls_user_policy()` | |
| `study_plans` | ✅ | `rls_user_policy()` | |
| `plan_items` | ✅ | `rls_user_policy()` | Denormalized `user_id` |
| `focus_sessions` | ✅ | `rls_user_policy()` | |
| `application_exercises` | ✅ | `rls_user_policy()` | P1 |
| `exercise_attempts` | ✅ | `rls_user_policy()` | P1 |
| `analytics_events` | ✅ | `rls_user_policy()` | |
| `concept_mastery_snapshots` | ✅ | `rls_user_policy()` | |
| `jobs` | ✅ | `rls_user_policy()` | Workers set context from job.owner |
| `integration_tokens` | ✅ | `rls_user_policy()` | Highly sensitive |
| `consent_records` | ✅ | `rls_user_policy()` | |
| `audit_logs` | ✅ | `rls_user_policy()` | User sees own audit trail |
| `deletion_certificates` | ✅ | `rls_user_policy()` | |

### 3.2 Tables WITHOUT RLS (System Tables)

| Table | Reason |
|-------|--------|
| `embedding_versions` | Global configuration, not user-owned |
| `embeddings` | Accessed via `source_chunks` (which has RLS) |
| `outbox_events` | Accessed via `jobs` (which has RLS) |
| `processed_events` | Global idempotency store, provider-scoped |

## 4. Policy Application (Migration 010)

```sql
-- Enable RLS on all user tables
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage_meters ENABLE ROW LEVEL SECURITY;
ALTER TABLE sources ENABLE ROW LEVEL SECURITY;
ALTER TABLE source_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE concepts ENABLE ROW LEVEL SECURITY;
ALTER TABLE notes ENABLE ROW LEVEL SECURITY;
ALTER TABLE memory_cards ENABLE ROW LEVEL SECURITY;
ALTER TABLE review_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE study_plans ENABLE ROW LEVEL SECURITY;
ALTER TABLE plan_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE focus_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE application_exercises ENABLE ROW LEVEL SECURITY;
ALTER TABLE exercise_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE analytics_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE concept_mastery_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE integration_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE consent_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE deletion_certificates ENABLE ROW LEVEL SECURITY;

-- Force RLS for table owners (prevents accidental bypass)
ALTER TABLE users FORCE ROW LEVEL SECURITY;
-- Repeat for all tables above...

-- Create policies using the shared function
CREATE POLICY user_isolation ON users FOR ALL USING (rls_user_policy());
CREATE POLICY user_isolation ON subscriptions FOR ALL USING (rls_user_policy());
-- Repeat for all tables above...
```

## 5. Application-Layer Integration

### 5.1 FastAPI Middleware (Request Scope)

```python
# src/api/middleware/tenant_context.py
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
import uuid

class TenantContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Extract user_id from validated JWT (Cognito sub)
        user_id = request.state.user_id  # Set by auth middleware
        
        if user_id:
            # Set tenant context for this request's DB transaction
            async with request.state.db_session.begin():
                await request.state.db_session.execute(
                    text("SELECT set_tenant_context(:uid)"),
                    {"uid": user_id}
                )
                response = await call_next(request)
        else:
            # Health checks, public endpoints - no tenant context
            response = await call_next(request)
        
        return response
```

### 5.2 Worker Job Context (Job Scope)

```python
# src/workers/job_runner.py
async def run_job(job: Job, session: AsyncSession):
    # Set tenant context from job's owning user_id
    await session.execute(
        text("SELECT set_tenant_context(:uid)"),
        {"uid": job.user_id}
    )
    
    try:
        # Execute job handler - all queries automatically scoped
        result = await JOB_HANDLERS[job.job_type](job, session)
        await session.commit()
        return result
    except Exception as e:
        await session.rollback()
        raise
    finally:
        # Defensive clear (transaction ends anyway)
        await session.execute(text("SELECT clear_tenant_context()"))
```

### 5.3 Repository Pattern (Enforced Context)

```python
# src/infrastructure/repositories/base.py
from abc import ABC, abstractmethod
from sqlalchemy.ext.asyncio import AsyncSession

class BaseRepository(ABC):
    def __init__(self, session: AsyncSession):
        self.session = session
    
    @property
    @abstractmethod
    def table_name(self) -> str:
        """Table name for audit logging"""
        pass
    
    async def _ensure_tenant_context(self, user_id: uuid.UUID):
        """Verify tenant context is set; fail fast if not"""
        result = await self.session.execute(text("SELECT current_tenant()"))
        current = result.scalar()
        if current != user_id:
            raise RuntimeError(
                f"Tenant context mismatch: expected {user_id}, got {current}. "
                f"Call set_tenant_context() before repository operations."
            )

# Usage in concrete repositories:
class SourceRepository(BaseRepository):
    @property
    def table_name(self) -> str:
        return "sources"
    
    async def get_by_id(self, source_id: uuid.UUID, user_id: uuid.UUID) -> Source | None:
        await self._ensure_tenant_context(user_id)
        # RLS enforces isolation; query doesn't need user_id filter
        result = await self.session.execute(
            select(Source).where(Source.id == source_id)
        )
        return result.scalar_one_or_none()
```

## 6. Cross-Tenant Negative Test Matrix (Merge-Blocking)

### 6.1 Required Test Coverage

For EVERY repository method and API endpoint that reads/writes user data:

| Operation | Test Case | Expected Result |
|-----------|-----------|-----------------|
| **Read single** | User A requests User B's resource by ID | 404 Not Found (not 403 — hides existence) |
| **List** | User A lists resources | Returns only User A's resources (empty if none) |
| **Create** | User A creates resource | Resource has `user_id = User A` |
| **Update** | User A updates User B's resource | 404 Not Found |
| **Delete** | User A deletes User B's resource | 404 Not Found |

### 6.2 Test Implementation Pattern

```python
# tests/conftest.py
import pytest
from tests.factories import UserFactory, SourceFactory

@pytest.fixture
def user_a(db_session):
    return UserFactory.create()

@pytest.fixture
def user_b(db_session):
    return UserFactory.create()

@pytest.fixture
def source_b(db_session, user_b):
    return SourceFactory.create(user_id=user_b.id)

# tests/repositories/test_source_repository.py
class TestSourceRepositoryCrossTenant:
    """Cross-tenant isolation tests - MERGE BLOCKING IF ANY FAIL"""
    
    async def test_user_a_cannot_read_user_b_source(
        self, source_repo, user_a, user_b, source_b
    ):
        # User A tries to read User B's source
        result = await source_repo.get_by_id(source_b.id, user_a.id)
        assert result is None  # 404 - RLS hides existence
    
    async def test_user_a_cannot_list_user_b_sources(
        self, source_repo, user_a, user_b, source_b
    ):
        # User A lists sources
        results = await source_repo.list(user_a.id)
        assert len(results) == 0  # User B's source invisible
    
    async def test_user_a_cannot_update_user_b_source(
        self, source_repo, user_a, user_b, source_b
    ):
        with pytest.raises(NotFoundError):  # or returns None
            await source_repo.update(source_b.id, user_a.id, {"title": "hacked"})
    
    async def test_user_a_cannot_delete_user_b_source(
        self, source_repo, user_a, user_b, source_b
    ):
        with pytest.raises(NotFoundError):
            await source_repo.delete(source_b.id, user_a.id)
```

### 6.3 API-Level Cross-Tenant Tests

```python
# tests/api/test_sources_cross_tenant.py
class TestSourcesAPICrossTenant:
    """API-level cross-tenant tests - MERGE BLOCKING"""
    
    async def test_get_source_cross_tenant_returns_404(
        self, client_a, client_b, source_b
    ):
        # Client A (User A) tries to GET User B's source
        response = await client_a.get(f"/api/v1/sources/{source_b.id}")
        assert response.status_code == 404  # Not 403
    
    async def test_list_sources_only_returns_own(
        self, client_a, client_b, source_b
    ):
        response = await client_a.get("/api/v1/sources")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 0  # User B's source not visible
    
    async def test_create_source_sets_correct_user_id(
        self, client_a, user_a
    ):
        response = await client_a.post("/api/v1/sources", json={"type": "text", "title": "Test"})
        assert response.status_code == 201
        data = response.json()
        # Verify via direct DB query that user_id = user_a.id
```

## 7. Connection Pool & Transaction Safety

### 7.1 Pool Configuration

```python
# src/infrastructure/database/pool.py
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# Pool settings for RLS safety
engine = create_async_engine(
    DATABASE_URL,
    pool_size=20,
    max_overflow=10,
    pool_pre_ping=True,  # Validates connections
    # CRITICAL: No connection-level state; tenant context is per-transaction
)

AsyncSessionLocal = sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)

# Session dependency for FastAPI
async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
```

### 7.2 Transaction Boundaries

```python
# Correct: Tenant context set per transaction
async def handle_request(user_id: uuid.UUID, db: AsyncSession):
    async with db.begin():  # Transaction starts
        await db.execute(text("SELECT set_tenant_context(:uid)"), {"uid": user_id})
        # All queries in this transaction see only user_id's data
        sources = await source_repo.list(user_id)
        await db.commit()  # Transaction ends, LOCAL setting cleared

# INCORRECT: Setting context outside transaction
async def bad_handle_request(user_id: uuid.UUID, db: AsyncSession):
    await db.execute(text("SELECT set_tenant_context(:uid)"), {"uid": user_id})
    # Context lost if connection returned to pool before transaction!
    async with db.begin():
        sources = await source_repo.list(user_id)  # MAY LEAK DATA
```

## 8. Admin / Internal Access Patterns

### 8.1 Internal Admin API (Separate Role)

```sql
-- Separate database role for admin operations (internal use only)
CREATE ROLE learnflow_admin NOINHERIT;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO learnflow_admin;
-- Admin role does NOT have BYPASSRLS

-- Admin operations use explicit user_id in WHERE clause
-- Still subject to RLS unless they set tenant context to target user
```

### 8.2 System Jobs (No User Context)

```python
# For system-wide jobs (cleanup, analytics aggregation)
async def run_system_job(db: AsyncSession):
    # No tenant context - operates on system tables only
    # OR sets context to a specific user for per-user maintenance
    async with db.begin():
        await db.execute(text("SELECT set_tenant_context(:uid)"), 
                        {"uid": target_user_id})
        # Per-user maintenance within RLS
```

## 9. Testing Strategy for RLS

### 9.1 Unit Tests (Repository Level)

- All cross-tenant negative tests (Section 6.2)
- Context verification tests (context set/cleared correctly)
- RLS policy function tests (direct SQL)

### 9.2 Integration Tests (API Level)

- Full request/response cycle with JWT auth
- Concurrent requests from different users on same connection pool
- Connection pool reuse verification

### 9.3 Load Tests (RLS Under Concurrency)

```python
# tests/load/test_rls_concurrency.py
async def test_concurrent_users_isolation():
    """100 concurrent users, each accessing own data - verify no leakage"""
    async def user_workflow(user_id):
        async with AsyncSessionLocal() as db:
            async with db.begin():
                await db.execute(text("SELECT set_tenant_context(:uid)"), {"uid": user_id})
                # Perform reads/writes
                await source_repo.create(user_id, {...})
                sources = await source_repo.list(user_id)
                assert all(s.user_id == user_id for s in sources)
    
    # Run 100 concurrent workflows
    await asyncio.gather(*[user_workflow(uid) for uid in user_ids])
```

### 9.4 CI Gate

```yaml
# .github/workflows/ci.yml
- name: Cross-tenant isolation tests
  run: |
    pytest tests/ -k "cross_tenant" --tb=short
    # MUST PASS for merge
```

## 10. Monitoring & Alerting

### 10.1 Key Metrics

| Metric | Query | Alert Threshold |
|--------|-------|-----------------|
| RLS policy violations | `pg_stat_user_tables` + custom audit | Any violation = P0 |
| Cross-tenant query attempts | `audit_logs` where action='cross_tenant_attempt' | >0/hour = P1 |
| Context setting failures | Application logs | >1/min = P2 |

### 10.2 Audit Logging for RLS Events

```sql
-- Trigger on sensitive tables for audit trail
CREATE OR REPLACE FUNCTION audit_rls_access()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO audit_logs (user_id, action, resource_type, resource_id, old_values, new_values)
    VALUES (
        current_tenant(),
        TG_OP,
        TG_TABLE_NAME,
        NEW.id,
        to_jsonb(OLD),
        to_jsonb(NEW)
    );
    RETURN NEW;
END $$;

-- Apply to high-sensitivity tables
CREATE TRIGGER audit_sources AFTER INSERT OR UPDATE OR DELETE ON sources
FOR EACH ROW EXECUTE FUNCTION audit_rls_access();
-- Repeat for: integration_tokens, consent_records, memory_cards, review_logs
```

## 11. Rollback / Emergency Procedures

### 11.1 RLS Bypass for Incident Response

```sql
-- EMERGENCY ONLY: Create temporary role with BYPASSRLS
-- Requires explicit approval, audit trail, 4-hour expiry
CREATE ROLE learnflow_emergency BYPASSRLS;
GRANT learnflow_emergency TO incident_responder;
-- REVOKE immediately after incident
```

### 11.2 Verification Queries

```sql
-- Verify RLS is enabled on all user tables
SELECT schemaname, tablename, rowsecurity 
FROM pg_tables 
WHERE schemaname = 'public' 
  AND tablename IN ('users', 'sources', 'memory_cards', 'jobs', ...)
  AND rowsecurity = false;  -- Should return 0 rows

-- Verify no role has BYPASSRLS (except emergency)
SELECT rolname, rolbypassrls 
FROM pg_roles 
WHERE rolbypassrls = true 
  AND rolname != 'learnflow_emergency';  -- Should return 0 rows
```

## 12. Compliance Mapping

| Requirement | Implementation |
|-------------|----------------|
| **India DPDP Act 2023** (NFR-5) | RLS ensures data fiduciary can't access other data principals' data |
| **GDPR Art. 25** (Data Protection by Design) | RLS + transaction-scoped context = technical isolation by default |
| **SOC 2 CC6.1** (Logical Access) | RLS policies enforce least privilege at database layer |
| **ISO 27001 A.9.2** (User Access Management) | Per-user isolation verified by cross-tenant negative tests |

## 13. Future Considerations

| Scenario | Approach |
|----------|----------|
| **Shared resources** (future collaboration) | New `resource_shares` table with explicit grants; RLS policy updated to `user_id = current_tenant() OR EXISTS (SELECT 1 FROM resource_shares WHERE resource_id = id AND user_id = current_tenant())` |
| **Multi-tenancy (B2B)** | Add `organization_id`; composite RLS key `(user_id, organization_id)` |
| **Read replicas** | RLS works identically on replicas; context must be set on replica connections too |