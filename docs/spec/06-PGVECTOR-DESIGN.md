# 06 — LearnFlow AI — pgvector Integration Design

- **Status:** Wave 0.6 — Draft
- **Version:** 0.1
- **Dependencies:** ADR-003, ADR-005 (ModelGateway), D-033 (hybrid retrieval), 06-DATABASE-ERD.md, 06-DATABASE-SCHEMA.md
- **Open Decisions:** X2 (embedding model/dimensions)

## 1. Design Overview

pgvector provides vector similarity search within the same PostgreSQL instance that stores transactional data. This design covers:
- Embedding model selection and dimension strategy
- Index configuration (HNSW) for ANN search
- Hybrid retrieval integration (vector + FTS via RRF)
- Embedding versioning and re-embedding operations
- Performance considerations and monitoring

## 2. Embedding Model & Dimensions

### 2.1 Model Selection (Resolves X2)

| Candidate | Dimensions | Cost/1M tokens | Max Input | Notes |
|-----------|------------|----------------|-----------|-------|
| **text-embedding-3-small** | **1536** | $0.02 | 8191 | **Selected default** — cost/quality balance |
| text-embedding-3-large | 3072 | $0.13 | 8191 | Higher quality, 6.5x cost |
| text-embedding-ada-002 | 1536 | $0.10 | 8191 | Legacy, more expensive than 3-small |
| nomic-embed-text (Ollama) | 768 | Free (self-hosted) | 8192 | Requires GPU validation (X5) |

**Decision**: Start with `text-embedding-3-small` (1536 dims) via ModelGateway. Dimension is stored in `embedding_versions.dimension` and `embeddings.dimension` for future migration.

### 2.2 Dimension Strategy

- **Fixed dimension per embedding version**: All chunks in a version share the same dimension
- **Versioned migrations**: Changing models = new `embedding_versions` row + re-embedding job
- **No ALTER TABLE**: pgvector columns are created with the target dimension; version change = new column or new table partition (future)

```sql
-- Embedding column created with explicit dimension
embedding vector(1536) NOT NULL

-- Future model change: add new column or use embedding_versions to track
-- ALTER TABLE embeddings ADD COLUMN embedding_v2 vector(3072);
```

## 3. HNSW Index Configuration

### 3.1 Index Parameters

```sql
CREATE INDEX idx_embeddings_hnsw ON embeddings
USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);
```

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| **m** | 16 | Standard default; balances graph connectivity vs memory |
| **ef_construction** | 64 | Higher = better recall at build time, slower inserts |
| **Distance metric** | `vector_cosine_ops` | Cosine similarity (normalized vectors) per D-033 |

### 3.2 Query-Time Parameters

```sql
-- Set per-session for query tuning
SET hnsw.ef_search = 100;  -- Default 40; higher = better recall, slower
```

| Parameter | Default | Recommended Range | Notes |
|-----------|---------|-------------------|-------|
| `hnsw.ef_search` | 40 | 40–200 | Increase for higher recall @ cost of latency |
| `hnsw.ef_construction` | 64 | 64–128 | Build-time only; set in index definition |

### 3.3 Index Maintenance

- **Autovacuum**: Ensure `autovacuum_vacuum_scale_factor = 0.05` for embeddings table
- **Reindex**: Schedule monthly `REINDEX INDEX CONCURRENTLY idx_embeddings_hnsw` if fragmentation > 20%
- **Monitor**: `pg_stat_user_indexes` for `idx_scan`, `idx_tup_read`, `idx_tup_fetch`

## 4. Hybrid Retrieval Design (per D-033)

### 4.1 Retrieval Pipeline

```
User Query
    │
    ├─► ModelGateway.embed() ──► Vector Search (pgvector, k=60)
    │
    └─► FTS Query (tsvector) ──► Lexical Search (PostgreSQL FTS, k=60)
                │
                ▼
    Reciprocal Rank Fusion (RRF, k=60)
                │
                ▼
    Top-K Results (k=10 default)
                │
                ▼
    Optional: Cross-encoder Rerank (P1, X14)
```

### 4.2 RRF Implementation

