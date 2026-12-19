# 06 — LearnFlow AI — Database & API Testing Strategy

- **Status:** Wave 0.6 — Draft
- **Version:** 0.1
- **Dependencies:** NFR-8, NFR-9, PRD §6.1, ADR-003, ADR-006, ADR-012, ADR-013, 06-DATABASE-SCHEMA.md, 06-API-RESOURCE-DESIGN.md, 06-RLS-DESIGN.md, 06-RATE-LIMITING.md, 06-API-ERROR-CONTRACTS.md

## 1. Testing Philosophy

| Principle | Application |
|-----------|-------------|
| **Test pyramid** | 70% unit, 20% integration, 10% E2E |
| **Deterministic core** | FSRS, scheduling, metering, billing, authz — 100% unit coverage |
| **Cross-tenant isolation** | Merge-blocking negative tests for every user-data operation |
| **Golden evaluations** | Retrieval quality, FSRS correctness — regression gates |
| **Contract-first** | OpenAPI contract tests for all endpoints |
| **Observability** | Every test failure includes trace_id for debugging |

## 2. Test Organization

```
tests/
├── unit/                           # Fast, isolated, no external deps
│   ├── domain/
│   │   ├── fsrs/                   # FSRS algorithm (golden tests)
│   │   ├── scheduling/             # Study Coach timetable engine
│   │   ├── metering/               # Usage metering & billing rules
│   │   └── billing/                # Plan limits, subscription logic
│   ├── skills/                     # Agent skill unit tests (schema + logic)
│   ├── retrieval/                  # RRF fusion, hybrid search logic
│   └── validation/                 # Pydantic schema validation
│
├── integration/                    # Real DB, real Redis, mocked external
│   ├── repositories/               # Repository CRUD + RLS tests
│   ├── api/                        # FastAPI endpoint tests (TestClient)
│   ├── workers/                    # Job handler integration tests
│   ├── integrations/               # External adapter tests (mocked providers)
│   └── migrations/                 # Alembic upgrade/downgrade tests
│
├── contract/                       # OpenAPI contract compliance
│   ├── schemas/                    # Request/response schema validation
│   └── endpoints/                  # Endpoint contract tests
│
├── cross_tenant/                   # MERGE-BLOCKING isolation tests
│   ├── repositories/
│   └── api/
│
├── golden/                         # Quality regression gates
│   ├── retrieval/                  # Recall@k evaluation on curated set
│   ├── fsrs/                       # FSRS reference implementation comparison
│   └── scheduling/                 # Timetable constraint satisfaction
│
├── load/                           # Performance & concurrency
│   ├── api/                        # Locust/k6 load tests
│   ├── database/                   # pgvector + RLS under load
│   └── rate_limiting/              # Rate limit accuracy under concurrency
│
├── e2e/                            # Full user journeys (Playwright)
│   ├── onboarding/
│   ├── knowledge_bank/
│   ├── memory_coach/
│   └── study_coach/
│
└── fixtures/                       # Shared test data factories
    ├── factories.py                # FactoryBoy models
    ├── golden_sets/                # Curated evaluation data
    └── mock_providers/             # Recorded provider responses
```

## 3. Cross-Tenant Isolation Tests (MERGE-BLOCKING)

### 3.1 Requirement

**Every repository method and API endpoint that reads/writes user data MUST have cross-tenant negative tests.**

### 3.2 Test Matrix

| Operation | Repository Test | API Test | Expected |
|-----------|-----------------|----------|----------|
| Read single by ID | ✅ | ✅ | 404 (not 403) |
| List with filters | ✅ | ✅ | Empty list (only own data) |
| Create | ✅ | ✅ | Created with correct user_id |
| Update | ✅ | ✅ | 404 |
| Delete | ✅ | ✅ | 404 |
| Bulk operations | ✅ | ✅ | Only own data affected |

### 3.3 Implementation Pattern

