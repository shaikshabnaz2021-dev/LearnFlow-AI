# LearnFlow AI - Observability Dashboards
# CloudWatch dashboard definitions as code (Infrastructure as Code)

import json
from typing import Any


def generate_api_health_dashboard() -> dict[str, Any]:
    """Generate API Health dashboard configuration."""
    return {
        "dashboardName": "LearnFlow-API-Health",
        "dashboardBody": json.dumps(
            {
                "widgets": [
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "AWS/ApplicationELB",
                                    "RequestCount",
                                    "TargetGroup",
                                    "learnflow-api-tg",
                                    {"stat": "Sum", "period": 60},
                                ],
                                [".", "HTTPCode_Target_2XX_Count", ".", ".", {"stat": "Sum"}],
                                [".", "HTTPCode_Target_4XX_Count", ".", ".", {"stat": "Sum"}],
                                [".", "HTTPCode_Target_5XX_Count", ".", ".", {"stat": "Sum"}],
                            ],
                            "view": "timeSeries",
                            "stacked": False,
                            "region": "ap-south-1",
                            "title": "API Request Volume & Status Codes",
                            "period": 300,
                            "yAxis": {"left": {"label": "Count"}},
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "AWS/ApplicationELB",
                                    "TargetResponseTime",
                                    "TargetGroup",
                                    "learnflow-api-tg",
                                    {"stat": "p50"},
                                ],
                                [".", "TargetResponseTime", ".", ".", {"stat": "p95"}],
                                [".", "TargetResponseTime", ".", ".", {"stat": "p99"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "API Latency (p50, p95, p99)",
                            "period": 60,
                            "yAxis": {"left": {"label": "Milliseconds"}},
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/API",
                                    "RequestDuration",
                                    "Endpoint",
                                    "/api/v1/sources",
                                    {"stat": "p95"},
                                ],
                                [
                                    ".",
                                    "RequestDuration",
                                    ".",
                                    "/api/v1/memory/cards/due",
                                    {"stat": "p95"},
                                ],
                                [
                                    ".",
                                    "RequestDuration",
                                    ".",
                                    "/api/v1/plans/today",
                                    {"stat": "p95"},
                                ],
                                [
                                    ".",
                                    "RequestDuration",
                                    ".",
                                    "/api/v1/analytics/dashboard",
                                    {"stat": "p95"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Per-Endpoint p95 Latency",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/API",
                                    "ErrorRate",
                                    "Endpoint",
                                    "/api/v1/sources",
                                    {"stat": "Average"},
                                ],
                                [
                                    ".",
                                    "ErrorRate",
                                    ".",
                                    "/api/v1/memory/cards/due",
                                    {"stat": "Average"},
                                ],
                                [".", "ErrorRate", ".", "/api/v1/plans/today", {"stat": "Average"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Per-Endpoint Error Rate",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 12,
                        "width": 24,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "AWS/ECS",
                                    "CPUUtilization",
                                    "ServiceName",
                                    "learnflow-api",
                                    {"stat": "Average"},
                                ],
                                [
                                    "AWS/ECS",
                                    "MemoryUtilization",
                                    "ServiceName",
                                    "learnflow-api",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "API Service Resource Utilization",
                            "period": 300,
                        },
                    },
                ]
            }
        ),
    }


