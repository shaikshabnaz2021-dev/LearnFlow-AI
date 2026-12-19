# LearnFlow AI - CloudWatch Metrics Publishing
# Custom metrics publishing for CloudWatch with structured dimensions

import asyncio
import contextlib
import functools
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import boto3
from botocore.config import Config

from src.shared import get_logger, settings

logger = get_logger("cloudwatch_metrics")


@dataclass
class MetricDatum:
    """Single metric data point."""

    name: str
    value: float | int
    unit: str = "Count"
    dimensions: dict[str, str] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    storage_resolution: int = 60  # 1-minute or 60-second


@dataclass
class MetricBatch:
    """Batch of metrics to publish."""

    namespace: str
    metrics: list[Any]  # List of MetricDatum
    timestamp: datetime = field(default_factory=datetime.utcnow)


class CloudWatchMetricsPublisher:
    """
    Async CloudWatch metrics publisher with batching and retry logic.
    """

    # CloudWatch limits
    MAX_BATCH_SIZE = 20  # Max metrics per PutMetricData call
    MAX_BATCH_SIZE_BYTES = 40 * 1024  # 40KB max payload
    MAX_RETRIES = 3
    RETRY_BASE_DELAY = 1.0  # seconds

    def __init__(self, namespace_prefix: str = "LearnFlow"):
        self.namespace_prefix = namespace_prefix
        self.client = boto3.client(
            "cloudwatch",
            region_name=settings.AWS_REGION,
            config=Config(
                retries={"max_attempts": 3, "mode": "adaptive"},
                connect_timeout=5,
                read_timeout=10,
            ),
        )
        self._buffer: list[MetricDatum] = []
        self._buffer_lock = asyncio.Lock()
        self._flush_task: asyncio.Task | None = None
        self._running = False

    async def start(self, flush_interval: int = 60):
        """Start background flush task."""
        self._running = True
        self._flush_task = asyncio.create_task(self._flush_loop(flush_interval))
        logger.info("CloudWatch metrics publisher started", interval=flush_interval)

    async def stop(self):
        """Stop publisher and flush remaining metrics."""
        self._running = False
        if self._flush_task:
            self._flush_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._flush_task
        await self.flush()
        logger.info("CloudWatch metrics publisher stopped")

    async def put_metric(
        self,
        name: str,
        value: float | int,
        unit: str = "Count",
        dimensions: dict[str, str] | None = None,
        namespace: str | None = None,
        storage_resolution: int = 60,
    ):
        """Add metric to buffer for async publishing."""
        MetricDatum(
            name=name,
            value=value,
            unit=unit,
            dimensions=dimensions or {},
            storage_resolution=storage_resolution,
        )

        namespace = namespace or f"LearnFlow/{self.namespace_prefix}"

        async with self._buffer_lock:
            self._buffer.append(
                MetricDatum(
                    name=name,
                    value=value,
                    unit=unit,
                    dimensions=dimensions or {},
                    storage_resolution=storage_resolution,
                )
            )
            # Store namespace separately
            self._buffer[-1].__dict__["_namespace"] = namespace

    async def put_metrics_batch(self, metrics: list[dict[str, Any]], namespace: str | None = None):
        """Add multiple metrics at once."""
        namespace = namespace or f"LearnFlow/{self.namespace_prefix}"

        async with self._buffer_lock:
            for m in metrics:
                self._buffer.append(
                    MetricDatum(
                        name=m["name"],
                        value=m["value"],
                        unit=m.get("unit", "Count"),
                        dimensions=m.get("dimensions", {}),
                        storage_resolution=m.get("storage_resolution", 60),
                    )
                )
                self._buffer[-1].__dict__["_namespace"] = namespace

    async def flush(self):
        """Flush buffered metrics to CloudWatch."""
        async with self._buffer_lock:
            if not self._buffer:
                return

            # Group by namespace
            by_namespace: dict[str, list[MetricDatum]] = {}
            for metric in self._buffer:
                ns = getattr(metric, "_namespace", f"LearnFlow/{self.namespace_prefix}")
                if ns not in by_namespace:
                    by_namespace[ns] = []
                by_namespace[ns].append(metric)

            self._buffer.clear()

        # Publish each namespace
        for namespace, metrics in by_namespace.items():
            await self._publish_namespace(namespace, metrics)

    async def _publish_namespace(self, namespace: str, metrics: list[MetricDatum]):
        """Publish metrics for a single namespace."""
        # Split into batches of MAX_BATCH_SIZE
        for i in range(0, len(metrics), self.MAX_BATCH_SIZE):
            batch = metrics[i : i + self.MAX_BATCH_SIZE]
            await self._put_metric_data(namespace, batch)

    async def _put_metric_data(self, namespace: str, metrics: list[MetricDatum]):
        """Put metric data to CloudWatch with retry."""
        metric_data = []
        for m in metrics:
            datum = {
                "MetricName": m.name,
                "Value": m.value,
                "Unit": m.unit,
                "StorageResolution": m.storage_resolution,
            }
            if m.dimensions:
                datum["Dimensions"] = [{"Name": k, "Value": v} for k, v in m.dimensions.items()]
            if m.timestamp:
                datum["Timestamp"] = m.timestamp
            metric_data.append(datum)

        for attempt in range(self.MAX_RETRIES):
            try:
                await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self.client.put_metric_data(
                        Namespace=namespace,
                        MetricData=metric_data,
                    ),
                )
                logger.debug(
                    "Published metrics to CloudWatch", namespace=namespace, count=len(metrics)
                )
                return
            except Exception as e:
                if attempt == 2:  # Last attempt
                    logger.error(
                        "Failed to publish metrics to CloudWatch", namespace=namespace, error=str(e)
                    )
                    raise
                delay = self.RETRY_BASE_DELAY * (2**attempt)
                logger.warning(
                    "CloudWatch publish failed, retrying", attempt=attempt + 1, error=str(e)
                )
                await asyncio.sleep(delay)

    async def _flush_loop(self, interval: int):
        """Background flush loop."""
        while self._running:
            try:
                await asyncio.sleep(interval)
                if self._running:
                    await self.flush()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Metrics flush loop error", error=str(e))
                await asyncio.sleep(5)  # Back off on error


