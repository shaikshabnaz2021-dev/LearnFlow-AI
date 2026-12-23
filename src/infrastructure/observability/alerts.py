# LearnFlow AI - CloudWatch Alerting Rules
# Alerting rules as code (Infrastructure as Code)

import json
from typing import Any


def generate_critical_alerts() -> list[dict[str, Any]]:
    """Generate critical alerts (page immediately)."""
    return [
        {
            "AlarmName": "LearnFlow-API-HighErrorRate",
            "AlarmDescription": "API error rate exceeds 1% for 5 minutes",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "MetricName": "ErrorRate",
            "Namespace": "LearnFlow/API",
            "Statistic": "Average",
            "Period": 300,
            "EvaluationPeriods": 1,
            "Threshold": 0.01,
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "Dimensions": [{"Name": "Service", "Value": "api"}],
            "AlarmDescription": "API error rate > 1% for 5 minutes - indicates service degradation",
        },
        {
            "AlarmName": "LearnFlow-API-HighLatency",
            "AlarmDescription": "API p95 latency exceeds 800ms for 5 minutes",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "MetricName": "TargetResponseTime",
            "Namespace": "AWS/ApplicationELB",
            "Statistic": "p95",
            "Period": 300,
            "EvaluationPeriods": 1,
            "Threshold": 800,
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "Dimensions": [{"Name": "TargetGroup", "Value": "learnflow-api-tg"}],
            "AlarmDescription": "API p95 latency > 800ms - NFR-1 violation",
        },
        {
            "AlarmName": "LearnFlow-RLS-BypassDetected",
            "AlarmDescription": "RLS policy bypass attempt detected",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "MetricName": "RLSBypassAttempts",
            "Namespace": "LearnFlow/Database",
            "Statistic": "Sum",
            "Period": 60,
            "EvaluationPeriods": 1,
            "Threshold": 0,
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "AlarmDescription": "Any RLS bypass attempt - immediate security incident",
        },
        {
            "AlarmName": "LearnFlow-DLQ-Depth",
            "AlarmDescription": "Dead letter queue depth exceeds threshold",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "MetricName": "DLQDepth",
            "Namespace": "LearnFlow/Jobs",
            "Statistic": "Maximum",
            "Period": 300,
            "EvaluationPeriods": 1,
            "Threshold": 10,
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "Dimensions": [{"Name": "Queue", "Value": "ingest-queue-dlq"}],
            "AlarmDescription": "DLQ depth > 10 - jobs failing permanently",
        },
        {
            "AlarmName": "LearnFlow-WebhookFailureRate",
            "AlarmDescription": "Payment webhook failure rate exceeds 1%",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "MetricName": "WebhookFailureRate",
            "Namespace": "LearnFlow/Billing",
            "Statistic": "Average",
            "Period": 600,
            "EvaluationPeriods": 1,
            "Threshold": 0.01,
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "AlarmDescription": "Payment webhook failure rate > 1% - billing impact",
        },
        {
            "AlarmName": "LearnFlow-RDS-CPUHigh",
            "AlarmDescription": "RDS CPU utilization exceeds 85%",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "MetricName": "CPUUtilization",
            "Namespace": "AWS/RDS",
            "Statistic": "Average",
            "Period": 600,
            "EvaluationPeriods": 1,
            "Threshold": 85,
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "Dimensions": [{"Name": "DBInstanceIdentifier", "Value": "learnflow-db"}],
            "AlarmDescription": "RDS CPU > 85% - performance degradation risk",
        },
        {
            "AlarmName": "LearnFlow-RDS-ConnectionsHigh",
            "AlarmDescription": "RDS connections exceed 90% of max",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "MetricName": "DatabaseConnections",
            "Namespace": "AWS/RDS",
            "Statistic": "Maximum",
            "Period": 300,
            "EvaluationPeriods": 1,
            "Threshold": 0.9,
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "Dimensions": [{"Name": "DBInstanceIdentifier", "Value": "learnflow-db"}],
            "AlarmDescription": "RDS connections > 90% max - connection pool exhaustion risk",
        },
        {
            "AlarmName": "LearnFlow-RecallRegression",
            "AlarmDescription": "Retrieval recall@10 drops > 5% from baseline",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-critical-alerts"],
            "MetricName": "RecallAt10",
            "Namespace": "LearnFlow/Retrieval",
            "Statistic": "Average",
            "Period": 86400,
            "EvaluationPeriods": 1,
            "Threshold": 0.80,  # baseline - 5% = 0.85 - 0.05
            "ComparisonOperator": "LessThanThreshold",
            "TreatMissingData": "notBreaching",
            "AlarmDescription": "Retrieval recall@10 dropped > 5% from baseline - quality regression",
        },
    ]