def generate_database_dashboard() -> dict[str, Any]:
    """Generate Database dashboard configuration."""
    return {
        "dashboardName": "LearnFlow-Database",
        "dashboardBody": json.dumps(
            {
                "widgets": [
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "AWS/RDS",
                                    "CPUUtilization",
                                    "DBInstanceIdentifier",
                                    "learnflow-db",
                                    {"stat": "Average"},
                                ],
                                [
                                    "AWS/RDS",
                                    "DatabaseConnections",
                                    "DBInstanceIdentifier",
                                    "learnflow-db",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "RDS CPU & Connections",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "AWS/RDS",
                                    "ReadLatency",
                                    "DBInstanceIdentifier",
                                    "learnflow-db",
                                    {"stat": "p95"},
                                ],
                                [
                                    "AWS/RDS",
                                    "WriteLatency",
                                    "DBInstanceIdentifier",
                                    "learnflow-db",
                                    {"stat": "p95"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "RDS Read/Write Latency (p95)",
                            "period": 60,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "AWS/RDS",
                                    "FreeStorageSpace",
                                    "DBInstanceIdentifier",
                                    "learnflow-db",
                                    {"stat": "Minimum"},
                                ],
                                [
                                    "AWS/RDS",
                                    "FreeableMemory",
                                    "DBInstanceIdentifier",
                                    "learnflow-db",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "RDS Storage & Memory",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Database",
                                    "VectorSearchLatency",
                                    "Operation",
                                    "search",
                                    {"stat": "p95"},
                                ],
                                [
                                    "LearnFlow/Database",
                                    "FTSLatency",
                                    "Operation",
                                    "search",
                                    {"stat": "p95"},
                                ],
                                [
                                    "LearnFlow/Database",
                                    "HybridSearchLatency",
                                    "Operation",
                                    "search",
                                    {"stat": "p95"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "pgvector Search Latency (p95)",
                            "period": 60,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 12,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Database",
                                    "RLSBypassAttempts",
                                    "Table",
                                    "sources",
                                    {"stat": "Sum"},
                                ],
                                [".", "RLSBypassAttempts", ".", "memory_cards", {"stat": "Sum"}],
                                [".", "RLSBypassAttempts", ".", "jobs", {"stat": "Sum"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "RLS Bypass Attempts (Security)",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 12,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Database",
                                    "MigrationStatus",
                                    "Operation",
                                    "upgrade",
                                    {"stat": "Sum"},
                                ],
                                [".", "MigrationStatus", ".", "downgrade", {"stat": "Sum"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Migration Activity",
                            "period": 3600,
                        },
                    },
                ]
            }
        ),
    }


def generate_job_queue_dashboard() -> dict[str, Any]:
    """Generate Job Queue dashboard configuration."""
    return {
        "dashboardName": "LearnFlow-Job-Queue",
        "dashboardBody": json.dumps(
            {
                "widgets": [
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Jobs",
                                    "QueueDepth",
                                    "Queue",
                                    "ingest-queue",
                                    {"stat": "Maximum"},
                                ],
                                [
                                    "LearnFlow/Jobs",
                                    "QueueDepth",
                                    "Queue",
                                    "ai-queue",
                                    {"stat": "Maximum"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Job Queue Depth",
                            "period": 60,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Jobs",
                                    "ProcessingRate",
                                    "JobType",
                                    "ingest_extract",
                                    {"stat": "Sum"},
                                ],
                                [
                                    "LearnFlow/Jobs",
                                    "ProcessingRate",
                                    "JobType",
                                    "generate_notes",
                                    {"stat": "Sum"},
                                ],
                                [
                                    "LearnFlow/Jobs",
                                    "ProcessingRate",
                                    "JobType",
                                    "generate_cards",
                                    {"stat": "Sum"},
                                ],
                                [
                                    "LearnFlow/Jobs",
                                    "ProcessingRate",
                                    "JobType",
                                    "generate_mindmap",
                                    {"stat": "Sum"},
                                ],
                                [
                                    "LearnFlow/Jobs",
                                    "ProcessingRate",
                                    "JobType",
                                    "generate_exercise",
                                    {"stat": "Sum"},
                                ],
                            ],
                            "view": "timeSeries",
                            "stacked": True,
                            "region": "ap-south-1",
                            "title": "Job Processing Rate by Type",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Jobs",
                                    "JobDuration",
                                    "JobType",
                                    "ingest_extract",
                                    {"stat": "p95"},
                                ],
                                [
                                    "LearnFlow/Jobs",
                                    "JobDuration",
                                    "JobType",
                                    "generate_notes",
                                    {"stat": "p95"},
                                ],
                                [
                                    "LearnFlow/Jobs",
                                    "JobDuration",
                                    "JobType",
                                    "generate_cards",
                                    {"stat": "p95"},
                                ],
                                [
                                    "LearnFlow/Jobs",
                                    "JobDuration",
                                    "JobType",
                                    "generate_exercise",
                                    {"stat": "p95"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Job Duration p95 by Type",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Jobs",
                                    "SuccessRate",
                                    "JobType",
                                    "ingest_extract",
                                    {"stat": "Average"},
                                ],
                                [".", "SuccessRate", ".", "generate_notes", {"stat": "Average"}],
                                [".", "SuccessRate", ".", "generate_cards", {"stat": "Average"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Job Success Rate by Type",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 12,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Jobs",
                                    "DLQDepth",
                                    "Queue",
                                    "ingest-queue-dlq",
                                    {"stat": "Maximum"},
                                ],
                                [".", "DLQDepth", ".", "ai-queue-dlq", {"stat": "Maximum"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Dead Letter Queue Depth",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 12,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Jobs",
                                    "OutboxLag",
                                    "Metric",
                                    "unsent_events",
                                    {"stat": "Maximum"},
                                ],
                                [
                                    "LearnFlow/Jobs",
                                    "OutboxEventsProcessed",
                                    "Metric",
                                    "processed",
                                    {"stat": "Sum"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Outbox Relay Health",
                            "period": 60,
                        },
                    },
                ]
            }
        ),
    }


def generate_rate_limiting_dashboard() -> dict[str, Any]:
    """Generate Rate Limiting dashboard configuration."""
    return {
        "dashboardName": "LearnFlow-Rate-Limiting",
        "dashboardBody": json.dumps(
            {
                "widgets": [
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/RateLimit",
                                    "RequestsTotal",
                                    "Tier",
                                    "free",
                                    {"stat": "Sum"},
                                ],
                                [
                                    "LearnFlow/RateLimit",
                                    "RequestsTotal",
                                    "Tier",
                                    "pro",
                                    {"stat": "Sum"},
                                ],
                            ],
                            "view": "timeSeries",
                            "stacked": True,
                            "region": "ap-south-1",
                            "title": "API Requests by Tier",
                            "period": 60,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/RateLimit",
                                    "LimitExceeded",
                                    "Tier",
                                    "free",
                                    {"stat": "Sum"},
                                ],
                                [
                                    "LearnFlow/RateLimit",
                                    "LimitExceeded",
                                    "Tier",
                                    "pro",
                                    {"stat": "Sum"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Rate Limit Exceeded (429) by Tier",
                            "period": 60,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/RateLimit",
                                    "RemainingRequests",
                                    "Endpoint",
                                    "/api/v1/sources",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/RateLimit",
                                    "RemainingRequests",
                                    "Endpoint",
                                    "/api/v1/memory/cards/due",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/RateLimit",
                                    "RemainingRequests",
                                    "Endpoint",
                                    "/api/v1/plans/today",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Rate Limit Remaining by Endpoint",
                            "period": 60,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/RateLimit",
                                    "UsageQuota",
                                    "Type",
                                    "ai_note_generations",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/RateLimit",
                                    "UsageQuota",
                                    "Type",
                                    "mind_maps_generated",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/RateLimit",
                                    "UsageQuota",
                                    "Type",
                                    "application_exercises",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "AI Generation Quota Utilization",
                            "period": 300,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 12,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/RateLimit",
                                    "ProviderRateLimit",
                                    "Provider",
                                    "razorpay",
                                    {"stat": "Maximum"},
                                ],
                                [".", "ProviderRateLimit", ".", "google", {"stat": "Maximum"}],
                                [".", "ProviderRateLimit", ".", "youtube", {"stat": "Maximum"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "External Provider Rate Limit Usage",
                            "period": 300,
                        },
                    },
                ]
            }
        ),
    }


def generate_retrieval_quality_dashboard() -> dict[str, Any]:
    """Generate Retrieval Quality dashboard configuration."""
    return {
        "dashboardName": "LearnFlow-Retrieval-Quality",
        "dashboardBody": json.dumps(
            {
                "widgets": [
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Retrieval",
                                    "RecallAt10",
                                    "QuerySet",
                                    "all",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/Retrieval",
                                    "RecallAt5",
                                    "QuerySet",
                                    "all",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/Retrieval",
                                    "RecallAt1",
                                    "QuerySet",
                                    "all",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Retrieval Recall@K (Daily Evaluation)",
                            "period": 86400,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Retrieval",
                                    "HybridScore",
                                    "Component",
                                    "vector",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/Retrieval",
                                    "HybridScore",
                                    "Component",
                                    "fts",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/Retrieval",
                                    "HybridScore",
                                    "Component",
                                    "rrf",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Hybrid Retrieval Component Scores",
                            "period": 3600,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Retrieval",
                                    "ChunkCount",
                                    "User",
                                    "all",
                                    {"stat": "Maximum"},
                                ],
                                [
                                    "LearnFlow/Retrieval",
                                    "EmbeddingDimension",
                                    "Model",
                                    "text-embedding-3-small",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Embedding Corpus Stats",
                            "period": 3600,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Retrieval",
                                    "GoldenSetRecall",
                                    "QuerySet",
                                    "memory",
                                    {"stat": "Average"},
                                ],
                                [".", "GoldenSetRecall", ".", "knowledge", {"stat": "Average"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Golden Set Recall by Domain",
                            "period": 86400,
                        },
                    },
                ]
            }
        ),
    }