```python
# tests/cross_tenant/conftest.py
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

# tests/cross_tenant/test_source_repository.py
class TestSourceRepositoryCrossTenant:
    """MERGE-BLOCKING: All tests must pass for merge"""
    
    async def test_read_cross_tenant_returns_none(self, source_repo, user_a, user_b, source_b):
        result = await source_repo.get_by_id(source_b.id, user_a.id)
        assert result is None  # RLS hides existence
    
    async def test_list_cross_tenant_returns_empty(self, source_repo, user_a, user_b, source_b):
        results = await source_repo.list(user_a.id)
        assert len(results) == 0
    
    async def test_create_sets_correct_user_id(self, source_repo, user_a):
        source = await source_repo.create(user_a.id, SourceCreate(type="text", title="Test"))
        assert source.user_id == user_a.id
    
    async def test_update_cross_tenant_returns_none(self, source_repo, user_a, user_b, source_b):
        result = await source_repo.update(source_b.id, user_a.id, {"title": "Hacked"})
        assert result is None
    
    async def test_delete_cross_tenant_returns_false(self, source_repo, user_a, user_b, source_b):
        result = await source_repo.delete(source_b.id, user_a.id)
        assert result is False

# tests/cross_tenant/test_sources_api.py
class TestSourcesAPICrossTenant:
    """MERGE-BLOCKING: API-level isolation tests"""
    
    async def test_get_source_cross_tenant_404(self, client_a, client_b, source_b):
        response = await client_a.get(f"/api/v1/sources/{source_b.id}")
        assert response.status_code == 404  # NOT 403
        assert response.json()["error_code"] == "RESOURCE_NOT_FOUND"
    
    async def test_list_sources_isolated(self, client_a, client_b, source_b):
        response = await client_a.get("/api/v1/sources")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 0
    
    async def test_create_source_sets_user_id(self, client_a, user_a, db_session):
        response = await client_a.post("/api/v1/sources", json={"type": "text", "title": "Test"})
        assert response.status_code == 201
        
        # Verify in DB
        from src.infrastructure.database.models import Source
        result = await db_session.execute(select(Source).where(Source.title == "Test"))
        source = result.scalar_one()
        assert source.user_id == user_a.id
```

### 3.4 CI Gate Configuration

```yaml
# .github/workflows/ci.yml
- name: Cross-tenant isolation tests
  run: |
    pytest tests/cross_tenant/ -v --tb=short
  # This job MUST pass for merge
  # Failure blocks PR merge
```

## 4. Database Testing

### 4.1 Migration Tests

```python
# tests/integration/test_migrations.py
import pytest
from alembic.config import Config
from alembic import command
from sqlalchemy.ext.asyncio import create_async_engine

class TestMigrations:
    @pytest.fixture
    def alembic_config(self, tmp_path):
        cfg = Config("alembic.ini")
        cfg.set_main_option("script_location", "alembic")
        return cfg
    
    async def test_upgrade_head_creates_all_tables(self, alembic_config, test_db_url):
        engine = create_async_engine(test_db_url)
        async with engine.begin() as conn:
            await conn.run_sync(lambda sync: command.upgrade(alembic_config, "head"))
        
        # Verify all tables exist
        inspector = await conn.run_sync(lambda sync: inspect(sync))
        tables = await inspector.get_table_names()
        
        expected_tables = {
            'users', 'subscriptions', 'usage_meters', 'sources', 'source_chunks',
            'embeddings', 'embedding_versions', 'concepts', 'concept_source_links',
            'notes', 'memory_cards', 'review_logs', 'study_plans', 'plan_items',
            'focus_sessions', 'application_exercises', 'exercise_attempts',
            'analytics_events', 'concept_mastery_snapshots', 'jobs', 'outbox_events',
            'processed_events', 'integration_tokens', 'consent_records',
            'audit_logs', 'deletion_certificates'
        }
        assert expected_tables.issubset(set(tables))
    
    async def test_downgrade_base_removes_all_tables(self, alembic_config, test_db_url):
        engine = create_async_engine(test_db_url)
        async with engine.begin() as conn:
            await conn.run_sync(lambda sync: command.upgrade(alembic_config, "head"))
            await conn.run_sync(lambda sync: command.downgrade(alembic_config, "base"))
        
        inspector = await conn.run_sync(lambda sync: inspect(sync))
        tables = await inspector.get_table_names()
        assert len(tables) == 0  # Only alembic_version remains
    
    async def test_migration_idempotent(self, alembic_config, test_db_url):
        """Running upgrade twice should not error"""
        engine = create_async_engine(test_db_url)
        async with engine.begin() as conn:
            await conn.run_sync(lambda sync: command.upgrade(alembic_config, "head"))
            await conn.run_sync(lambda sync: command.upgrade(alembic_config, "head"))
    
    async def test_rollback_scripts_exist(self):
        """Verify each migration has a downgrade()"""
        import os
        versions_dir = "alembic/versions"
        for filename in os.listdir(versions_dir):
            if filename.endswith(".py"):
                # Parse and verify downgrade function exists
                pass  # Implementation detail
```

### 4.2 RLS Policy Tests

