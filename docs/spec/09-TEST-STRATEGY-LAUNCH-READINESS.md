# 09 — LearnFlow AI — Test Strategy & Launch Readiness

- **Status:** Wave 0.9 — Draft
- **Version:** 0.1
- **Dependencies:** All Wave 0.1–0.8 deliverables, PRD v0.4, NFR-8, NFR-9, NFR-11, NFR-12
- **Open Decisions Resolved:** X1–X16 (implementation-time, not approval gates)

## 1. Test Strategy Overview

### 1.1 Test Pyramid (Finalized)

```
                    ┌─────────────┐
                    │   E2E (10%) │  ← Critical user journeys (Playwright)
                    ├─────────────┤
                    │Integration  │  ← API, DB, Workers, External adapters (20%)
                    │   (20%)     │
                    ├─────────────┤
                    │   Unit      │  ← Domain logic, Skills, Retrieval, Scheduling (70%)
                    │   (70%)     │
                    └─────────────┘
```

### 1.2 Quality Gates (Merge-Blocking)

| Gate | Criteria | Enforcement |
|------|----------|-------------|
| **Unit Tests** | 100% domain (FSRS, scheduling, metering, billing), 90% repos, 85% API | `pytest --cov-fail-under` |
| **Cross-Tenant** | 100% of user-data operations have negative tests | Custom pytest marker `@pytest.mark.cross_tenant` |
| **Golden Evaluations** | Retrieval recall@10 > baseline - 5%, FSRS matches reference, Scheduling constraints satisfied | `pytest tests/golden/` |
| **Contract Tests** | OpenAPI spec valid, all endpoints conform | `pytest tests/contract/` |
| **Migrations** | Upgrade/downgrade/idempotent on clean DB | `alembic upgrade head && downgrade base && upgrade head` |
| **Security** | Bandit/Trivy/Checkov clean, no secrets in code | CI pipeline |
| **Performance** | p95 API < 800ms, p95 vector search < 200ms | k6 load test (nightly) |

### 1.3 Test Environments

| Environment | Purpose | Data | Refresh |
|-------------|---------|------|---------|
| **Local** | Developer inner loop | SQLite (unit), Postgres container (integration) | Per test |
| **CI** | Merge validation | Postgres + pgvector + Redis containers | Per PR |
| **Staging** | Pre-launch validation | Production-like (subset), anonymized prod data | Weekly |
| **Production** | Canary / smoke tests | Real user data | N/A |

---

## 2. Golden Evaluation Sets (Regression Gates)

### 2.1 Retrieval Evaluation (per D-033, NFR-9)

#### 2.1.1 Golden Query Set (50+ queries)

| Category | Query Examples | Expected Chunks | Baseline Recall@10 |
|----------|----------------|-----------------|-------------------|
| **Conceptual** | "How does gradient descent work?", "What is regularization?" | 3–5 per query | 0.85 |
| **Procedural** | "Steps to train a neural network", "How to tune learning rate" | 4–6 per query | 0.80 |
| **Comparative** | "Difference between L1 and L2 regularization" | 2–4 per query | 0.75 |
| **Code-focused** | "PyTorch DataLoader example", "Gradient clipping implementation" | 3–5 per query | 0.82 |
| **Multi-source** | "Compare Ng's and Karpathy's views on initialization" | 5–8 per query | 0.78 |

#### 2.1.2 Evaluation Harness

