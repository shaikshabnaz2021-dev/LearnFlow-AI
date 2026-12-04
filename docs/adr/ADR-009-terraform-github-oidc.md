# ADR-009 — Terraform and GitHub Actions OIDC

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-025

## Context
Infrastructure and CI/CD must be reproducible, auditable, and key-free. Deployment approvals and rollback are MVP requirements.

## Problem statement
Codify infrastructure and deployment pipelines without storing long-lived AWS credentials in GitHub.

## Decision
- **Terraform** as the sole IaC: modules per service (network, ecs, rds, s3, cognito, observability), remote state (S3 + DynamoDB lock), per-environment workspaces. No console provisioning.
- **GitHub Actions** with **OIDC federation** to AWS roles — no static AWS keys anywhere in the repo or secrets. Short-lived tokens per job. Least-privilege per workflow: CI role (read/plan), CD role (apply on approval gate).
- Separated CI (on PR: lint, types, tests, contract checks, security scans, terraform plan) and CD (on main/tag: image build+push to ECR, terraform apply with approval, ECS deploy) workflows.
- Rollback: previous immutable image tags retained; ECS task-definition rollback is the documented procedure; DB migrations forward-compatible (expand-contract).
- Security scans: dependency vulnerability scan, SAST, image scan on every build; findings gate merge at High severity.
- Secrets: only from Secrets Manager at runtime, and GitHub OIDC-scoped role trust.

## Alternatives considered
- CDK: rejected — general availability of HCL modules and vendor-neutral skills favored Terraform.
- Long-lived deploy keys: rejected — security risk, prohibited by OWASP guidance.
- GitLab/Jenkins: rejected — GitHub already chosen for source control.

## Advantages
- Keyless, auditable deployments; infrastructure diffs on every PR.
- Approval gates satisfy the deployment-approval requirement.

## Disadvantages
- Terraform state discipline needed (locking, no parallel applies); drift must be monitored.

## Security implications
- OIDC trust policy pinned to repo + branch + workflow ref; least-privilege role policies; no secrets in logs (masking enforced).

## Cost implications
- GitHub Actions free tier adequate for MVP; S3/DynamoDB state storage negligible.

## Operational implications
- Plan on every PR; apply gated on manual approval for production.
- State corruption / drift recovery documented in runbook.

## Consequences
- All infrastructure changes go through PRs; emergency hotfix path documented (break-glass with post-hoc review).

## Related decisions
D-023 (runtime), D-026 (observability)