# High-level metric recording helpers
class MetricsRecorder:
    """High-level metrics recording for LearnFlow services."""

    def __init__(self, publisher: CloudWatchMetricsPublisher):
        self.publisher = publisher

    # API Metrics
    async def record_api_request(
        self,
        endpoint: str,
        method: str,
        status_code: int,
        duration_ms: int,
        user_id: str | None = None,
    ):
        """Record API request metrics."""
        dimensions = {"Endpoint": endpoint, "Method": "GET"}
        if status_code >= 400:
            dimensions["StatusClass"] = "4xx" if status_code < 500 else "5xx"
        else:
            dimensions["StatusClass"] = "2xx"

        await self.publisher.put_metrics_batch(
            [
                {"name": "RequestCount", "value": 1, "dimensions": dimensions},
                {
                    "name": "Latency",
                    "value": duration_ms,
                    "unit": "Milliseconds",
                    "dimensions": dimensions,
                },
            ],
            namespace="LearnFlow/API",
        )

    async def record_api_error(self, endpoint: str, error_type: str):
        """Record API error."""
        await self.publisher.put_metric(
            name="ErrorCount",
            value=1,
            dimensions={"Endpoint": "api", "ErrorType": error_type},
            namespace="LearnFlow/API",
        )

    # Database Metrics
    async def record_db_query(self, query_type: str, duration_ms: int, success: bool = True):
        """Record database query metrics."""
        await self.publisher.put_metrics_batch(
            [
                {
                    "name": "QueryCount",
                    "value": 1,
                    "dimensions": {"QueryType": query_type, "Success": str(success)},
                },
                {
                    "name": "QueryLatency",
                    "value": duration_ms,
                    "unit": "Milliseconds",
                    "dimensions": {"QueryType": query_type},
                },
            ],
            namespace="LearnFlow/Database",
        )

    async def record_rls_bypass_attempt(self, table: str):
        """Record RLS bypass attempt (security)."""
        await self.publisher.put_metric(
            name="RLSBypassAttempts",
            value=1,
            dimensions={"Table": table},
            namespace="LearnFlow/Database",
        )

    # Retrieval Metrics
    async def record_retrieval(
        self,
        query_type: str,  # hybrid, vector, fts
        duration_ms: int,
        results_count: int,
        recall_at_10: float | None = None,
    ):
        """Record retrieval quality metrics."""
        dims = {"QueryType": query_type}
        metrics = [
            {"name": "RetrievalCount", "value": 1, "dimensions": dims},
            {
                "name": "RetrievalLatency",
                "value": duration_ms,
                "unit": "Milliseconds",
                "dimensions": dims,
            },
            {"name": "ResultsCount", "value": results_count, "dimensions": dims},
        ]
        if recall_at_10 is not None:
            metrics.append({"name": "RecallAt10", "value": recall_at_10, "dimensions": dims})
        await self.publisher.put_metrics_batch(metrics, namespace="LearnFlow/Retrieval")

    # Job Queue Metrics
    async def record_job_started(self, job_type: str, queue: str):
        """Record job started."""
        await self.publisher.put_metric(
            name="JobsStarted",
            value=1,
            dimensions={"JobType": job_type, "Queue": queue},
            namespace="LearnFlow/Jobs",
        )

    async def record_job_completed(self, job_type: str, duration_ms: int, success: bool):
        """Record job completion."""
        dims = {"JobType": job_type, "Success": str(success)}
        await self.publisher.put_metrics_batch(
            [
                {"name": "JobsCompleted", "value": 1, "dimensions": dims},
                {
                    "name": "JobDuration",
                    "value": duration_ms,
                    "unit": "Milliseconds",
                    "dimensions": dims,
                },
            ],
            namespace="LearnFlow/Jobs",
        )

    async def record_dlq_depth(self, queue: str, depth: int):
        """Record DLQ depth."""
        await self.publisher.put_metric(
            name="DLQDepth",
            value=depth,
            dimensions={"Queue": queue},
            namespace="LearnFlow/Jobs",
        )

    # Rate Limiting Metrics
    async def record_rate_limit_check(
        self, tier: str, endpoint: str, allowed: bool, remaining: int
    ):
        """Record rate limit check."""
        await self.publisher.put_metrics_batch(
            [
                {
                    "name": "RateLimitChecks",
                    "value": 1,
                    "dimensions": {"Tier": tier, "Endpoint": "endpoint", "Allowed": str(allowed)},
                },
                {
                    "name": "RateLimitRemaining",
                    "value": remaining,
                    "dimensions": {"Tier": tier, "Endpoint": "endpoint"},
                },
            ],
            namespace="LearnFlow/RateLimit",
        )

    async def record_quota_exhausted(self, user_tier: str, resource: str):
        """Record quota exhaustion."""
        await self.publisher.put_metric(
            name="QuotaExhausted",
            value=1,
            dimensions={"Tier": user_tier, "Resource": resource},
            namespace="LearnFlow/RateLimit",
        )

    # Retrieval Quality Metrics
    async def record_retrieval_quality(self, recall_at_10: float, query_domain: str):
        """Record retrieval quality for golden evaluation."""
        await self.publisher.put_metric(
            name="RecallAt10",
            value=recall_at_10,
            dimensions={"Domain": query_domain},
            namespace="LearnFlow/Retrieval",
        )

    async def record_golden_eval_result(self, query_id: str, recall: float, baseline: float):
        """Record golden evaluation result."""
        await self.publisher.put_metrics_batch(
            [
                {"name": "GoldenRecall", "value": recall, "dimensions": {"QueryID": query_id}},
                {"name": "GoldenBaseline", "value": baseline, "dimensions": {"QueryID": query_id}},
                {
                    "name": "RecallRegression",
                    "value": max(0, baseline - recall),
                    "dimensions": {"QueryID": query_id},
                },
            ],
            namespace="LearnFlow/Retrieval",
        )

    # FSRS Metrics
    async def record_fsrs_review(
        self, rating: int, stability: float, difficulty: float, interval_days: int
    ):
        """Record FSRS review metrics."""
        await self.publisher.put_metrics_batch(
            [
                {"name": "ReviewRating", "value": rating, "dimensions": {"Rating": str(rating)}},
                {"name": "Stability", "value": stability, "dimensions": {}},
                {"name": "Difficulty", "value": difficulty, "dimensions": {}},
                {"name": "IntervalDays", "value": interval_days, "dimensions": {}},
            ],
            namespace="LearnFlow/FSRS",
        )

    async def record_scheduler_metrics(
        self, adherence_rate: float, reschedule_rate: float, missed_sessions: int
    ):
        """Record Study Coach scheduler metrics."""
        await self.publisher.put_metrics_batch(
            [
                {"name": "PlanAdherence", "value": adherence_rate, "dimensions": {}},
                {"name": "RescheduleRate", "value": reschedule_rate, "dimensions": {}},
                {"name": "MissedSessions", "value": missed_sessions, "dimensions": {}},
            ],
            namespace="LearnFlow/Scheduler",
        )

    # Billing Metrics
    async def record_webhook(self, provider: str, event_type: str, success: bool, latency_ms: int):
        """Record webhook processing metrics."""
        dims = {"Provider": provider, "EventType": "event_type", "Success": str(success)}
        await self.publisher.put_metrics_batch(
            [
                {"name": "WebhookCount", "value": 1, "dimensions": dims},
                {
                    "name": "WebhookLatency",
                    "value": "latency_ms",
                    "unit": "Milliseconds",
                    "dimensions": dims,
                },
            ],
            namespace="LearnFlow/Billing",
        )

    async def record_subscription_event(self, event_type: str, plan: str):
        """Record subscription lifecycle events."""
        await self.publisher.put_metric(
            name="SubscriptionEvents",
            value=1,
            dimensions={"EventType": event_type, "Plan": plan},
            namespace="LearnFlow/Billing",
        )

    async def record_usage(self, metric_name: str, count: int, tier: str):
        """Record usage metering."""
        await self.publisher.put_metric(
            name=metric_name,
            value=count,
            dimensions={"Tier": tier},
            namespace="LearnFlow/Usage",
        )

    # Cost Metrics
    async def record_llm_cost(
        self, model: str, input_tokens: int, output_tokens: int, cost_usd: float, user_id: str
    ):
        """Record LLM API cost."""
        dims = {"Model": model, "UserID": "user_id"}
        await self.publisher.put_metrics_batch(
            [
                {"name": "LLMInputTokens", "value": input_tokens, "dimensions": dims},
                {"name": "LLMOutputTokens", "value": output_tokens, "dimensions": dims},
                {"name": "LLMCostUSD", "value": cost_usd, "dimensions": dims},
            ],
            namespace="LearnFlow/Cost",
        )

    async def record_aws_cost(self, service: str, cost_usd: float):
        """Record AWS service cost."""
        await self.publisher.put_metric(
            name="AWSCost",
            value=cost_usd,
            dimensions={"Service": "service"},
            namespace="LearnFlow/Cost",
        )