```python
# tests/golden/retrieval_evaluation.py
import pytest
from src.domain.ports.retrieval_port import RetrievalPort

GOLDEN_QUERIES = [
    {
        "id": "ret-001",
        "query": "How does FSRS calculate stability?",
        "expected_chunk_ids": ["chunk-uuid-1", "chunk-uuid-2", "chunk-uuid-3"],
        "baseline_recall_at_10": 0.85,
        "domain": "memory",
        "difficulty": "medium"
    },
    # ... 50+ queries
]

class TestRetrievalGoldenSet:
    @pytest.mark.parametrize("case", GOLDEN_QUERIES)
    def test_recall_at_10(self, retrieval_port: RetrievalPort, test_user, case):
        results = await retrieval_port.hybrid_search(
            query=case["query"],
            user_id=test_user.id,
            k=10
        )
        
        found = {r.chunk_id for r in results}
        expected = set(case["expected_chunk_ids"])
        recall = len(found & expected) / len(expected) if expected else 1.0
        
        # Regression gate: >5 point drop blocks merge
        baseline = case["baseline_recall_at_10"]
        assert recall >= baseline - 0.05, \
            f"[{case['id']}] Recall@10 dropped from {baseline:.2f} to {recall:.2f}: {case['query']}"
    
    def test_hybrid_beats_individual(self, retrieval_port: RetrievalPort, test_user):
        """RRF hybrid should outperform vector-only and FTS-only"""
        query = "machine learning gradient descent optimization"
        
        hybrid = await retrieval_port.hybrid_search(query, test_user.id, k=10)
        vector = await retrieval_port.vector_search(
            await model_gateway.embed(query), test_user.id, k=10
        )
        fts = await retrieval_port.fts_search(query, test_user.id, k=10)
        
        hybrid_ids = {r.chunk_id for r in hybrid}
        vector_ids = {r.chunk_id for r in vector}
        fts_ids = {r.chunk_id for r in fts}
        
        # Hybrid recall should be >= max of individual
        assert len(hybrid_ids) >= max(len(vector_ids), len(fts_ids)) * 0.9
```

#### 2.1.3 CI Integration

```yaml
# .github/workflows/golden-eval.yml
name: Golden Evaluation
on: [pull_request, push]
jobs:
  retrieval-eval:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: pgvector/pgvector:pg16
        env: {POSTGRES_DB: test, POSTGRES_USER: test, POSTGRES_PASSWORD: test}
    steps:
      - uses: actions/checkout@v4
      - run: alembic upgrade head
      - run: python -m pytest tests/golden/test_retrieval_evaluation.py -v
      - name: Check regression
        run: |
          python scripts/check_golden_regression.py \
            --baseline docs/golden/baselines/retrieval_baseline.json \
            --current golden_results.json \
            --threshold 0.05
```

### 2.2 FSRS Golden Tests (per NFR-9, ADR-001)

#### 2.2.1 Reference Implementation Comparison

```python
# tests/golden/test_fsrs_golden.py
import pytest
from src.domain.fsrs.service import FSRSService
from fsrs import Scheduler as ReferenceScheduler  # Official fsrs-py

FSRS_GOLDEN_SET = [
    {
        "id": "fsrs-001",
        "initial": {"stability": 0.0, "difficulty": 0.0, "due_days": 0},
        "rating": 3,  # Good
        "expected": {"stability": 1.3, "difficulty": 4.2, "interval_days": 1}
    },
    {
        "id": "fsrs-002",
        "initial": {"stability": 10.0, "difficulty": 5.0, "due_days": 7},
        "rating": 1,  # Again
        "expected": {"stability": 4.1, "difficulty": 6.8, "interval_days": 0}
    },
    # ... 200+ cases from reference implementation test suite
]

class TestFSRSGolden:
    @pytest.mark.parametrize("case", FSRS_GOLDEN_SET)
    def test_fsrs_matches_reference(self, case):
        our_scheduler = FSRSService()
        ref_scheduler = ReferenceScheduler()
        
        # Apply review
        our_result = our_scheduler.review(case["initial"], case["rating"])
        ref_result = ref_scheduler.review(case["initial"], case["rating"])
        
        # Allow 0.1% tolerance for floating point
        assert abs(our_result.stability - ref_result.stability) < 0.001
        assert abs(our_result.difficulty - ref_result.difficulty) < 0.001
        assert abs(our_result.interval_days - ref_result.interval_days) < 1
    
    def test_deterministic(self):
        """Same inputs always produce identical outputs"""
        scheduler = FSRSService()
        card = {"stability": 5.0, "difficulty": 4.0, "due_days": 3}
        
        results = [scheduler.review(card, 3) for _ in range(1000)]
        assert len(set((r.stability, r.difficulty, r.interval_days) for r in results)) == 1
```

### 2.3 Scheduling Golden Tests (per NFR-9)