```sql
-- RRF formula: score = Σ(1 / (rank_i + k)) where k=60
-- Implemented in application layer (RetrievalPort) not SQL for flexibility

-- Vector search (cosine similarity)
SELECT chunk_id, 1 - (embedding <=> $query_embedding) AS similarity
FROM embeddings e
JOIN source_chunks sc ON e.chunk_id = sc.id
WHERE sc.user_id = current_setting('app.current_user_id')::uuid
ORDER BY embedding <=> $query_embedding
LIMIT 60;

-- FTS search
SELECT chunk_id, ts_rank_cd(fts_vector, $fts_query) AS rank
FROM source_chunks
WHERE user_id = current_setting('app.current_user_id')::uuid
  AND fts_vector @@ $fts_query
ORDER BY rank DESC
LIMIT 60;
```

### 4.3 RRF Fusion (Application Layer)

```python
def reciprocal_rank_fusion(vector_results, fts_results, k=60, final_k=10):
    """
    vector_results: List[(chunk_id, score)] sorted by vector similarity desc
    fts_results: List[(chunk_id, score)] sorted by FTS rank desc
    """
    scores = defaultdict(float)
    
    for rank, (chunk_id, _) in enumerate(vector_results[:k]):
        scores[chunk_id] += 1.0 / (rank + 1 + k)
    
    for rank, (chunk_id, _) in enumerate(fts_results[:k]):
        scores[chunk_id] += 1.0 / (rank + 1 + k)
    
    # Sort by fused score
    fused = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    return [chunk_id for chunk_id, _ in fused[:final_k]]
```

## 5. Embedding Versioning & Re-embedding

### 5.1 Version Tracking

```sql
-- embedding_versions table (see schema)
-- Each version: model_id, dimension, distance_metric, hnsw_params, is_active
```

### 5.2 Re-embedding Job (Async)

```python
# Job type: "re_embed"
# Payload: {"from_version": 1, "to_version": 2, "batch_size": 100}

async def re_embed_job(payload):
    from_ver = payload["from_version"]
    to_ver = payload["to_version"]
    batch_size = payload.get("batch_size", 100)
    
    # Get chunks with embeddings in from_version but not to_version
    chunks = await get_chunks_needing_reembed(from_ver, to_ver, batch_size)
    
    for chunk in chunks:
        # Generate new embedding via ModelGateway
        new_embedding = await model_gateway.embed(chunk.content, model=to_ver_model)
        
        # Upsert to embeddings (new version tracked via embedding_versions)
        await upsert_embedding(chunk.id, new_embedding, to_ver)
        
        # Update source_chunks.embedding_id if needed
```

### 5.3 Migration Strategy

| Scenario | Approach |
|----------|----------|
| **Add new model** | Insert `embedding_versions` row, run re-embedding job, flip `is_active` |
| **Change dimension** | New `embedding_versions` row, new `embeddings` column or table partition |
| **Rollback** | Keep old version active; `is_active` flag controls which version RetrievalPort uses |

## 6. RetrievalPort Interface

```python
# src/domain/ports/retrieval_port.py
from abc import ABC, abstractmethod
from typing import List, Optional
from pydantic import BaseModel

class RetrievalResult(BaseModel):
    chunk_id: uuid.UUID
    content: str
    score: float
    source_id: uuid.UUID
    metadata: dict

class RetrievalPort(ABC):
    @abstractmethod
    async def hybrid_search(
        self,
        query: str,
        user_id: uuid.UUID,
        k: int = 10,
        vector_weight: float = 0.5,
        fts_weight: float = 0.5,
    ) -> List[RetrievalResult]:
        """Hybrid retrieval: vector + FTS fused by RRF."""
        ...

    @abstractmethod
    async def vector_search(
        self,
        query_embedding: List[float],
        user_id: uuid.UUID,
        k: int = 60,
    ) -> List[RetrievalResult]:
        """Pure vector similarity search."""
        ...

    @abstractmethod
    async def fts_search(
        self,
        query: str,
        user_id: uuid.UUID,
        k: int = 60,
    ) -> List[RetrievalResult]:
        """Pure full-text search."""
        ...

    @abstractmethod
    async def get_chunks_by_ids(
        self,
        chunk_ids: List[uuid.UUID],
        user_id: uuid.UUID,
    ) -> List[RetrievalResult]:
        """Fetch chunks by IDs (for RRF fusion)."""
        ...
```

## 7. Performance Targets & Monitoring

### 7.1 Latency Targets (NFR-1)

