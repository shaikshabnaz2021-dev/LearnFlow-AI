# ADR-006 — SQS and EventBridge for Async Work

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-022

## Context
Source ingestion, embedding, and AI generation are long-running; daily plans and review digests are time-triggered. MVP runs on AWS (ADR-007).

## Problem statement
Choose durable background-processing and scheduling primitives with retries, idempotency, and dead-letter handling, without operating message brokers.

## Decision
- **Amazon SQS** for background jobs: `ingest-queue` and `ai-queue`, each with a DLQ and redrive policy.
- **Amazon EventBridge** for scheduled triggers (daily plan rollup, due-review digest) and as the future event bus; it enqueues into SQS.
- Job state lives in a PostgreSQL `jobs` table (status, attempts, idempotency key, locked_by); SQS carries only job IDs. The **job table is the authoritative job state**.
- **Transactional outbox (reliable publish):** job creation and its outbox event are inserted in **one atomic database transaction**. A relay (poller process) reads unsent outbox rows, publishes to SQS, and marks rows sent — at-least-once, so a duplicate publish is possible and consumers must be idempotent. This closes the commit-then-enqueue gap: a crash between commit and publish loses nothing; the relay re-publishes.
- **Consumers are idempotent:** duplicate delivery is a no-op, keyed on `job_id` + `idempotency_key`; workers set the transaction-scoped tenant context (ADR-003) before touching user data.
- Retries: bounded attempts with backoff via visibility timeout; exhausted jobs go to DLQ with alert + manual replay tool (MVP requirement). **Replay** re-enqueues the job with its original idempotency key; handlers must tolerate re-execution of completed work.
- Recovery: relay restart is self-healing (unsent rows are re-picked up); a reconciliation sweeper (EventBridge-triggered) finds `jobs` rows stuck between statuses for reconciliation.

## Alternatives considered
- Celery + Redis: requires operating Redis, separate durability story; no advantage at MVP scale.
- Kafka: prohibited by Phase 0 brief (premature).
- Step Functions: viable but heavier orchestration than needed for linear jobs; revisit if agent graphs need AWS-native durability.

## Advantages
- Fully managed, pay-per-use; DLQ and visibility semantics built in; no brokers to patch.
- Job table gives user-facing status and replay independent of queue internals.

## Disadvantages
- At-least-once delivery forces idempotency discipline everywhere.
- The outbox relay adds a moving part (a small, monitored, self-healing one).

## Security implications
- Queues encrypted (KMS); IAM allows only worker/api task roles; message payloads carry IDs, not user content.

## Cost implications
Effectively negligible at MVP volume (per-million pricing).

## Operational implications
- DLQ depth is a paging alert; replay tool required before launch; visibility timeouts must exceed worst-case handler duration (from NFR-2 measurements).

## Consequences
- Every new async use case must define: idempotency key, max attempts, DLQ mapping, and status transitions — a checklist item in Definition of Done.

## Related decisions
D-017, D-023 (runtime), ADR-004 (graphs trigger jobs)