```python
# tests/golden/test_scheduling_golden.py
class TestSchedulingGolden:
    def test_no_overlapping_sessions(self):
        plan = StudyPlan(
            weekly_availability={"mon": [{"start": "09:00", "end": "17:00"}]},
            session_duration_minutes=60
        )
        items = scheduler.generate(plan, concepts=20)
        
        # Verify no time overlaps
        for i, item1 in enumerate(items):
            for item2 in items[i+1:]:
                assert not (item1.start < item2.end and item2.start < item1.end)
    
    def test_respects_time_budget(self):
        plan = StudyPlan(weekly_time_budget_minutes=300, session_duration_minutes=60)
        items = scheduler.generate(plan, concepts=10)
        
        total = sum((i.end - i.start).total_seconds() / 60 for i in items)
        assert total <= 300
    
    def test_reschedule_preserves_fsrs_intervals(self):
        # Generate plan, mark 3 sessions missed, reschedule
        # Verify FSRS due dates adjusted within ±1 day tolerance
        pass
    
    def test_deadline_mode_rebalances(self):
        # Exam in 14 days, 10 concepts
        # Verify increased frequency, front-loaded schedule
        pass
```

---

## 3. Load & Performance Test Scenarios

### 3.1 k6 Load Test Suite

```javascript
// tests/load/k6/api_load_test.js
import http from 'k6/http';
import { check, sleep, group } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const errorRate = new Rate('errors');
const apiLatency = new Trend('api_latency');
const vectorSearchLatency = new Trend('vector_search_latency');

export const options = {
  scenarios: {
    // Smoke test
    smoke: {
      executor: 'constant-vus',
      vus: 5,
      duration: '1m',
    },
    // Baseline load (100 concurrent users)
    baseline: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '5m', target: 50 },
        { duration: '10m', target: 100 },
        { duration: '10m', target: 100 },
        { duration: '5m', target: 0 },
      ],
    },
    // Stress test (200 concurrent)
    stress: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '5m', target: 100 },
        { duration: '10m', target: 200 },
        { duration: '5m', target: 200 },
        { duration: '5m', target: 0 },
      ],
    },
    // Spike test
    spike: {
      executor: 'ramping-vus',
      startVUs: 10,
      stages: [
        { duration: '1m', target: 10 },
        { duration: '30s', target: 300 },
        { duration: '1m', target: 300 },
        { duration: '30s', target: 10 },
      ],
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<800'],           // NFR-1
    http_req_failed: ['rate<0.01'],              // <1% errors
    errors: ['rate<0.05'],
    'api_latency{endpoint:/sources}': ['p(95)<500'],
    'vector_search_latency': ['p(95)<200'],
    'checks{name:rate_limit_headers}': ['rate>0.99'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const AUTH_TOKEN = __ENV.AUTH_TOKEN;

const headers = { 'Authorization': `Bearer ${AUTH_TOKEN}`, 'Content-Type': 'application/json' };

const operations = [
  { name: 'list_sources', weight: 30, fn: () => http.get(`${BASE_URL}/api/v1/sources?limit=20`, { headers }) },
  { name: 'get_due_cards', weight: 25, fn: () => http.get(`${BASE_URL}/api/v1/memory/cards/due`, { headers }) },
  { name: 'today_plan', weight: 20, fn: () => http.get(`${BASE_URL}/api/v1/plans/today`, { headers }) },
  { name: 'search', weight: 15, fn: () => http.post(`${BASE_URL}/api/v1/search`, JSON.stringify({ query: 'machine learning', mode: 'hybrid', limit: 10 }), { headers }) },
  { name: 'create_source', weight: 5, fn: () => http.post(`${BASE_URL}/api/v1/sources`, JSON.stringify({ type: 'text', title: `Load test ${__ITER}` }), { headers }) },
  { name: 'review_card', weight: 5, fn: () => http.post(`${BASE_URL}/api/v1/memory/cards/${randomCardId()}/review`, JSON.stringify({ rating: 3 }), { headers }) },
];

export default function() {
  const op = weightedRandom(operations);
  const start = new Date();
  
  const res = op.fn();
  
  apiLatency.add(new Date() - start);
  if (op.name === 'search') vectorSearchLatency.add(new Date() - start);
  
  check(res, {
    'status 2xx or 429': (r) => r.status >= 200 && r.status < 300 || r.status === 429,
    'rate_limit_headers': (r) => r.headers['X-RateLimit-Limit'] !== undefined,
  }) || errorRate.add(1);
  
  sleep(Math.random() * 2);
}

function weightedRandom(arr) {
  const total = arr.reduce((sum, o) => sum + o.weight, 0);
  let random = Math.random() * total;
  for (const o of arr) {
    random -= o.weight;
    if (random <= 0) return o;
  }
  return arr[arr.length - 1];
}
```