# Global instances
_metrics_publisher: CloudWatchMetricsPublisher | None = None
_metrics_recorder: MetricsRecorder | None = None


def get_metrics_publisher() -> CloudWatchMetricsPublisher:
    """Get or create metrics publisher."""
    global _metrics_publisher
    if _metrics_publisher is None:
        _metrics_publisher = CloudWatchMetricsPublisher()
    return _metrics_publisher


def get_metrics_recorder() -> MetricsRecorder:
    """Get or create metrics recorder."""
    global _metrics_recorder
    if _metrics_recorder is None:
        _metrics_recorder = MetricsRecorder(get_metrics_publisher())
    return _metrics_recorder


async def init_metrics(flush_interval: int = 60):
    """Initialize metrics system."""
    publisher = get_metrics_publisher()
    await publisher.start(flush_interval)
    logger.info("Metrics system initialized")


async def shutdown_metrics():
    """Shutdown metrics system."""
    publisher = get_metrics_publisher()
    await publisher.stop()
    logger.info("Metrics system shutdown")


# Context manager for timing
class TimedOperation:
    """Context manager for timing operations and recording metrics."""

    def __init__(
        self, recorder: MetricsRecorder, metric_name: str, dimensions: dict[str, str] | None = None
    ):
        self.recorder = recorder
        self.metric_name = metric_name
        self.dimensions = dimensions or {}
        self.start_time = None

    async def __aenter__(self):
        self.start_time = time.time()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        duration_ms = int((time.time() - self.start_time) * 1000)
        success = exc_type is None
        dims = {**self.dimensions, "Success": str(success)}
        await self.publisher.put_metrics_batch(
            [
                {"name": self.metric_name, "value": 1, "dimensions": dims},
                {
                    "name": f"{self.metric_name}Latency",
                    "value": duration_ms,
                    "unit": "Milliseconds",
                    "dimensions": dims,
                },
            ],
            namespace="LearnFlow/Operations",
        )