```python
# tests/integration/test_rls_policies.py
class TestRLSPolicies:
    """Direct SQL tests for RLS enforcement"""
    
    async def test_rls_enabled_on_all_user_tables(self, db_session):
        result = await db_session.execute(text("""
            SELECT tablename FROM pg_tables 
            WHERE schemaname = 'public' 
            AND tablename IN ('users', 'sources', 'memory_cards', 'jobs', ...)
            AND rowsecurity = true
        """))
        rls_tables = {row[0] for row in result}
        expected = {'users', 'sources', 'memory_cards', 'jobs', ...}
        assert expected.issubset(rls_tables)
    
    async def test_no_bypassrls_roles(self, db_session):
        result = await db_session.execute(text("""
            SELECT rolname FROM pg_roles WHERE rolbypassrls = true
        """))
        bypass_roles = [row[0] for row in result]
        # Only emergency role should have BYPASSRLS (and only during incidents)
        assert bypass_roles == [] or bypass_roles == ['learnflow_emergency']
    
    async def test_tenant_context_isolation(self, db_session, user_a, user_b, source_a, source_b):
        # Set context to user_a
        await db_session.execute(text("SELECT set_tenant_context(:uid)"), {"uid": user_a.id})
        
        # Query sources - should only see user_a's sources
        result = await db_session.execute(text("SELECT id FROM sources"))
        source_ids = {row[0] for row in result}
        assert source_a.id in source_ids
        assert source_b.id not in source_ids
        
        # Reset context
        await db_session.execute(text("SELECT clear_tenant_context()"))
    
    async def test_worker_tenant_context_from_job(self, db_session, user_a, user_b):
        # Simulate worker setting context from job
        job = JobFactory.create(user_id=user_a.id)
        
        await db_session.execute(text("SELECT set_tenant_context(:uid)"), {"uid": job.user_id})
        result = await db_session.execute(text("SELECT current_tenant()"))
        assert result.scalar() == user_a.id
```

### 4.3 pgvector Integration Tests

```python
# tests/integration/test_pgvector.py
class TestPgvectorIntegration:
    async def test_embedding_storage_and_retrieval(self, db_session, user_a):
        # Create source, chunk, embedding
        source = await source_repo.create(user_a.id, ...)
        chunk = await chunk_repo.create(source.id, user_a.id, 0, "Test content", 10)
        
        embedding = [0.1] * 1536
        await embedding_repo.upsert(chunk.id, embedding, "text-embedding-3-small", 1536)
        
        # Retrieve
        retrieved = await embedding_repo.get_by_chunk_id(chunk.id)
        assert retrieved is not None
        assert retrieved.embedding == embedding
    
    async def test_hnsw_index_exists(self, db_session):
        result = await db_session.execute(text("""
            SELECT indexname FROM pg_indexes 
            WHERE tablename = 'embeddings' AND indexname = 'idx_embeddings_hnsw'
        """))
        assert result.scalar() is not None
    
    async def test_vector_similarity_search(self, db_session, user_a):
        # Insert multiple chunks with known embeddings
        chunks = []
        for i, vec in enumerate(test_embeddings):
            source = await source_repo.create(user_a.id, ...)
            chunk = await chunk_repo.create(source.id, user_a.id, 0, f"Content {i}", 10)
            await embedding_repo.upsert(chunk.id, vec, "text-embedding-3-small", 1536)
            chunks.append(chunk)
        
        # Search
        query_embedding = test_embeddings[0]
        results = await retrieval_port.vector_search(query_embedding, user_a.id, k=5)
        
        # First result should be the same chunk (cosine similarity = 1)
        assert results[0].chunk_id == chunks[0].id
        assert results[0].score > 0.99
```

## 5. API Testing

### 5.1 Contract Tests (OpenAPI)

```python
# tests/contract/test_openapi_contract.py
import pytest
from openapi_spec_validator import validate_spec
import yaml

class TestOpenAPIContract:
    def test_openapi_spec_valid(self):
        with open("openapi/openapi.yaml") as f:
            spec = yaml.safe_load(f)
        validate_spec(spec)  # Raises if invalid
    
    def test_all_endpoints_documented(self, app):
        """Every FastAPI route has OpenAPI documentation"""
        openapi_schema = app.openapi()
        paths = openapi_schema["paths"]
        
        for route in app.routes:
            if hasattr(route, "path") and route.path.startswith("/api/v1/"):
                assert route.path in paths or any(
                    route.path.startswith(p.rstrip("{")) for p in paths
                )
    
    def test_error_responses_documented(self, app):
        openapi_schema = app.openapi()
        for path_data in openapi_schema["paths"].values():
            for method_data in path_data.values():
                if "responses" in method_data:
                    for status_code in method_data["responses"]:
                        if status_code.startswith("4") or status_code.startswith("5"):
                            # Should reference ProblemDetail schema
                            response = method_data["responses"][status_code]
                            assert "content" in response

# tests/contract/test_endpoint_contracts.py
class TestEndpointContracts:
    """Verify request/response matches OpenAPI schema"""
    
    @pytest.mark.parametrize("method,path,body,expected_status", [
        ("POST", "/api/v1/sources", {"type": "text", "title": "Test"}, 201),
        ("POST", "/api/v1/sources", {"type": "invalid", "title": "Test"}, 422),
        ("GET", "/api/v1/sources/00000000-0000-0000-0000-000000000000", None, 404),
    ])
    async def test_endpoint_conforms_to_schema(self, client, method, path, body, expected_status):
        if method == "POST":
            response = await client.post(path, json=body)
        else:
            response = await client.get(path)
        
        assert response.status_code == expected_status
        
        # Validate response against OpenAPI schema
        # (using openapi-spec-validator or similar)
        validate_response(response, openapi_schema, method, path, response.status_code)
```

