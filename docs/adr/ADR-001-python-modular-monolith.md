# ADR-001 — Python Modular Monolith

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-017; supersedes nothing

## Context
LearnFlow AI is a B2C SaaS with a small MVP team, one product domain (learning), and cost constraints. The stack is Python throughout (FastAPI, LangGraph, FSRS libraries, data pipeline tooling).

## Problem statement
Choose a code and deployment topology that a small team can build and operate safely, without foreclosing scale-out.

## Decision
Build a **modular monolith** in **Python 3.12**: one FastAPI application with enforced internal boundaries (`domain/`, `application/`, `infrastructure/`, `api/`), plus separately deployed worker entry points that share the codebase. Modules communicate through interfaces (ports/adapters); no cross-module repository imports. No microservices per agent.

## Alternatives considered
- Microservices per agent/module: rejected — team size, ops overhead, distributed-transaction cost; violates "no premature complexity" (Phase 0 brief).
- Django: rejected — async-first AI workloads fit FastAPI; Streamlit pairing is API-centric.
- Serverless (Lambda): rejected for core — long-running AI jobs and persistent connections; cold starts.

## Advantages
- One deployable, one migration story, simple local dev; fast iteration for MVP.
- Boundaries keep future extraction possible if a module needs independent scaling.
- Python ecosystem direct access (FSRS, LangGraph, LiteLLM-style gateway, extraction libs).

## Disadvantages
- Discipline required to keep module boundaries honest (mitigated by import-lint in CI).
- Single deployment unit can over-scale for one hot path (mitigated: workers split out).

## Security implications
One blast radius for the process; mitigated by least-privilege task roles per service (api/worker) and no DB credentials in the Streamlit tier.

## Cost implications
Lowest compute cost topology (fewer services, shared Fargate tasks); one CI/CD pipeline.

## Operational implications
Single rollback path; simpler observability (one service map); DB migrations must be backward-compatible (expand-contract) since workers and API roll together.

## Consequences
- Import rules enforced in CI (Ruff `flake8-tidy-imports` / custom check).
- A module may only be extracted later if it never reaches into another module's tables directly.

## Related decisions
D-018 (FastAPI/Streamlit), D-019 (PostgreSQL/pgvector), D-030 (avoid premature complexity)