### 3.2 Database Load Tests

```python
# tests/load/test_database_concurrency.py
class TestDatabaseConcurrency:
    async def test_concurrent_rls_isolation(self, db_pool, user_ids):
        """100 concurrent users, verify no data leakage"""
        async def user_workflow(user_id):
            async with db_pool.acquire() as conn:
                async with conn.transaction():
                    await conn.execute("SELECT set_tenant_context($1)", user_id)
                    await conn.execute("""
                        INSERT INTO sources (user_id, type, title, status)
                        VALUES ($1, 'text', 'Concurrent test', 'ready')
                    """, user_id)
                    count = await conn.fetchval("SELECT COUNT(*) FROM sources")
                    assert count == 1
                    # Direct query should only return own data
                    all_sources = await conn.fetch("SELECT user_id FROM sources")
                    assert all(s['user_id'] == user_id for s in all_sources)
        
        await asyncio.gather(*[user_workflow(uid) for uid in user_ids])
    
    async def test_pgvector_under_load(self, db_pool, user_id):
        """50 concurrent vector searches"""
        async def search_workflow():
            async with db_pool.acquire() as conn:
                await conn.execute("SELECT set_tenant_context($1)", user_id)
                await conn.fetch("""
                    SELECT chunk_id FROM embeddings
                    ORDER BY embedding <=> $1::vector
                    LIMIT 10
                """, [0.1] * 1536)
        
        await asyncio.gather(*[search_workflow() for _ in range(50)])
    
    async def test_outbox_relay_throughput(self, db_pool):
        """Verify outbox relay processes 1000 jobs/min"""
        # Insert 1000 jobs, verify relay publishes to SQS within 30s
        pass
```

### 3.3 Performance Baselines (Must Pass)

| Metric | Target | Measurement |
|--------|--------|-------------|
| **API p95 latency** | < 800ms | k6 `http_req_duration` |
| **Vector search p95** | < 200ms | k6 custom metric |
| **FTS search p95** | < 100ms | k6 custom metric |
| **Hybrid search p95** | < 300ms | k6 custom metric |
| **Job processing p95** | < 3 min (60-min video) | Integration test |
| **RLS query overhead** | < 5% vs no RLS | Benchmark comparison |
| **Connection pool utilization** | < 80% | CloudWatch |
| **Error rate** | < 1% | k6 `http_req_failed` |
| **Rate limit accuracy** | 100% headers present | k6 check |

---

## 4. Runbooks (Operational Procedures)

### 4.1 Deployment Runbook

```markdown
# Deployment Runbook (Wave 0.9)

## Pre-Deployment Checklist
- [ ] All CI checks pass (unit, integration, contract, golden, security)
- [ ] Database migrations reviewed (backward-compatible, rollback scripts present)
- [ ] Feature flags configured for P1 features (visual_studio=false, application_coach=false)
- [ ] Secrets rotated (if scheduled)
- [ ] Staging deployed and smoke tested
- [ ] Rollback plan documented and tested

## Deployment Steps
1. **Tag Release**: `git tag -a v1.0.0 -m "MVP Release"`
2. **Build Images**: GitHub Actions builds multi-arch images, pushes to ECR
3. **Terraform Plan**: `terraform plan -var environment=production`
4. **Approval**: Manual approval in GitHub Actions
5. **Terraform Apply**: Deploys ECS services, RDS, Redis, ALB
6. **Database Migration**: `alembic upgrade head` (run as separate step)
7. **Health Checks**: Wait for ALB target groups healthy
8. **Smoke Tests**: Run critical path tests against production
9. **Monitor**: 30-min enhanced monitoring period
10. **Rollback Decision**: If error rate > 1% or p95 > 2s, rollback

## Rollback Procedure
1. `terraform apply -var image_tag=previous_tag` (ECS)
2. `alembic downgrade -1` (if migration applied)
3. Verify health checks pass
4. Post-incident review within 24h

## Rollback Triggers
- Error rate > 1% for 5 min
- p95 latency > 2s for 5 min
- RLS bypass detected (audit log alert)
- Data corruption detected
```

