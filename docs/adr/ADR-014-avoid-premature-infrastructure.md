# ADR-014 — Avoid Premature Infrastructure Complexity

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-030

> Note: the Wave 0.2 brief maps this ADR to the final decision slot of the D-017..D-030 range. This ADR's decision entry is **D-030**, the final slot of the Wave 0.2 range.

## Context
Phase 0 brief explicitly prohibits Kubernetes, Kafka, separate vector databases, or per-agent microservices without documented approved need. NFR-7 caps MVP infra at a cost-conscious level. User load target: 1,000 registered / 100 concurrent.

## Problem statement
Define a default posture against complexity creep, and the trigger conditions under which heavier infrastructure becomes justified.

## Decision
1. **Default posture: simplest architecture that meets the NFRs** — modular monolith on Fargate, one RDS PostgreSQL, SQS/EventBridge, S3, Cognito, Secrets Manager, Terraform.
2. **Explicitly rejected for MVP (without a new approved ADR):** Kubernetes/EKS, Kafka (or other streaming brokers), separate vector databases, per-agent microservices, multi-region active-active, multi-AZ RDS, dedicated GPU inference.
3. **Trigger conditions requiring a new ADR before adoption:**
   - EKS: sustained > 10 services or team > 15 engineers or workload orchestration complexity demonstrably exceeding ECS.
   - Kafka/event streaming: event fan-out to > 3 consumers with ordering requirements, or EventBridge/SQS throughput ceilings observed.
   - Separate vector DB: pgvector recall/latency SLO breaches at > ~10M chunks (measured, not projected).
   - Per-agent services: a single agent's scaling profile demonstrably degrades others (measured).
   - Multi-AZ RDS: availability target raised above 99.5% or observed failover need.
   - GPU inference: private-model cost/quality benchmark (open X5) favoring EC2 GPU over API providers.
4. **Version pinning is an implementation-time discipline** (uv lockfile, RDS engine version, LangGraph pin) — not invented in Phase 0.
5. **Every infra addition must state:** the NFR it serves, the measured trigger, and the operational cost of running it.

## Alternatives considered
- "Start big" (EKS + Kafka + dedicated vector store): rejected — cost, team size, NFRs do not require it; prohibited by brief.
- "No architecture" (prototype quality): rejected — PRD demands production-ready posture.

## Advantages
- Fast, cheap, auditable MVP; complexity added only with measured evidence.

## Disadvantages
- Later migrations (vector store, multi-AZ) must be planned via the port/adapter seams defined in ADR-001/003/005 — a discipline cost now for optionality later.

## Security implications
- Fewer components = smaller attack surface and simpler audit.

## Cost implications
- MVP cost floor protected; complexity additions gated on evidence, not fashion.

## Operational implications
- Trigger conditions above are monitoring items (DLQ depth, latency SLOs, chunk counts) with dashboards.

## Consequences
- This ADR is the standing rebuttal to scope-inflating infra proposals; overriding it requires a new approved ADR with measured evidence.

## Related decisions
D-017 (monolith), D-019 (pgvector), D-023 (Fargate), D-022 (SQS)