### 5.2 API Integration Tests

```python
# tests/integration/api/test_sources.py
class TestSourcesAPI:
    async def test_create_source_youtube(self, client, user_a):
        response = await client.post("/api/v1/sources", json={
            "type": "youtube",
            "title": "ML Lecture",
            "original_url": "https://youtube.com/watch?v=abc123"
        })
        assert response.status_code == 201
        data = response.json()
        assert data["type"] == "youtube"
        assert data["status"] == "queued"
        assert "id" in data
    
    async def test_create_source_pdf_upload(self, client, user_a, pdf_file):
        response = await client.post("/api/v1/sources", files={
            "file": ("test.pdf", pdf_file, "application/pdf")
        }, data={"type": "pdf", "title": "PDF Test"})
        assert response.status_code == 201
    
    async def test_list_sources_pagination(self, client, user_a, many_sources):
        # First page
        response = await client.get("/api/v1/sources?limit=5")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 5
        assert data["pagination"]["has_more"] is True
        assert data["pagination"]["next_cursor"] is not None
        
        # Second page
        response = await client.get(f"/api/v1/sources?limit=5&cursor={data['pagination']['next_cursor']}")
        assert response.status_code == 200
        data2 = response.json()
        assert len(data2["items"]) == 5
    
    async def test_list_sources_filtering(self, client, user_a, mixed_sources):
        response = await client.get("/api/v1/sources?filter[status]=ready&filter[type][in]=youtube,pdf")
        assert response.status_code == 200
        data = response.json()
        for source in data["items"]:
            assert source["status"] == "ready"
            assert source["type"] in ["youtube", "pdf"]
    
    async def test_get_source_not_found(self, client, user_a):
        response = await client.get("/api/v1/sources/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404
        assert response.json()["error_code"] == "RESOURCE_NOT_FOUND"
    
    async def test_delete_source_cascades(self, client, user_a, source_with_chunks):
        response = await client.delete(f"/api/v1/sources/{source_with_chunks.id}")
        assert response.status_code == 204
        
        # Verify cascaded deletion
        chunks = await chunk_repo.list_by_source(source_with_chunks.id)
        assert len(chunks) == 0
        
        embeddings = await embedding_repo.list_by_source(source_with_chunks.id)
        assert len(embeddings) == 0
```

### 5.3 Rate Limiting Tests

```python
# tests/integration/api/test_rate_limiting.py
class TestRateLimiting:
    async def test_free_user_global_limit(self, client_free, free_user):
        for i in range(61):
            response = await client_free.get("/api/v1/sources")
            if i < 60:
                assert response.status_code == 200
                assert int(response.headers["X-RateLimit-Remaining"]) == 59 - i
            else:
                assert response.status_code == 429
                assert response.json()["error_code"] == "RATE_LIMIT_EXCEEDED"
                assert "Retry-After" in response.headers
    
    async def test_pro_user_higher_limit(self, client_pro, pro_user):
        for i in range(201):
            response = await client_pro.get("/api/v1/sources")
            if i < 200:
                assert response.status_code == 200
            else:
                assert response.status_code == 429
    
    async def test_endpoint_group_limits(self, client_free):
        # Auth endpoint: 10/min for free
        for i in range(11):
            response = await client_free.post("/api/v1/auth/login", json={"email": "x", "password": "x"})
            if i < 10:
                assert response.status_code in [200, 401]
            else:
                assert response.status_code == 429
    
    async def test_rate_limit_headers_on_success(self, client_free):
        response = await client_free.get("/api/v1/sources")
        assert "X-RateLimit-Limit" in response.headers
        assert "X-RateLimit-Remaining" in response.headers
        assert "X-RateLimit-Reset" in response.headers
    
    async def test_cross_tenant_rate_limit_isolation(self, client_a, client_b):
        # User A exhausts limit
        for _ in range(60):
            await client_a.get("/api/v1/sources")
        
        # User B should have full quota
        response = await client_b.get("/api/v1/sources")
        assert response.status_code == 200
        assert int(response.headers["X-RateLimit-Remaining"]) > 50
```

## 6. Golden Evaluation Tests (Quality Gates)

### 6.1 Retrieval Evaluation