### 4.2 Incident Response Runbooks

#### 4.2.1 High API Latency (P1)

```markdown
# Runbook: High API Latency

## Symptoms
- CloudWatch alarm: API p95 > 800ms for 5 min
- User reports slow responses

## Triage (5 min)
1. Check CloudWatch: CPU, Memory, RDS connections, SQS depth
2. Check recent deployments (last 2h)
3. Check for runaway queries: `pg_stat_activity` where state='active' > 30s

## Common Causes & Fixes
| Cause | Detection | Fix |
|-------|-----------|-----|
| RDS CPU saturation | CPU > 80% | Scale up instance class; add read replica |
| Missing index | Slow query log | Add index; `EXPLAIN ANALYZE` |
| pgvector HNSW degradation | Vector search > 500ms | `REINDEX INDEX CONCURRENTLY idx_embeddings_hnsw` |
| Connection pool exhaustion | Pool usage > 90% | Increase pool size; fix connection leaks |
| SQS queue backlog | Depth > 1000 | Scale workers; check DLQ |

## Escalation
- If not resolved in 15 min → Page SRE Lead
- If data corruption suspected → Page Security Lead
```

#### 4.2.2 RLS Policy Bypass Detected (P0)

```markdown
# Runbook: RLS Bypass / Cross-Tenant Access

## Symptoms
- Audit log alert: `cross_tenant_attempt` event
- User reports seeing another user's data

## Immediate Actions (0-5 min)
1. **Revoke affected user's sessions**: `DELETE FROM sessions WHERE user_id = ?`
2. **Enable emergency RLS audit**: `ALTER TABLE sources SET (log_statement = 'all')`
3. **Isolate affected tenants**: Identify all users who accessed wrong data

## Investigation
1. Query `audit_logs` for all cross-tenant events in last 24h
2. Check connection pool middleware for context leakage
3. Verify `SET LOCAL` is used in all transaction paths

## Remediation
1. Deploy fix for root cause (middleware, worker, or raw SQL)
2. Force password reset for affected users
3. Notify affected users per DPDP 72h requirement
4. Post-incident review within 48h
```

#### 4.2.3 Payment Webhook Failures (P1)

```markdown
# Runbook: Payment Webhook Processing Failures

## Symptoms
- DLQ depth > 10 for payment webhooks
- Users report subscription not updating

## Triage
1. Check `processed_events` for recent Razorpay events
2. Check SQS DLQ for failed messages
3. Verify webhook secret hasn't rotated

## Common Fixes
| Issue | Fix |
|-------|-----|
| Signature verification failed | Update webhook secret in Secrets Manager; redeploy |
| Idempotency key collision | Clear `processed_events` for affected event_ids |
| Subscription state mismatch | Manual reconciliation via admin API |
| Network timeout | Increase webhook timeout; add retry |

## Prevention
- Webhook secret rotation procedure documented
- Automated test: daily webhook simulation
- Alert on DLQ depth > 5
```

### 4.3 Database Operations Runbooks

#### 4.3.1 pgvector Index Rebuild

```markdown
# Runbook: pgvector HNSW Index Rebuild

## When
- Quarterly maintenance
- Recall@10 drops > 5% from baseline
- Index fragmentation > 30%

## Procedure
1. **Schedule**: Low-traffic window (2-4 AM IST)
2. **Create new index concurrently**:
   ```sql
   CREATE INDEX CONCURRENTLY idx_embeddings_hnsw_new
   ON embeddings USING hnsw (embedding vector_cosine_ops)
   WITH (m = 16, ef_construction = 64);
   ```
3. **Verify**: `SELECT * FROM vector_index_stats WHERE indexrelid = 'idx_embeddings_hnsw_new'::regclass;`
4. **Swap**: 
   ```sql
   DROP INDEX CONCURRENTLY idx_embeddings_hnsw;
   ALTER INDEX idx_embeddings_hnsw_new RENAME TO idx_embeddings_hnsw;
   ```
5. **Validate**: Run golden retrieval eval suite
6. **Monitor**: 1-hour enhanced monitoring

## Rollback
- Keep old index until new verified (step 4)
- If issues: `DROP INDEX idx_embeddings_hnsw_new;`
```