def generate_warning_alerts() -> list[dict[str, Any]]:
    """Generate warning alerts (notify, don't page)."""
    return [
        {
            "AlarmName": "LearnFlow-RetrievalRecallDrop",
            "AlarmDescription": "Retrieval recall@10 drops below baseline",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "MetricName": "RecallAt10",
            "Namespace": "LearnFlow/Retrieval",
            "Statistic": "Average",
            "Period": 86400,
            "EvaluationPeriods": 1,
            "Threshold": 0.85,
            "ComparisonOperator": "LessThanThreshold",
            "TreatMissingData": "notBreaching",
            "AlarmDescription": "Retrieval recall@10 below baseline - quality degradation",
        },
        {
            "AlarmName": "LearnFlow-CostOverrun",
            "AlarmDescription": "Daily AWS spend exceeds 120% of projected",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "MetricName": "EstimatedCharges",
            "Namespace": "AWS/Billing",
            "Statistic": "Maximum",
            "Period": 86400,
            "EvaluationPeriods": 1,
            "Threshold": 180,  # 120% of $150 projected
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "AlarmDescription": "Daily AWS spend > 120% of projected budget",
        },
        {
            "AlarmName": "LearnFlow-CertExpiry",
            "AlarmDescription": "SSL certificate expires within 30 days",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "MetricName": "DaysToExpiry",
            "Namespace": "AWS/CertificateManager",
            "Statistic": "Minimum",
            "Period": 86400,
            "EvaluationPeriods": 1,
            "Threshold": 30,
            "ComparisonOperator": "LessThanOrEqualToThreshold",
            "TreatMissingData": "notBreaching",
        },
        {
            "AlarmName": "LearnFlow-DiskSpaceLow",
            "AlarmDescription": "RDS free storage below 20%",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "MetricName": "FreeStorageSpace",
            "Namespace": "AWS/RDS",
            "Statistic": "Minimum",
            "Period": 3600,
            "EvaluationPeriods": 1,
            "Threshold": 20000000000,  # 20GB in bytes
            "ComparisonOperator": "LessThanThreshold",
            "TreatMissingData": "notBreaching",
            "Dimensions": [{"Name": "DBInstanceIdentifier", "Value": "learnflow-db"}],
            "AlarmDescription": "RDS free storage < 20GB - capacity planning needed",
        },
        {
            "AlarmName": "LearnFlow-RateLimitHigh",
            "AlarmDescription": "Rate limit 429 rate exceeds 5% of requests",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "MetricName": "RateLimitExceededRate",
            "Namespace": "LearnFlow/RateLimit",
            "Statistic": "Average",
            "Period": 300,
            "EvaluationPeriods": 1,
            "Threshold": 0.05,
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "AlarmDescription": "Rate limit 429 rate > 5% - potential abuse or misconfiguration",
        },
        {
            "AlarmName": "LearnFlow-OutboxRelayLag",
            "AlarmDescription": "Outbox relay lag exceeds 5 minutes",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "OKActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-warning-alerts"],
            "MetricName": "OutboxLag",
            "Namespace": "LearnFlow/Jobs",
            "Statistic": "Maximum",
            "Period": 300,
            "EvaluationPeriods": 1,
            "Threshold": 300,  # 5 minutes in seconds
            "ComparisonOperator": "GreaterThanThreshold",
            "TreatMissingData": "notBreaching",
            "AlarmDescription": "Outbox relay lag > 5 minutes - job processing delays",
        },
    ]