| Operation | p50 | p95 | p99 |
|-----------|-----|-----|-----|
| Vector search (k=60) | < 50ms | < 100ms | < 200ms |
| FTS search (k=60) | < 30ms | < 80ms | < 150ms |
| Hybrid (RRF) | < 80ms | < 150ms | < 300ms |
| Embedding generation (ModelGateway) | < 500ms | < 1000ms | < 2000ms |

### 7.2 Key Metrics

```sql
-- Index usage
SELECT * FROM pg_stat_user_indexes WHERE relname = 'embeddings';

-- Table bloat
SELECT schemaname, tablename, 
       pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) AS size,
       pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename) - pg_relation_size(schemaname||'.'||tablename)) AS bloat
FROM pg_tables WHERE tablename = 'embeddings';

-- HNSW index stats (pgvector 0.5.1+)
SELECT * FROM vector_index_stats WHERE indexrelid = 'idx_embeddings_hnsw'::regclass;
```

### 7.3 Alerting Rules

- **Index size growth**: Alert if embeddings table > 10GB (MVP scale: ~1M chunks × 1536 × 4 bytes ≈ 6GB + index)
- **Query latency**: p95 > 200ms for vector search
- **Index fragmentation**: `pg_stat_clear_snapshot()` + monitor `idx_tup_fetch / idx_tup_read` ratio

## 8. Cost Estimation (MVP)

| Component | Estimate (1,000 users, 100 concurrent) |
|-----------|----------------------------------------|
| Embeddings storage | ~2 GB (1M chunks × 1536 × 4 bytes) |
| HNSW index | ~1 GB (m=16, ef_construction=64) |
| RDS instance | db.r6g.xlarge (4 vCPU, 32 GB) — shared with OLTP |
| Embedding API calls | ~500K/month → ~$10/month (text-embedding-3-small) |

## 9. Testing Strategy

### 9.1 Unit Tests

- RRF fusion algorithm correctness (deterministic)
- RetrievalPort mock implementations
- Version migration logic

### 9.2 Golden Retrieval Evaluation

```python
# tests/retrieval/test_golden_set.py
GOLDEN_QUERIES = [
    {
        "query": "How does FSRS calculate stability?",
        "expected_chunk_ids": [...],  # Known relevant chunks
        "min_recall_at_10": 0.8,
    },
    # ... 50+ queries covering all domains
]

def test_retrieval_recall():
    for case in GOLDEN_QUERIES:
        results = await retrieval_port.hybrid_search(case["query"], test_user_id, k=10)
        found = set(r.chunk_id for r in results)
        expected = set(case["expected_chunk_ids"])
        recall = len(found & expected) / len(expected)
        assert recall >= case["min_recall_at_10"], f"Recall {recall:.2f} < {case['min_recall_at_10']}"
```

### 9.3 Load Tests

- Concurrent vector searches (100 users)
- Mixed OLTP + ANN workload
- pgvector index build time for 1M vectors

## 10. Operational Procedures

### 10.1 Adding New Embedding Model

1. Benchmark new model on golden evaluation set
2. Add `embedding_versions` row with `is_active=false`
3. Run re-embedding job (can be batched over days)
4. Validate recall on staging
5. Flip `is_active` to new version
6. Monitor latency/recall for 24h

### 10.2 Index Rebuild

```sql
-- Online rebuild (no downtime)
CREATE INDEX CONCURRENTLY idx_embeddings_hnsw_new 
ON embeddings USING hnsw (embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

DROP INDEX CONCURRENTLY idx_embeddings_hnsw;
ALTER INDEX idx_embeddings_hnsw_new RENAME TO idx_embeddings_hnsw;
```

### 10.3 Backup Considerations

- pgvector data included in standard pg_dump / RDS snapshots
- HNSW index rebuilt on restore (automatic)
- PITR covers vector data

## 11. Future Extensions (Post-MVP)

| Extension | Trigger | ADR Required |
|-----------|---------|--------------|
| Dedicated vector DB (Qdrant/Pinecone) | >10M chunks, recall/latency SLO breach | Yes (ADR-014 trigger) |
| Cross-encoder reranking | P1 quality requirement | Yes (new ADR) |
| Multi-vector per chunk (colBERT) | Advanced retrieval research | Yes |
| Quantization (binary/scalar) | Cost optimization at scale | Yes |