#### 4.3.2 RDS Failover / PITR Recovery

```markdown
# Runbook: RDS Recovery (RPO ≤ 24h, RTO ≤ 4h)

## Point-in-Time Recovery (PITR)
1. Identify target timestamp (before corruption)
2. `aws rds restore-db-instance-to-point-in-time \
   --source-db-instance-id learnflow-prod \
   --target-db-instance-id learnflow-restored \
   --restore-time 2026-12-18T10:30:00Z`
3. Wait for restore (15-30 min)
4. Update Terraform/ECS to point to restored instance
4. Run migrations if needed
5. Smoke test

## Cross-Region Recovery (DR)
1. Restore from latest cross-region snapshot (S3 replication)
2. Update Route 53 to DR ALB
3. Verify data consistency
4. Failback procedure documented separately
```

---

## 5. Deployment Checklists

### 5.1 Pre-Launch Checklist (T-2 Weeks)

| Category | Item | Owner | Status |
|----------|------|-------|--------|
| **Code** | All CI gates green | Eng Lead | ☐ |
| **Code** | Feature flags: P1 features OFF | PM | ☐ |
| **Code** | Version tagged (v1.0.0) | Eng Lead | ☐ |
| **Infra** | Terraform plan reviewed | DevOps | ☐ |
| **Infra** | Production AWS account configured | DevOps | ☐ |
| **Infra** | Secrets in Secrets Manager | Security | ☐ |
| **Infra** | SSL certs valid (90+ days) | DevOps | ☐ |
| **DB** | Migrations reviewed + rollback scripts | Backend | ☐ |
| **DB** | pgvector index built | Backend | ☐ |
| **DB** | RLS policies verified | Security | ☐ |
| **Monitoring** | Dashboards created (API, DB, Jobs, Costs) | SRE | ☐ |
| **Monitoring** | Alerts configured (P0-P3) | SRE | ☐ |
| **Monitoring** | Log retention set (30d debug, 1y warn+) | SRE | ☐ |
| **Security** | Penetration test passed | Security | ☐ |
| **Security** | Vulnerability scan clean | Security | ☐ |
| **Compliance** | DPDP compliance matrix complete | Legal | ☐ |
| **Compliance** | ToS/Privacy Policy published | Legal | ☐ |
| **Compliance** | Grievance officer contact published | Legal | ☐ |
| **Compliance** | CERT-In process tested | Security | ☐ |
| **Billing** | Razorpay production account active | Finance | ☐ |
| **Billing** | Webhook endpoints registered | Backend | ☐ |
| **Billing** | Test transactions passing | QA | ☐ |
| **Email** | Transactional email provider configured | Backend | ☐ |
| **Email** | Templates tested (welcome, billing, alerts) | QA | ☐ |
| **Runbooks** | All runbooks reviewed + accessible | SRE | ☐ |
| **Runbooks** | On-call schedule published | SRE | ☐ |
| **Rollback** | Rollback tested in staging | DevOps | ☐ |

### 5.2 Launch Day Checklist (T-0)

| Time | Action | Owner | Verification |
|------|--------|-------|--------------|
| T-4h | Final Terraform plan review | DevOps | Plan shows no unexpected changes |
| T-3h | Deploy to production | DevOps | GitHub Actions: success |
| T-2h | Run migrations | Backend | `alembic upgrade head` success |
| T-90m | Health checks pass | SRE | ALB targets healthy, API /health 200 |
| T-60m | Smoke tests pass | QA | Critical journeys (A-D) work |
| T-30m | Enable monitoring alerts | SRE | PagerDuty/Slack alerts firing correctly |
| T-0 | **Launch** 🚀 | PM | Public DNS switched |
| T+15m | Error rate < 0.1% | SRE | CloudWatch dashboard |
| T+30m | p95 latency < 800ms | SRE | CloudWatch dashboard |
| T+1h | First real user signups | PM | Analytics dashboard |
| T+2h | Billing webhook test | Finance | Pro subscription created |
| T+4h | Post-launch review | All | No P0/P1 issues |