def generate_fsrs_scheduler_dashboard() -> dict[str, Any]:
    """Generate FSRS/Scheduler dashboard configuration."""
    return {
        "dashboardName": "LearnFlow-FSRS-Scheduler",
        "dashboardBody": json.dumps(
            {
                "widgets": [
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                ["LearnFlow/FSRS", "ReviewsPerDay", "Rating", "1", {"stat": "Sum"}],
                                ["LearnFlow/FSRS", "ReviewsPerDay", "Rating", "2", {"stat": "Sum"}],
                                ["LearnFlow/FSRS", "ReviewsPerDay", "Rating", "3", {"stat": "Sum"}],
                                ["LearnFlow/FSRS", "ReviewsPerDay", "Rating", "4", {"stat": "Sum"}],
                            ],
                            "view": "timeSeries",
                            "stacked": True,
                            "region": "ap-south-1",
                            "title": "Daily Reviews by Rating",
                            "period": 86400,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/FSRS",
                                    "AvgStability",
                                    "User",
                                    "all",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/FSRS",
                                    "AvgDifficulty",
                                    "User",
                                    "all",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Avg FSRS Stability & Difficulty",
                            "period": 86400,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Scheduler",
                                    "PlanAdherence",
                                    "User",
                                    "all",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/Scheduler",
                                    "RescheduleRate",
                                    "User",
                                    "all",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/Scheduler",
                                    "MissedSessions",
                                    "User",
                                    "all",
                                    {"stat": "Sum"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Study Coach Metrics",
                            "period": 86400,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/FSRS",
                                    "DueCardsCount",
                                    "User",
                                    "all",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/FSRS",
                                    "OverdueCards",
                                    "User",
                                    "all",
                                    {"stat": "Average"},
                                ],
                                ["LearnFlow/FSRS", "NewCardsToday", "User", "all", {"stat": "Sum"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Memory Coach Queue Health",
                            "period": 3600,
                        },
                    },
                ]
            }
        ),
    }