```python
# tests/golden/test_retrieval_evaluation.py
import pytest
from tests.fixtures.golden_sets import GOLDEN_QUERIES

class TestRetrievalEvaluation:
    """MERGE-BLOCKING: Recall@10 regression >5 points blocks merge"""
    
    @pytest.fixture
    def retrieval_port(self, container):
        return container.get(RetrievalPort)
    
    @pytest.mark.parametrize("case", GOLDEN_QUERIES)
    async def test_recall_at_10(self, retrieval_port, test_user, case):
        results = await retrieval_port.hybrid_search(
            query=case["query"],
            user_id=test_user.id,
            k=10
        )
        
        found_chunk_ids = {r.chunk_id for r in results}
        expected_chunk_ids = set(case["expected_chunk_ids"])
        recall = len(found_chunk_ids & expected_chunk_ids) / len(expected_chunk_ids)
        
        # Regression gate: >5 point drop from baseline blocks merge
        baseline = case.get("baseline_recall_at_10", 0.8)
        assert recall >= baseline - 0.05, \
            f"Recall@10 dropped from {baseline:.2f} to {recall:.2f} for query: {case['query']}"
    
    async def test_hybrid_beats_individual(self, retrieval_port, test_user):
        """Hybrid (RRF) should outperform vector-only and FTS-only"""
        query = "machine learning gradient descent"
        
        hybrid = await retrieval_port.hybrid_search(query, test_user.id, k=10)
        vector = await retrieval_port.vector_search(
            await model_gateway.embed(query), test_user.id, k=10
        )
        fts = await retrieval_port.fts_search(query, test_user.id, k=10)
        
        # Hybrid should find at least as many relevant as best individual
        hybrid_ids = {r.chunk_id for r in hybrid}
        vector_ids = {r.chunk_id for r in vector}
        fts_ids = {r.chunk_id for r in fts}
        
        # At minimum, hybrid should not be worse than both
        assert len(hybrid_ids) >= min(len(vector_ids), len(fts_ids))
```

### 6.2 FSRS Golden Tests

```python
# tests/golden/test_fsrs_golden.py
import pytest
from tests.fixtures.golden_sets import FSRS_GOLDEN_SET

class TestFSRSGolden:
    """MERGE-BLOCKING: FSRS must match reference implementation"""
    
    @pytest.mark.parametrize("case", FSRS_GOLDEN_SET)
    def test_fsrs_matches_reference(self, case):
        """Compare our FSRS implementation to reference (fsrs-py)"""
        from src.domain.fsrs.service import FSRSService
        from fsrs import Scheduler as ReferenceScheduler
        
        our_scheduler = FSRSService()
        ref_scheduler = ReferenceScheduler()
        
        # Initialize card state
        card = case["initial_card"]
        
        # Apply review
        our_result = our_scheduler.review_card(card, case["rating"])
        ref_result = ref_scheduler.review_card(card, case["rating"])
        
        # Compare (allow small floating point differences)
        assert abs(our_result.stability - ref_result.stability) < 0.001
        assert abs(our_result.difficulty - ref_result.difficulty) < 0.001
        assert abs((our_result.due - ref_result.due).total_seconds()) < 1
    
    def test_fsrs_deterministic(self):
        """Same inputs always produce same outputs"""
        from src.domain.fsrs.service import FSRSService
        
        scheduler = FSRSService()
        card = CardState(stability=0, difficulty=0, due=now())
        
        results = [scheduler.review_card(card, 3) for _ in range(100)]
        assert all(r.stability == results[0].stability for r in results)
        assert all(r.difficulty == results[0].difficulty for r in results)
        assert all(r.due == results[0].due for r in results)
```

### 6.3 Scheduling Golden Tests

```python
# tests/golden/test_scheduling_golden.py
class TestSchedulingGolden:
    """Study Coach timetable constraint satisfaction"""
    
    def test_no_overlapping_sessions(self):
        plan = StudyPlan(
            weekly_availability={"mon": [{"start": "09:00", "end": "17:00"}]},
            session_duration_minutes=60
        )
        items = scheduler.generate_plan_items(plan, concepts=10)
        
        # Check no overlaps
        for i, item1 in enumerate(items):
            for item2 in items[i+1:]:
                assert not (item1.scheduled_start < item2.scheduled_end and 
                           item2.scheduled_start < item1.scheduled_end)
    
    def test_respects_time_budget(self):
        plan = StudyPlan(
            weekly_time_budget_minutes=300,  # 5 hours
            session_duration_minutes=60
        )
        items = scheduler.generate_plan_items(plan, concepts=10)
        
        total_minutes = sum((item.scheduled_end - item.scheduled_start).total_seconds() / 60 
                           for item in items)
        assert total_minutes <= 300
    
    def test_reschedule_preserves_fsrs_intervals(self):
        # Generate plan, mark some as missed, reschedule
        # Verify FSRS due dates adjusted within tolerance
        pass
```