### 5.3 Post-Launch Checklist (T+1 Week)

| Category | Item | Target |
|----------|------|--------|
| **Reliability** | Error rate | < 0.1% |
| **Reliability** | p95 latency | < 800ms |
| **Reliability** | Uptime | > 99.5% |
| **Performance** | Job success rate | > 99% |
| **Performance** | Vector search p95 | < 200ms |
| **Security** | No RLS bypasses | 0 |
| **Security** | No vuln alerts | 0 critical/high |
| **Compliance** | DPDP breach readiness | Runbook tested |
| **Billing** | Webhook success rate | > 99.9% |
| **User** | Activation rate (Journey D) | > 40% |
| **User** | Time-to-first-value | < 5 min p50 |
| **Cost** | AWS bill | Within 120% of model |

---

## 6. CI/CD Pipeline Validation

### 6.1 Required Pipeline Stages

```yaml
# .github/workflows/ci.yml (validated in Wave 0.9)
stages:
  1. lint: ruff, mypy, bandit, checkov
  2. unit-tests: pytest tests/unit/ --cov=src --cov-fail-under=85
  3. golden-eval: pytest tests/golden/ (retrieval, fsrs, scheduling)
  4. integration-tests: pytest tests/integration/ (with postgres, redis)
  5. cross-tenant: pytest tests/cross_tenant/ --blocking
  6. contract-tests: pytest tests/contract/ (OpenAPI)
  7. migration-tests: alembic upgrade/downgrade/idempotent
  8. load-test: k6 (nightly, not blocking)
  9. security-scan: trivy image, dependency-check
  10. build: docker multi-arch, push to ECR
  11. deploy-staging: terraform apply (staging)
  11. smoke-tests: playwright critical journeys
  12. deploy-production: manual approval → terraform apply (prod)
```

### 6.2 Pipeline Quality Gates

| Gate | Threshold | Blocks |
|------|-----------|--------|
| Unit coverage (domain) | 100% | Merge |
| Unit coverage (repo) | 90% | Merge |
| Unit coverage (API) | 85% | Merge |
| Cross-tenant tests | 100% pass | Merge |
| Golden retrieval recall | > baseline - 5% | Merge |
| Golden FSRS | Matches reference | Merge |
| Golden scheduling | All constraints | Merge |
| Contract tests | 100% pass | Merge |
| Migration tests | Up/down/idempotent | Merge |
| Security scan | 0 critical/high | Merge |
| Smoke tests (staging) | 100% pass | Deploy prod |

---

## 7. Observability Dashboards (Required for Launch)

### 7.1 Dashboard Inventory

| Dashboard | Key Metrics | Refresh | Alerts |
|-----------|-------------|---------|--------|
| **API Health** | p50/p95/p99 latency, error rate, throughput, 4xx/5xx by endpoint | 1 min | p95 > 800ms, error rate > 1% |
| **Database** | CPU, memory, connections, replication lag, slow queries, pgvector index stats | 1 min | CPU > 80%, connections > 80% |
| **Job Queue** | Queue depth (ingest/ai), processing rate, DLQ depth, job duration p95 | 1 min | DLQ > 10, processing rate < 10/min |
| **Rate Limiting** | 429 rate by tier/endpoint, quota utilization, Redis latency | 1 min | 429 rate > 5% |
| **Retrieval Quality** | Recall@10 (daily eval), vector/fts latency, index size | 1 hour | Recall drop > 5% |
| **FSRS/Scheduler** | Review volume, interval distribution, mastery trends, reschedule rate | 1 hour | Anomaly detection |
| **Billing** | MRR, conversion, churn, webhook success, payment failures | 1 hour | Webhook failure > 1% |
| **Cost** | Daily AWS spend, per-service breakdown, projected monthly | 1 hour | > 120% budget |
| **Security** | RLS bypass attempts, auth failures, vuln scan results | 15 min | Any bypass, critical vuln |

### 7.2 Alerting Rules (CloudWatch)

