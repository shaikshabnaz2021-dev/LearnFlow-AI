# ADR-010 — CloudWatch and OpenTelemetry Observability

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-026

## Context
Production operations, SLO tracking, LLM cost accounting, and agent execution tracing require structured observability from day one.

## Problem statement
Choose an observability stack covering logs, metrics, traces, and AI-specific telemetry (tokens, cost, retrieval quality) without an unsustainable data-volume bill.

## Decision
- **AWS CloudWatch** as the primary operational telemetry sink (logs, metrics, alarms). Fargate and RDS emit to CloudWatch natively.
- **OpenTelemetry SDK** (Python) instruments the FastAPI app and workers with structured traces; spans cover API requests, every agent graph run, every ModelGateway call, every job, and every DB query. Traces exported to CloudWatch (X-Ray via OTEL exporter) and optionally to a secondary backend (see below).
- **AI-specific telemetry:** every ModelGateway call records token counts (in/out), model ID, latency, estimated cost, task type, and user (hashed or anonymized). This feeds the KPI cost dashboard (≤ INR equivalent of $1.50/active user) and usage metering.
- **Structured JSON logs** (Python `structlog` or similar) with trace/span IDs, `user_id` (hashed for logs), `job_id`, `source_id`, severity, and timestamp. No PII in logs (access logs: IP anonymized).
- **Alerting:** CloudWatch Alarms on p95 API latency, 5xx rate, DLQ depth, and job failure rate; PagerDuty or SNS-to-email for MVP (SRE runbook reference required).
- **LLM eval tracing (Phase 1+ option):** LangSmith or Langfuse as an optional secondary sink for AI-run traces; not mandatory for MVP but instrumented from the start (trace IDs common).

## Alternatives considered
- Datadog: cost risk at scale; AWS-native preferred for MVP.
- Full Grafana + Prometheus: ops overhead at MVP stage; revisit at scale.
- LangSmith as the only tracer: insufficient for general observability.

## Advantages
- CloudWatch is zero-extra-setup on ECS; OTEL gives vendor portability.
- Correlated traces span API → agent graph → LLM call → DB; single investigation path.

## Disadvantages
- CloudWatch Logs Insights can be expensive at high log volume; log retention policies must be tuned.
- OTEL instrumentation discipline required from team.

## Security implications
- No PII in traces or logs; `user_id` hashed or opaque token; content fields excluded from spans.

## Cost implications
- CloudWatch cost scales with log/metric volume; retention configured to 30 days for DEBUG logs, 1 year for WARN+. AI cost tracking must be sampled efficiently.

## Operational implications
- Dashboards (API health, agent cost, job queue health, FSRS review health) created in CloudWatch in Phase 1 S5 and are launch criteria.

## Consequences
- All new services must instrument at Day 1; observability is a DoD item.

## Related decisions
D-023 (AWS runtime), D-025 (IaC/CI-CD)