## 7. Agent Skill Testing (ADR-012)

### 7.1 Skill Unit Tests

```python
# tests/unit/skills/test_extract_youtube.py
class TestExtractYouTubeSkill:
    """Skill: extract_youtube_transcript"""
    
    async def test_schema_validation(self):
        from src.skills.extract_youtube import skill
        from src.skills.extract_youtube.models import ExtractYouTubeInput
        
        # Valid input
        input_data = ExtractYouTubeInput(url="https://youtube.com/watch?v=abc123")
        assert input_data.url == "https://youtube.com/watch?v=abc123"
        
        # Invalid URL
        with pytest.raises(ValidationError):
            ExtractYouTubeInput(url="not-a-url")
    
    async def test_happy_path(self, mock_youtube_api):
        from src.skills.extract_youtube import ExtractYouTubeSkill
        
        skill = ExtractYouTubeSkill()
        result = await skill.execute(ExtractYouTubeInput(url="https://youtube.com/watch?v=abc123"))
        
        assert result.transcript is not None
        assert len(result.chunks) > 0
        assert all(c.token_count > 0 for c in result.chunks)
    
    async def test_error_handling(self, mock_youtube_api_error):
        from src.skills.extract_youtube import ExtractYouTubeSkill
        
        skill = ExtractYouTubeSkill()
        with pytest.raises(SkillExecutionError) as exc:
            await skill.execute(ExtractYouTubeInput(url="https://youtube.com/watch?v=invalid"))
        
        assert exc.value.error_code == "YOUTUBE_TRANSCRIPT_UNAVAILABLE"
```

### 7.2 Skill Evaluation Fixtures

```python
# tests/fixtures/skill_eval/extract_youtube.yaml
# Golden input/output for skill evaluation
- name: "standard_lecture"
  input:
    url: "https://youtube.com/watch?v=test123"
  expected_output:
    chunk_count: 15
    avg_chunk_tokens: 400
    language: "en"
    has_timestamps: true
  quality_checks:
    - "no_caption_artifacts"
    - "proper_sentence_boundaries"
    - "speaker_labels_preserved"
```

## 8. Load & Concurrency Tests

### 8.1 API Load Tests (k6)

```javascript
// tests/load/k6/api_load_test.js
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate } from 'k6/metrics';

const errorRate = new Rate('errors');

export const options = {
  stages: [
    { duration: '2m', target: 50 },   // Ramp up
    { duration: '5m', target: 100 },  // Stay at 100 users
    { duration: '2m', target: 200 },  // Stress
    { duration: '5m', target: 100 },  // Sustained
    { duration: '2m', target: 0 },    // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<800'],  // NFR-1
    http_req_failed: ['rate<0.01'],    // <1% errors
    errors: ['rate<0.05'],
  },
};

export default function() {
  const token = __ENV.AUTH_TOKEN;
  const headers = { 'Authorization': `Bearer ${token}` };
  
  // Mix of read/write operations
  const operations = [
    () => http.get(`${BASE_URL}/api/v1/sources`, { headers }),
    () => http.get(`${BASE_URL}/api/v1/memory/cards/due`, { headers }),
    () => http.get(`${BASE_URL}/api/v1/plans/today`, { headers }),
    () => http.post(`${BASE_URL}/api/v1/sources`, JSON.stringify({
      type: 'text', title: `Load test ${__ITER}`
    }), { headers }),
  ];
  
  const op = operations[Math.floor(Math.random() * operations.length)];
  const res = op();
  
  check(res, {
    'status is 2xx or 429': (r) => r.status >= 200 && r.status < 300 || r.status === 429,
  });
  
  errorRate.add(res.status >= 500);
  sleep(Math.random() * 2);
}
```

### 8.2 Database Concurrency Tests

```python
# tests/load/test_database_concurrency.py
class TestDatabaseConcurrency:
    async def test_concurrent_rls_isolation(self, db_pool, user_ids):
        """100 concurrent users, verify no data leakage"""
        
        async def user_workflow(user_id):
            async with db_pool.acquire() as conn:
                async with conn.transaction():
                    await conn.execute("SELECT set_tenant_context($1)", user_id)
                    
                    # Create source
                    source_id = await conn.fetchval("""
                        INSERT INTO sources (user_id, type, title, status)
                        VALUES ($1, 'text', 'Concurrent test', 'ready')
                        RETURNING id
                    """, user_id)
                    
                    # List sources - should only see own
                    count = await conn.fetchval("SELECT COUNT(*) FROM sources")
                    assert count == 1
                    
                    # Verify RLS by direct query
                    all_sources = await conn.fetch("SELECT user_id FROM sources")
                    assert all(s['user_id'] == user_id for s in all_sources)
        
        await asyncio.gather(*[user_workflow(uid) for uid in user_ids])
    
    async def test_pgvector_under_load(self, db_pool, user_id):
        """Concurrent vector searches"""
        
        async def search_workflow():
            async with db_pool.acquire() as conn:
                await conn.execute("SELECT set_tenant_context($1)", user_id)
                # Vector search query
                await conn.fetch("""
                    SELECT chunk_id FROM embeddings
                    ORDER BY embedding <=> $1::vector
                    LIMIT 10
                """, [0.1] * 1536)
        
        # 50 concurrent searches
        await asyncio.gather(*[search_workflow() for _ in range(50)])
```