# Decorator for timing functions
def timed(metric_name: str, dimensions: dict[str, str] | None = None):
    """Decorator to time async functions and record metrics."""

    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            recorder = get_metrics_recorder()
            start = time.time()
            try:
                result = await func(*args, **kwargs)
                duration_ms = int((time.time() - start) * 1000)
                await recorder.publisher.put_metrics_batch(
                    [
                        {
                            "name": metric_name,
                            "value": 1,
                            "dimensions": {**dimensions, "Success": "true"},
                        },
                        {
                            "name": f"{metric_name}Latency",
                            "value": duration_ms,
                            "unit": "Milliseconds",
                            "dimensions": dimensions,
                        },
                    ],
                    namespace="LearnFlow/Operations",
                )
                return result
            except Exception:
                duration_ms = int((time.time() - start) * 1000)
                await recorder.publisher.put_metrics_batch(
                    [
                        {
                            "name": metric_name,
                            "value": 1,
                            "dimensions": {**dimensions, "Success": "false"},
                        },
                        {
                            "name": f"{metric_name}Latency",
                            "value": duration_ms,
                            "unit": "Milliseconds",
                            "dimensions": dimensions,
                        },
                    ],
                    namespace="LearnFlow/Operations",
                )
                raise

        return wrapper

    return decorator


if __name__ == "__main__":
    import asyncio

    async def test():
        publisher = CloudWatchMetricsPublisher("Test")
        await publisher.start(10)

        recorder = MetricsRecorder(publisher)

        # Test API metrics
        await recorder.record_api_request("/api/v1/sources", "GET", 200, 150)

        # Test DB metrics
        await recorder.record_db_query("SELECT", 45, True)

        # Test retrieval
        await recorder.record_retrieval("hybrid", 120, 10, 0.85)

        # Test job
        await recorder.record_job_started("generate_notes", "ai-queue")
        await asyncio.sleep(0.1)
        await recorder.record_job_completed("generate_notes", 5000, True)

        # Flush and stop
        await publisher.flush()
        await publisher.stop()
        print("Metrics test completed!")

    asyncio.run(test())