def generate_billing_dashboard() -> dict[str, Any]:
    """Generate Billing dashboard configuration."""
    return {
        "dashboardName": "LearnFlow-Billing",
        "dashboardBody": json.dumps(
            {
                "widgets": [
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                ["LearnFlow/Billing", "MRR", "Plan", "pro", {"stat": "Sum"}],
                                ["LearnFlow/Billing", "MRR", "Plan", "free", {"stat": "Sum"}],
                            ],
                            "view": "timeSeries",
                            "stacked": True,
                            "region": "ap-south-1",
                            "title": "Monthly Recurring Revenue",
                            "period": 86400,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Billing",
                                    "ConversionRate",
                                    "Metric",
                                    "free_to_pro",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/Billing",
                                    "ChurnRate",
                                    "Plan",
                                    "pro",
                                    {"stat": "Average"},
                                ],
                                ["LearnFlow/Billing", "LTV", "Plan", "pro", {"stat": "Average"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Business Metrics",
                            "period": 86400,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Billing",
                                    "WebhookSuccessRate",
                                    "Provider",
                                    "razorpay",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/Billing",
                                    "WebhookLatency",
                                    "Provider",
                                    "razorpay",
                                    {"stat": "p95"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Payment Webhook Health",
                            "period": 3600,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Billing",
                                    "UsageQuotaUtilization",
                                    "Metric",
                                    "ai_note_generations",
                                    {"stat": "Average"},
                                ],
                                [
                                    ".",
                                    "UsageQuotaUtilization",
                                    ".",
                                    "mind_maps_generated",
                                    {"stat": "Average"},
                                ],
                                [
                                    ".",
                                    "UsageQuotaUtilization",
                                    ".",
                                    "application_exercises",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "AI Generation Quota Utilization",
                            "period": 3600,
                        },
                    },
                ]
            }
        ),
    }