```yaml
# Critical alerts (page immediately)
- APIErrorRateHigh: error_rate > 1% for 5m
- APILatencyHigh: p95 > 800ms for 5m
- RLS_Bypass: any cross_tenant_attempt event
- DLQ_Depth: dlq_depth > 10 for 5m
- WebhookFailure: payment_webhook_failure_rate > 1% for 10m
- RDS_CPU: cpu > 85% for 10m
- RDS_Connections: connections > 90% max for 5m

# Warning alerts (notify, don't page)
- RetrievalRecallDrop: recall@10 < baseline - 5%
- CostOverrun: daily_spend > 120% projected
- CertExpiry: ssl_cert_expires_in < 30d
- DiskSpace: rds_free_storage < 20%
```

---

## 8. Launch Readiness Sign-Off

### 8.1 Sign-Off Matrix

| Role | Name | Signature | Date | Comments |
|------|------|-----------|------|----------|
| **Engineering Lead** | | | | All CI gates green, tech debt documented |
| **Product Manager** | | | | MVP scope complete, launch metrics defined |
| **Security Lead** | | | | Pen test passed, RLS verified, runbooks ready |
| **DevOps/SRE Lead** | | | | Infra provisioned, monitoring live, rollback tested |
| **Legal/Compliance** | | | | DPDP/GDPR compliant, ToS published, CERT-In ready |
| **Finance** | | | | Razorpay live, pricing approved, cost model validated |
| **QA Lead** | | | | E2E journeys pass, golden evals baseline recorded |

### 8.2 Go/No-Go Criteria

| Criterion | Status | Notes |
|-----------|--------|-------|
| All P0/P1 bugs fixed | ☐ | Zero known critical/high bugs |
| CI pipeline green | ☐ | Including golden evals, cross-tenant |
| Staging smoke tests pass | ☐ | Journeys A-D verified |
| Rollback tested | ☐ | Within 15 min |
| Monitoring dashboards live | ☐ | All 9 dashboards |
| Alerts configured + tested | ☐ | PagerDuty integration verified |
| Runbooks accessible | ☐ | In Confluence/GitHub Wiki |
| On-call schedule published | ☐ | 24/7 coverage for launch week |
| Legal docs published | ☐ | ToS, Privacy, Cookie, Refund |
| Payment flow tested | ☐ | Razorpay sandbox + production test |
| Cost model validated | ☐ | Within 20% of projection |

---

## 9. Wave 0.9 Timeline (2 Weeks)

| Week | Focus | Deliverables |
|------|-------|--------------|
| **Week 1** | Golden Evaluations + Load Tests | Retrieval/FSRS/Scheduling baselines recorded, k6 suite passing, CI gates configured |
| **Week 2** | Runbooks + Checklists + Dashboards | All runbooks written, checklists reviewed, dashboards created, launch sign-off |

---

## 10. Acceptance Criteria for Wave 0.9

- [ ] Golden evaluation baselines recorded for retrieval (50+ queries), FSRS (200+ cases), scheduling (10+ constraints)
- [ ] k6 load test suite passes all thresholds (baseline, stress, spike)
- [ ] All runbooks written and reviewed (deployment, 5 incident types, 3 DB ops)
- [ ] Pre-launch, launch day, post-launch checklists complete
- [ ] CI/CD pipeline validated with all quality gates
- [ ] 9 observability dashboards created in CloudWatch
- [ ] Alerting rules configured and tested
- [ ] Launch readiness sign-off matrix complete
- [ ] Traceability matrix updated with Wave 0.9 columns
- [ ] Risk register updated with Wave 0.9 risks
- [ ] check-docs.ps1 extended for Wave 0.9 required docs

---

## 11. Traceability to Requirements

| NFR / FR | Wave 0.9 Coverage |
|----------|-------------------|
| NFR-1 (Performance) | Load tests, baselines, dashboards |
| NFR-3 (Availability) | Runbooks, RTO/RPO, failover procedures |
| NFR-4 (Security) | Pen test, RLS verification, incident runbooks |
| NFR-8 (Maintainability) | CI gates, coverage thresholds |
| NFR-9 (Testability) | Golden evals, cross-tenant gates, contract tests |
| NFR-11 (Observability) | Dashboards, alerts, tracing |
| NFR-12 (Recoverability) | PITR, DR, migration rollback procedures |
| FR-PL-4 (Metering) | Usage dashboards, billing alerts |
| FR-PL-9 (Admin) | Admin dashboard, job inspection |