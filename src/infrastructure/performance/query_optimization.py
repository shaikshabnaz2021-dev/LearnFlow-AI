# LearnFlow AI - Query Optimization
# Database query optimization utilities and patterns

import asyncio
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass
from typing import Any, TypeVar

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.sql import Select

from src.shared import get_logger

try:
    from prometheus_client import Counter, Histogram
except ImportError:  # metrics are optional in local/dev environments

    class Histogram:  # type: ignore[no-redef]
        """No-op stand-in when prometheus_client is absent."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def time(self) -> Any:
            import contextlib

            return contextlib.nullcontext()

    class Counter:  # type: ignore[no-redef]
        """No-op stand-in when prometheus_client is absent."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def labels(self, **kwargs: Any) -> "Counter":
            return self

        def inc(self, amount: float = 1) -> None:
            pass


logger = get_logger("query_optimization")

T = TypeVar("T")

# Query performance metrics
QUERY_DURATION = Histogram(
    "db_query_duration_seconds",
    "Database query duration",
    ["operation", "table"],
    buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)

QUERY_COUNT = Counter(
    "db_queries_total", "Total database queries", ["operation", "table", "status"]
)

SLOW_QUERY_THRESHOLD = 0.5  # seconds


@dataclass
class QueryPlan:
    """Query execution plan analysis."""

    query: str
    plan: list[dict]
    execution_time_ms: float
    rows_returned: int
    rows_examined: int
    indexes_used: list[str]
    sequential_scans: int
    index_scans: int