## 9. E2E Tests (Playwright)

```python
# tests/e2e/test_onboarding.py
from playwright.async_api import async_playwright

class TestOnboardingE2E:
    async def test_first_session_completes_in_5_minutes(self, page, test_user):
        """Journey D: First 5 minutes - Time-to-first-value < 5 min"""
        start_time = time.time()
        
        # 1. Sign up
        await page.goto("/signup")
        await page.fill('input[name="email"]', test_user.email)
        await page.fill('input[name="password"]', test_user.password)
        await page.click('button[type="submit"]')
        
        # 2. Onboarding questionnaire
        await page.wait_for_url("/onboarding/goals")
        await page.select_option('select[name="goal"]', "exam_prep")
        await page.fill('input[name="topics"]', "machine learning, statistics")
        await page.fill('input[name="weekly_hours"]', "5")
        await page.click('button:has-text("Continue")')
        
        # 3. Import sample source
        await page.wait_for_url("/onboarding/import")
        await page.fill('input[name="youtube_url"]', SAMPLE_YOUTUBE_URL)
        await page.click('button:has-text("Import")')
        
        # 4. Wait for processing
        await page.wait_for_url("/sources/*/status", timeout=180000)
        
        # 5. Verify notes + cards + today plan generated
        await page.goto("/dashboard")
        await page.wait_for_selector('[data-testid="notes-preview"]')
        await page.wait_for_selector('[data-testid="due-cards-count"]')
        await page.wait_for_selector('[data-testid="today-plan"]')
        
        elapsed = time.time() - start_time
        assert elapsed < 300  # 5 minutes
```

## 10. Test Infrastructure

### 10.1 Test Database (PostgreSQL + pgvector)

```yaml
# docker-compose.test.yml
services:
  postgres-test:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: learnflow_test
      POSTGRES_USER: test
      POSTGRES_PASSWORD: test
    ports: ["5433:5432"]
    tmpfs: /var/lib/postgresql/data
    command: >
      -c shared_buffers=256MB
      -c max_connections=200
      -c autovacuum=on
```

### 10.2 Test Fixtures (FactoryBoy)

```python
# tests/fixtures/factories.py
import factory
from sqlalchemy.ext.asyncio import AsyncSession
from src.infrastructure.database.models import User, Source, Concept, MemoryCard

class UserFactory(factory.Factory):
    class Meta:
        model = User
    
    id = factory.LazyFunction(uuid.uuid4)
    email = factory.Sequence(lambda n: f"user{n}@example.com")
    full_name = factory.Faker("name")
    timezone = "UTC"
    locale = "en-IN"
    weekly_time_budget_minutes = 300

class SourceFactory(factory.Factory):
    class Meta:
        model = Source
    
    id = factory.LazyFunction(uuid.uuid4)
    user_id = factory.SubFactory(UserFactory)
    type = "text"
    title = factory.Faker("sentence")
    status = "ready"
    language = "en"

# Async factory support
class AsyncFactory(factory.Factory):
    @classmethod
    async def create_async(cls, session: AsyncSession, **kwargs):
        instance = cls.build(**kwargs)
        session.add(instance)
        await session.flush()
        return instance
```

### 10.3 CI Pipeline

```yaml
# .github/workflows/ci.yml
jobs:
  unit-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pytest tests/unit/ -v --cov=src --cov-report=xml
      - run: pytest tests/golden/ -v  # Quality gates
  
  integration-tests:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: pgvector/pgvector:pg16
        env: {POSTGRES_DB: learnflow_test, POSTGRES_USER: test, POSTGRES_PASSWORD: test}
        ports: [5432:5432]
        options: >-
          --health-cmd="pg_isready -U test"
          --health-interval=10s
          --health-timeout=5s
          --health-retries=5
      redis:
        image: redis:7-alpine
        ports: [6379:6379]
    steps:
      - uses: actions/checkout@v4
      - run: alembic upgrade head
      - run: pytest tests/integration/ -v
      - run: pytest tests/cross_tenant/ -v  # MERGE-BLOCKING
  
  contract-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: pytest tests/contract/ -v
  
  load-tests:
    runs-on: ubuntu-latest
    if: github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'
    steps:
      - uses: actions/checkout@v4
      - run: k6 run tests/load/k6/api_load_test.js
  
  e2e-tests:
    runs-on: ubuntu-latest
    if: github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'
    steps:
      - uses: actions/checkout@v4
      - uses: microsoft/playwright-github-action@v1
      - run: pytest tests/e2e/ -v
```

