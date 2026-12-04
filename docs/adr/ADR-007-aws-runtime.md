# ADR-007 — AWS Runtime Architecture

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-023; open X7, X8, X9

## Context
Need managed compute, storage, database, identity, and secrets on AWS with cost control, no GPU in Fargate, and no public exposure of private inference.

## Problem statement
Define the AWS service choices and topology for a production-capable but MVP-cost-conscious deployment.

## Decision

**Compute:**
- **ECS Fargate** for the API service, Streamlit UI service, and workers (ingest-worker, ai-worker). No GPU; Fargate is a CPU/memory workload host. Auto-scaling on CPU/memory per service.
- Ollama (if validated) runs on a **private EC2 instance** behind a VPC endpoint or internal ALB — never publicly reachable. This is a future option subject to benchmarking (open X5), not in the MVP critical path.

**Database:** RDS PostgreSQL in private subnets; Multi-AZ deferred for MVP (single-AZ + strong backups, revisit at measurable scale threshold).

**Storage:** S3 private buckets with Block Public Access; server-side encryption (SSE-KMS). Access via API-issued presigned URLs, never direct client-to-S3.

**Secrets / Keys:** AWS Secrets Manager for **application and provider credentials** (DB credentials, provider API keys, OIDC trusts) — never for per-user OAuth tokens. User-scoped integration tokens use a dedicated **encrypted token store** (ADR-013): a database table with KMS envelope encryption (AES-256-GCM data keys), narrow access via a single repository/service, rotation, revocation, and consent records. KMS for data-at-rest key management. Rotation configured per secret type.

**Identity (candidate):** Cognito (ADR-008 covers the candidate decision).

**Networking:** VPC with public (ALB, NAT), private (Fargate, workers), and DB-isolated subnets. Security groups: principle of least ports. TLS on ALB (ACM-managed cert). No public IP on private services.

**Observability:** CloudWatch + OpenTelemetry (ADR-010).

**IaC:** Terraform modules per service. Dev / Staging / Production workspaces. No manual console provisioning.

**Region:** India-first geography; `ap-south-1` (Mumbai) is the natural first choice — **deferred to open decision X8** (validate RDS instance types, Fargate capacity, Cognito, and cost in-region before commit).

**Environments:** Development (local Docker Compose + Terraform plan), Staging (ECS, reduced sizing, shared with dev team), Production (full sizing, approval gate on deploy).

## Alternatives considered
- EKS: rejected — Kubernetes overhead for MVP scale; ADR-014.
- EC2 for all compute: more ops overhead, no auto-scaling primitives.
- Fly.io/Railway: rejected — existing team AWS familiarity, deeper ecosystem integration, compliance story.

## Advantages
- Fargate eliminates OS patching; RDS handles backup/replication; Secrets Manager centralizes rotation.
- VPC topology keeps all data stores private.

## Disadvantages
- AWS vendor lock-in; accepted for MVP, documented as a risk.
- Fargate cold-start latency for infrequent workloads (mitigated by minimum-task configuration).

## Security implications
- Least-privilege IAM task roles per service; OIDC for CI (ADR-009); no long-lived keys.
- KMS key policies reviewed before launch; S3 public access blocked at account level.

## Cost implications
- Fargate + RDS + NAT gateway dominate MVP cost; NAT Gateway charges are a monitoring item.
- Multi-AZ and large instance types deferred until warranted by measured load (NFR-7).

## Operational implications
- Scale-to-zero allowed for Staging; Production maintains minimum task counts for latency.
- Disaster recovery: S3 cross-region replication and RDS snapshot exports documented in Wave 0.9.

## Consequences
- Region finalized before Terraform workspace initialization (open X8).
- Private EC2 Ollama: if validated, requires VPC peering/endpoint configuration already defined in this topology.

## Related decisions
D-022 (SQS), D-024 (Cognito), D-025 (Terraform/OIDC)