class QueryOptimizer:
    """Query optimization utilities for PostgreSQL."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def analyze_query(self, query: Select) -> QueryPlan:
        """Analyze query execution plan."""
        # Get EXPLAIN ANALYZE output
        explain_query = text(
            f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {query.compile(compile_kwargs={'literal_binds': True})}"
        )

        result = await self.session.execute(explain_query)
        plan_data = result.scalar()

        if not plan_data:
            raise ValueError("No query plan returned")

        plan = plan_data[0]["Plan"]

        return QueryPlan(
            query=str(query),
            plan=[plan],
            execution_time_ms=plan.get("Actual Total Time", 0),
            rows_returned=plan.get("Actual Rows", 0),
            rows_examined=plan.get("Plan Rows", 0),
            indexes_used=self._extract_indexes(plan),
            sequential_scans=self._count_seq_scans(plan),
            index_scans=self._count_index_scans(plan),
        )

    def _extract_indexes(self, plan: dict) -> list[str]:
        """Extract index names from query plan."""
        indexes = []
        if "Index Name" in plan:
            indexes.append(plan["Index Name"])
        if "Plans" in plan:
            for subplan in plan["Plans"]:
                indexes.extend(self._extract_indexes(subplan))
        return indexes

    def _count_seq_scans(self, plan: dict) -> int:
        count = 0
        if plan.get("Node Type") == "Seq Scan":
            count += 1
        if "Plans" in plan:
            for subplan in plan["Plans"]:
                count += self._count_seq_scans(subplan)
        return count

    def _count_index_scans(self, plan: dict) -> int:
        count = 0
        if "Index" in plan.get("Node Type", ""):
            count += 1
        if "Plans" in plan:
            for subplan in plan["Plans"]:
                count += self._count_index_scans(subplan)
        return count

    async def get_slow_queries(self, threshold_ms: float = 500) -> list[dict]:
        """Get slow queries from pg_stat_statements."""
        query = text("""
            SELECT
                query,
                calls,
                total_exec_time,
                mean_exec_time,
                rows,
                100.0 * shared_blks_hit / nullif(shared_blks_hit + shared_blks_read, 0) AS hit_rate
            FROM pg_stat_statements
            WHERE mean_exec_time > :threshold
            ORDER BY mean_exec_time DESC
            LIMIT 20
        """)

        result = await self.session.execute(text(query), {"threshold": threshold_ms})
        return [dict(row) for row in result]

    async def get_missing_indexes(self) -> list[dict]:
        """Find tables with missing indexes on foreign keys."""
        query = text("""
            SELECT
                tc.table_name,
                kcu.column_name,
                tc.constraint_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
            AND NOT EXISTS (
                SELECT 1 FROM pg_indexes
                WHERE tablename = tc.table_name
                AND indexdef LIKE '%' || kcu.column_name || '%'
            )
        """)

        result = await self.session.execute(query)
        return [dict(row) for row in result]

    async def get_unused_indexes(self) -> list[dict]:
        """Find unused indexes."""
        query = text("""
            SELECT
                schemaname,
                tablename,
                indexname,
                idx_scan,
                pg_size_pretty(pg_relation_size(indexrelid)) as index_size
            FROM pg_stat_user_indexes
            WHERE idx_scan = 0
            AND schemaname = 'public'
            ORDER BY pg_relation_size(indexrelid) DESC
        """)

        result = await self.session.execute(query)
        return [dict(row) for row in result]

    async def get_table_stats(self) -> list[dict]:
        """Get table statistics for capacity planning."""
        query = text("""
            SELECT
                schemaname,
                tablename,
                n_live_tup as row_count,
                n_dead_tup as dead_tuples,
                pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) as total_size,
                pg_size_pretty(pg_relation_size(schemaname||'.'||tablename)) as table_size,
                pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename) - pg_relation_size(schemaname||'.'||tablename)) as index_size,
                last_vacuum,
                last_autovacuum,
                last_analyze,
                last_autoanalyze
            FROM pg_stat_user_tables
            WHERE schemaname = 'public'
            ORDER BY n_live_tup DESC
        """)

        result = await self.session.execute(query)
        return [dict(row) for row in result]


class QueryPerformanceMiddleware:
    """Middleware for automatic query performance monitoring."""

    def __init__(self, session_factory):
        self.session_factory = session_factory

    async def __call__(self, request, call_next):
        # This would be implemented as middleware
        # For now, providing the pattern
        pass


class QueryOptimizationService:
    """Service for query optimization recommendations."""

    def __init__(self, session: AsyncSession):
        self.optimizer = QueryOptimizer(session)

    async def get_optimization_report(self) -> dict[str, Any]:
        """Generate comprehensive optimization report."""
        slow_queries = await self.optimizer.get_slow_queries(500)
        missing_indexes = await self.optimizer.get_missing_indexes()
        unused_indexes = await self.optimizer.get_unused_indexes()
        table_stats = await self.optimizer.get_table_stats()

        return {
            "slow_queries": slow_queries,
            "missing_indexes": missing_indexes,
            "unused_indexes": unused_indexes,
            "table_stats": table_stats,
            "recommendations": self._generate_recommendations(
                slow_queries, missing_indexes, unused_indexes, table_stats
            ),
        }

    def _generate_recommendations(
        self,
        slow_queries: list[dict],
        missing_indexes: list[dict],
        unused_indexes: list[dict],
        table_stats: list[dict],
    ) -> list[dict]:
        recommendations = []

        # Slow queries
        for sq in slow_queries[:5]:
            recommendations.append(
                {
                    "type": "slow_query",
                    "priority": "high",
                    "query": sq["query"][:200],
                    "mean_time_ms": sq["mean_exec_time"],
                    "calls": sq["calls"],
                    "recommendation": "Add appropriate indexes or rewrite query",
                }
            )

        # Missing indexes
        for mi in missing_indexes[:10]:
            recommendations.append(
                {
                    "type": "missing_index",
                    "priority": "high",
                    "table": mi["table_name"],
                    "column": mi["column_name"],
                    "constraint": mi["constraint_name"],
                    "recommendation": f"Create index on {mi['table_name']}({mi['column_name']}) for foreign key",
                }
            )

        # Unused indexes
        for ui in unused_indexes[:5]:
            recommendations.append(
                {
                    "type": "unused_index",
                    "priority": "medium",
                    "table": ui["tablename"],
                    "index": ui["indexname"],
                    "size": ui["index_size"],
                    "recommendation": "Consider dropping unused index to save space and improve write performance",
                }
            )

        # Large tables without recent analyze
        for ts in table_stats[:10]:
            if ts["n_live_tup"] > 1_000_000 and not ts["last_autoanalyze"]:
                recommendations.append(
                    {
                        "type": "stale_stats",
                        "priority": "medium",
                        "table": ts["tablename"],
                        "rows": ts["n_live_tup"],
                        "recommendation": "Run ANALYZE to update table statistics for query planner",
                    }
                )

        return recommendations


# Query builder with optimization hints
class OptimizedQueryBuilder:
    """Query builder with optimization hints."""

    def __init__(self, session: AsyncSession):
        self.session = session

    def select_with_hints(
        self,
        model,
        *columns,
        use_index: str | None = None,
        join_type: str = "inner",
        **filters,
    ) -> Select:
        """Build select query with optimization hints."""
        query = select(*columns).select_from(model)

        if use_index:
            # PostgreSQL doesn't support FORCE INDEX directly
            # But we can use comment hints for pg_hint_plan extension
            pass

        for key, value in filters.items():
            if hasattr(model, key):
                query = query.where(getattr(model, key) == value)

        return query

    async def paginate(
        self,
        query: Select,
        page: int = 1,
        per_page: int = 20,
        cursor: str | None = None,
    ) -> tuple[list[Any], str | None]:
        """Cursor-based pagination (keyset pagination)."""
        if cursor:
            # Decode cursor
            import base64
            import json

            cursor_data = json.loads(base64.urlsafe_b64decode(cursor.encode()).decode())
            cursor_value = cursor_data["value"]
            cursor_field = cursor_data["field"]
            direction = cursor_data.get("direction", "next")

            column = getattr(query.column_descriptions[0]["entity"], cursor_field)
            if direction == "next":
                query = query.where(column > cursor_value)
            else:
                query = query.where(column < cursor_value)

        # Add ordering
        query = query.order_by(text(cursor_field + (" ASC" if direction == "next" else " DESC")))

        # Limit + 1 to detect has_more
        query = query.limit(per_page + 1)

        result = await self.session.execute(query)
        items = list(result.scalars().all())

        has_more = len(items) > per_page
        if has_more:
            items = items[:-1]

        # Encode next cursor
        next_cursor = None
        if has_more and items:
            last_item = items[-1]
            cursor_value = getattr(last_item, cursor_field)
            cursor_data = {
                "field": cursor_field,
                "value": str(cursor_value),
                "direction": "next",
            }
            import base64

            next_cursor = base64.urlsafe_b64encode(json.dumps(cursor_data).encode()).decode()

        return items, next_cursor


# Query result caching
class QueryResultCache:
    """Cache for query results with automatic invalidation."""

    def __init__(self, cache):
        self.cache = cache

    async def get_or_compute(
        self,
        key: str,
        query_fn: Callable,
        ttl: int = 300,
    ):
        """Get cached result or compute and cache."""
        cached = await self.cache.get(key)
        if cached is not None:
            return cached

        result = await query_fn()
        await self.cache.set(key, result, ttl=ttl)
        return result

    async def invalidate(self, pattern: str):
        """Invalidate cache by pattern."""
        await self.cache.invalidate_pattern(pattern)


# Connection pool optimization
class ConnectionPoolManager:
    """Manage database connection pool for optimal performance."""

    def __init__(self, engine):
        self.engine = engine

    def get_pool_status(self) -> dict:
        """Get connection pool statistics."""
        pool = self.engine.pool
        return {
            "size": pool.size(),
            "checked_in": pool.checkedin(),
            "checked_out": pool.checkedout(),
            "overflow": pool.overflow(),
            "invalid": pool.invalidated(),
        }

    def tune_for_workload(self, workload: str = "mixed"):
        """Tune pool settings for workload type."""
        configs = {
            "read_heavy": {"pool_size": 20, "max_overflow": 30},
            "write_heavy": {"pool_size": 10, "max_overflow": 10},
            "mixed": {"pool_size": 15, "max_overflow": 20},
            "burst": {"pool_size": 10, "max_overflow": 50},
        }

        config = configs.get(workload, configs["mixed"])
        # Would need to recreate engine with new pool settings
        logger.info("Pool tuning recommended", config=config)
        return config


# Read replica routing
class ReadReplicaRouter:
    """Route read queries to replicas, writes to primary."""

    def __init__(self, primary_session: AsyncSession, replica_sessions: list[AsyncSession]):
        self.primary = primary_session
        self.replicas = replica_sessions
        self._replica_index = 0

    def get_read_session(self) -> AsyncSession:
        """Get next replica session (round-robin)."""
        if not self.replicas:
            return self.primary
        session = self.replicas[self._replica_index % len(self.replicas)]
        self._replica_index = (self._replica_index + 1) % len(self.replicas)
        return session

    def get_write_session(self) -> AsyncSession:
        return self.primary

    async def execute_read(self, query, *args, **kwargs):
        """Execute read query on replica."""
        session = self.get_read_session()
        return await session.execute(query, *args, **kwargs)

    async def execute_write(self, query, *args, **kwargs):
        """Execute write query on primary."""
        return await self.primary.execute(query, *args, **kwargs)


# Prepared statement cache
class PreparedStatementCache:
    """Cache for prepared statements to avoid re-parsing."""

    def __init__(self):
        self._cache: dict[str, Any] = {}

    def get(self, query: str) -> Any | None:
        return self._cache.get(query)

    def set(self, query: str, statement: Any):
        if len(self._cache) > 1000:
            # Simple LRU eviction
            oldest = next(iter(self._cache))
            del self._cache[oldest]
        self._cache[query] = statement

    def clear(self):
        self._cache.clear()


# Query result streaming for large datasets
async def stream_query_results(
    session: AsyncSession,
    query: Select,
    batch_size: int = 1000,
) -> AsyncGenerator[list[Any], None]:
    """Stream query results in batches to avoid memory issues."""
    offset = 0
    while True:
        batch_query = query.limit(batch_size).offset(offset)
        result = await session.execute(query)
        rows = list(result.scalars().all())

        if not rows:
            break

        yield rows
        offset += batch_size

        if len(rows) < batch_size:
            break


# Example usage
async def example_optimized_query(session: AsyncSession):
    """Example of optimized query patterns."""
    # 1. Use selectinload for relationships (avoids N+1)
    from src.infrastructure.database.models import Source, SourceChunk

    query = (
        select(Source)
        .options(selectinload(Source.chunks).selectinload(SourceChunk.embeddings))
        .where(Source.user_id == "user-id")
    )

    # 2. Use select for specific columns only
    from src.infrastructure.database.models import Source

    stmt = select(Source.id, Source.title, Source.status).where(Source.user_id == "user-id")

    # 3. Use subquery for existence checks
    from sqlalchemy import exists

    from src.infrastructure.database.models import SourceChunk

    stmt = select(Source).where(exists().where(SourceChunk.source_id == Source.id))

    # 4. Use window functions for analytics
    from sqlalchemy import func

    from src.infrastructure.database.models import ReviewLog

    stmt = (
        select(
            ReviewLog.user_id,
            func.count().label("review_count"),
            func.avg(ReviewLog.rating).label("avg_rating"),
        )
        .group_by(ReviewLog.user_id)
        .having(func.count() > 10)
    )

    # 4. Use CTEs for complex queries
    from sqlalchemy import text

    cte = text("""
        WITH user_stats AS (
            SELECT user_id, count(*) as review_count
            FROM review_logs
            GROUP BY user_id
        )
        SELECT u.*, us.review_count
        FROM users u
        JOIN user_stats us ON u.id = us.user_id
    """)

    return "Query optimization patterns documented"


if __name__ == "__main__":
    import asyncio

    async def test():
        print("Query optimization utilities documented")

    asyncio.run(test())