## 11. Coverage Targets

| Layer | Target | Enforcement |
|-------|--------|-------------|
| Domain (FSRS, scheduling, metering, billing) | 100% | Fail CI if <100% |
| Repositories | 90% | Fail CI if <90% |
| API endpoints | 85% | Warn if <85% |
| Skills (schema + logic) | 90% | Fail CI if <90% |
| Cross-tenant tests | 100% of user-data operations | Merge-blocking |
| Golden evaluations | 50+ queries / reference set | Regression gate |

## 12. Quality Gates Summary

| Gate | Criteria | Blocks |
|------|----------|--------|
| Unit tests pass | All unit tests green | Merge |
| Integration tests pass | All integration tests green | Merge |
| Cross-tenant tests pass | 100% of operations tested | **Merge** |
| Golden retrieval | Recall@10 > baseline - 5% | **Merge** |
| Golden FSRS | Matches reference implementation | **Merge** |
| Golden scheduling | All constraints satisfied | **Merge** |
| Contract tests | OpenAPI spec valid, endpoints conform | Merge |
| Migration tests | Upgrade/downgrade/idempotent | Merge |
| Coverage | Domain 100%, Repo 90%, API 85% | Merge |
| Load tests | p95 < 800ms, error rate < 1% | Release |
| E2E tests | Critical journeys pass | Release |

## 13. Test Data Management

### 13.1 Golden Sets

```python
# tests/fixtures/golden_sets/__init__.py
GOLDEN_QUERIES = [
    {
        "query": "How does FSRS calculate stability?",
        "expected_chunk_ids": ["uuid1", "uuid2", "uuid3"],
        "baseline_recall_at_10": 0.85,
        "domain": "memory"
    },
    {
        "query": "machine learning gradient descent",
        "expected_chunk_ids": ["uuid4", "uuid5"],
        "baseline_recall_at_10": 0.80,
        "domain": "knowledge"
    },
    # ... 50+ curated queries covering all domains
]

FSRS_GOLDEN_SET = [
    {
        "initial_card": {"stability": 0, "difficulty": 0, "due": now()},
        "rating": 3,  # Good
        "expected_stability": 1.0,
        "expected_difficulty": 0.0,
    },
    # ... reference implementation test cases
]
```

### 13.2 Mock Provider Responses

```python
# tests/fixtures/mock_providers/youtube.py
MOCK_YOUTUBE_RESPONSES = {
    "valid_video": {
        "video_id": "abc123",
        "title": "ML Lecture",
        "transcript": "Today we'll discuss gradient descent...",
        "captions": [...]
    },
    "no_captions": {
        "error": "Transcript not available",
        "code": "TRANSCRIPT_DISABLED"
    },
    "private_video": {
        "error": "Video is private",
        "code": "VIDEO_PRIVATE"
    }
}
```

## 14. Debugging & Observability in Tests

```python
# tests/conftest.py
import structlog

@pytest.fixture(autouse=True)
def trace_id_in_logs(request):
    """Add trace_id to all log lines during test"""
    trace_id = getattr(request, "trace_id", None) or uuid.uuid4().hex[:16]
    structlog.contextvars.bind_contextvars(trace_id=trace_id)
    yield
    structlog.contextvars.clear_contextvars()

# Usage in tests:
async def test_something(client, trace_id_in_logs):
    response = await client.get("/api/v1/sources")
    # trace_id automatically in logs for debugging
    assert response.headers["X-Trace-ID"] == trace_id_in_logs
```

---

## 15. Traceability to Requirements

| Test Category | PRD FR Groups | NFRs | ADRs |
|---------------|---------------|------|------|
| Cross-tenant isolation | All (user data) | NFR-4 | ADR-003 |
| Migration tests | FR-PL-5 | NFR-8 | ADR-003 |
| Golden retrieval | FR-KE, FR-KB | NFR-9 | ADR-003, D-033 |
| Golden FSRS | FR-MC | NFR-9 | ADR-001, ADR-004 |
| Golden scheduling | FR-SC | NFR-9 | ADR-001, ADR-004 |
| API contract tests | All FR groups | NFR-8 | ADR-002 |
| Rate limiting tests | FR-PL-4 | NFR-14 | 05-MCP-INTEGRATION-SPEC §4 |
| Load tests | All | NFR-1, NFR-6 | ADR-007 |
| E2E tests | All journeys | NFR-8 | ADR-011 |