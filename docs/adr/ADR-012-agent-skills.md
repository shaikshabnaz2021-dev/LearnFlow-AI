# ADR-012 — Versioned Agent Skills

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-028

## Context
The platform's value lives in discrete, reusable capabilities (YouTube extraction, chunking, memory-card generation, FSRS integration, timetable generation, etc.) invoked by multiple agents. Skills must be independently testable and safely evolvable.

## Problem statement
Package agent capabilities as versioned, typed, permission-bounded, budgeted, provenance-carrying units that agents compose without ad-hoc duplication.

## Decision
Every skill is a **versioned unit** in-repo at `src/skills/<skill-name>/` containing:

1. `skill.yaml` — metadata: name, semantic version, owning agent(s), description, inputs/outputs schema refs, required permissions (DB tables, S3 buckets, ModelGateway capabilities, external services), timeout budget, cost budget (max tokens / max estimated cost), data-egress classification, and provenance fields.
2. Implementation — a typed Python callable (Pydantic input/output models).
3. Evaluation tests — golden input/output fixtures (content-level assertions, not just schema), run in CI on every skill change.
4. A changelog entry per version bump (breaking = major).

Rules:
- Skills are **reusable across agents** — no agent-private duplication of a capability that another agent also needs; duplicates are a review blocker.
- Skills never talk to the database directly; they call domain service interfaces (ports) with the caller's authorization context. Skills cannot write user state without passing validation.
- Skill outputs that persist (cards, notes, exercises) carry provenance: source chunk IDs, model ID, prompt template version, timestamp.
- Skills are invoked through the agent graph with the skill version recorded in the run trace.
- Testing requirements: unit (schema + logic), evaluation fixtures (quality-level, content-checked), and (where external services are mocked) contract tests with recorded fixtures.

## Alternatives considered
- Functions inside agent code: no versioning, no budgets, no reuse.
- External plugin registry (PyPI packages): repo fragmentation; overkill for MVP.
- MCP tools as skills: rejected — MCP is an interoperability boundary, not internal plumbing (ADR-013).

## Advantages
- Deterministic evolution path for AI quality (versioned prompts, evaluated changes).
- Reuse across agents prevents duplicate capabilities (explicit Phase 0 constraint).
- Budgets make cost overruns visible at the unit level.

## Disadvantages
- Boilerplate per skill; requires discipline.

## Security implications
- Permissions declared in `skill.yaml` are enforced at the port layer; a skill cannot escalate access by code change alone (review sees the manifest diff).
- Data-egress classification prevents a skill from sending user content to an unapproved provider.

## Cost implications
- Cost budgets per skill enable per-user metering and KPI tracking.

## Operational implications
- Skill version appears in traces; regressions attributable to a skill version change.

## Consequences
- Adding a new capability requires a skill manifest + eval fixtures before first use in production.

## Related decisions
D-020 (LangGraph invokes skills), D-029 (MCP boundary)