def generate_info_alerts() -> list[dict[str, Any]]:
    """Generate informational alerts (logging only)."""
    return [
        {
            "AlarmName": "LearnFlow-NewUserSignup",
            "AlarmDescription": "New user signup (informational)",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-info-alerts"],
            "OKActions": [],
            "MetricName": "NewSignups",
            "Namespace": "LearnFlow/Business",
            "Statistic": "Sum",
            "Period": 3600,
            "EvaluationPeriods": 1,
            "Threshold": 1,
            "ComparisonOperator": "GreaterThanOrEqualToThreshold",
            "TreatMissingData": "notBreaching",
            "AlarmDescription": "New user signup - track activation funnel",
        },
        {
            "AlarmName": "LearnFlow-FirstValueAchieved",
            "AlarmDescription": "User achieves first value (informational)",
            "AlarmActions": ["arn:aws:sns:ap-south-1:ACCOUNT:learnflow-info-alerts"],
            "OKActions": [],
            "MetricName": "FirstValueAchieved",
            "Namespace": "LearnFlow/Business",
            "Statistic": "Sum",
            "Period": 3600,
            "EvaluationPeriods": 1,
            "Threshold": 1,
            "ComparisonOperator": "GreaterThanOrEqualToThreshold",
            "TreatMissingData": "notBreaching",
            "AlarmDescription": "User achieved time-to-first-value milestone",
        },
    ]


def generate_all_alerts() -> dict[str, list[dict[str, Any]]]:
    """Generate all alert configurations."""
    return {
        "critical": generate_critical_alerts(),
        "warning": generate_warning_alerts(),
        "info": generate_info_alerts(),
    }


def generate_sns_topics() -> list[dict[str, Any]]:
    """Generate SNS topic configurations."""
    return [
        {
            "TopicName": "learnflow-critical-alerts",
            "DisplayName": "LearnFlow Critical Alerts",
            "Tags": [
                {"Key": "Environment", "Value": "production"},
                {"Key": "Team", "Value": "engineering"},
                {"Key": "Severity", "Value": "critical"},
            ],
            "SubscriptionProtocols": ["email", "sms", "https"],
        },
        {
            "TopicName": "learnflow-warning-alerts",
            "DisplayName": "LearnFlow Warning Alerts",
            "Tags": [
                {"Key": "Environment", "Value": "production"},
                {"Key": "Team", "Value": "engineering"},
                {"Key": "Severity", "Value": "warning"},
            ],
            "SubscriptionProtocols": ["email", "https"],
        },
        {
            "TopicName": "learnflow-info-alerts",
            "DisplayName": "LearnFlow Info Alerts",
            "Tags": [
                {"Key": "Environment", "Value": "production"},
                {"Key": "Team", "Value": "engineering"},
                {"Key": "Severity", "Value": "info"},
            ],
            "SubscriptionProtocols": ["email", "https"],
        },
    ]


def generate_complete_alerting_config() -> dict[str, Any]:
    """Generate complete alerting configuration."""
    return {
        "sns_topics": generate_sns_topics(),
        "alarms": {
            "critical": generate_critical_alerts(),
            "warning": generate_warning_alerts(),
            "info": generate_info_alerts(),
        },
    }


def save_alerts_to_files(output_dir: str = "infrastructure/cloudwatch/alerts"):
    """Save all alerts to JSON files."""
    import os

    os.makedirs(output_dir, exist_ok=True)

    all_alerts = generate_all_alerts()

    # Save SNS topics
    with open(os.path.join(output_dir, "sns_topics.json"), "w") as f:
        json.dump(all_alerts["sns_topics"], f, indent=2)

    # Save alarms by severity
    for severity, alarms in all_alerts["alarms"].items():
        filename = f"alarms_{severity}.json"
        filepath = os.path.join(output_dir, filename)
        with open(filepath, "w") as f:
            json.dump(alarms, f, indent=2)

    print(
        f"Saved {len(all_alerts['sns_topics'])} SNS topics and {sum(len(a) for a in all_alerts['alarms'].values())} alarms"
    )


if __name__ == "__main__":
    save_alerts_to_files()
    print("All CloudWatch alerts generated!")