def generate_cost_dashboard() -> dict[str, Any]:
    """Generate Cost dashboard configuration."""
    return {
        "dashboardName": "LearnFlow-Cost",
        "dashboardBody": json.dumps(
            {
                "widgets": [
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "AWS/Billing",
                                    "EstimatedCharges",
                                    "Currency",
                                    "USD",
                                    {"stat": "Maximum"},
                                ],
                                ["LearnFlow/Cost", "DailyCost", "Service", "all", {"stat": "Sum"}],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Daily AWS Cost (USD)",
                            "period": 86400,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 0,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Cost",
                                    "LLMCost",
                                    "Provider",
                                    "openai",
                                    {"stat": "Sum"},
                                ],
                                [
                                    "LearnFlow/Cost",
                                    "LLMCostPerUser",
                                    "Provider",
                                    "openai",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "LLM API Costs",
                            "period": 86400,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 0,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "AWS/ECS",
                                    "CPUUtilization",
                                    "ServiceName",
                                    "learnflow-api",
                                    {"stat": "Average"},
                                ],
                                [
                                    "AWS/ECS",
                                    "MemoryUtilization",
                                    "ServiceName",
                                    "learnflow-api",
                                    {"stat": "Average"},
                                ],
                                [
                                    "AWS/RDS",
                                    "CPUUtilization",
                                    "DBInstanceIdentifier",
                                    "learnflow-db",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Resource Utilization vs Cost",
                            "period": 3600,
                        },
                    },
                    {
                        "type": "metric",
                        "x": 12,
                        "y": 6,
                        "width": 12,
                        "height": 6,
                        "properties": {
                            "metrics": [
                                [
                                    "LearnFlow/Cost",
                                    "CostPerActiveUser",
                                    "Metric",
                                    "daily",
                                    {"stat": "Average"},
                                ],
                                [
                                    "LearnFlow/Cost",
                                    "CostPerActiveUser",
                                    "Metric",
                                    "monthly",
                                    {"stat": "Average"},
                                ],
                            ],
                            "view": "timeSeries",
                            "region": "ap-south-1",
                            "title": "Cost Per Active User",
                            "period": 86400,
                        },
                    },
                ]
            }
        ),
    }


def generate_all_dashboards() -> list[dict[str, Any]]:
    """Generate all dashboard configurations."""
    return [
        generate_api_health_dashboard(),
        generate_database_dashboard(),
        generate_job_queue_dashboard(),
        generate_rate_limiting_dashboard(),
        generate_retrieval_quality_dashboard(),
        generate_fsrs_scheduler_dashboard(),
        generate_billing_dashboard(),
        generate_cost_dashboard(),
    ]


def save_dashboards_to_files(output_dir: str = "infrastructure/cloudwatch/dashboards"):
    """Save all dashboards to JSON files."""
    import os

    os.makedirs(output_dir, exist_ok=True)

    dashboards = generate_all_dashboards()
    for dashboard in dashboards:
        filename = f"{dashboard['dashboardName']}.json"
        filepath = os.path.join(output_dir, filename)
        with open(filepath, "w") as f:
            json.dump(dashboard, f, indent=2)
        print(f"Saved {filepath}")


if __name__ == "__main__":
    save_dashboards_to_files()
    print("All CloudWatch dashboards generated!")
