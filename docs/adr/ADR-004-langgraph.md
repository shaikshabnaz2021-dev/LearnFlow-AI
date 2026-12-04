# ADR-004 — LangGraph Agent Orchestration

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-020

## Context
Five agents (Knowledge, Memory, Tutor, Visual, Application) must share retrieval, generation, and state-writing steps with checkpointing and retries. PRD requires the Study Coach to remain a deterministic Python service, not a sixth agent.

## Problem statement
Choose an orchestration mechanism for multi-step, stateful AI workflows that is observable and testable, without letting non-deterministic components own scheduling, billing, or authorization.

## Decision
- **LangGraph** as the agent orchestrator. Each agent is a graph of nodes; nodes call **versioned Agent Skills** (ADR-012) and the deterministic domain services.
- Deterministic domains (FSRS, Study Coach timetable, metering, billing, authorization, availability/conflict computation) live in the Python domain layer and are invoked as **tools by the graphs**, never replaced by LLM reasoning. The Study Coach AI-assist node may narrate/decompose goals but computes nothing.
- Graph state is Pydantic-typed; every run is traced (ADR-010) with token/cost accounting.
- Visual and Application agents are designed now but their user-facing features ship in the P1 track (PRD §14).

## Alternatives considered
- Plain async Python pipelines: workable, but loses checkpointing, retries, and graph-level observability.
- AutoGen/CrewAI: less deterministic control flow; heavier multi-agent ceremony; Phase 0 brief forbids duplicate agent capabilities.
- LlamaIndex agents: stronger in RAG chaining, weaker in custom multi-step domain integration.

## Advantages
- Explicit state machine per agent; human-auditable control flow; checkpoint/resume for long jobs.
- Skills remain independently testable; deterministic services remain pure and golden-tested.

## Disadvantages
- LangGraph API churn risk (pin version; adapter layer around graph construction).
- Team must learn graph semantics; risk of over-modeling simple flows (rule: linear flows stay plain functions).

## Security implications
- No agent can call external services except via whitelisted, permission-checked tools; the ModelGateway is the only egress path for LLM calls.
- Agent outputs that affect state (e.g., creating cards) pass validation schemas before persistence.

## Cost implications
Each graph node's LLM call carries a token budget; per-run cost recorded for metering.

## Operational implications
- Tracing must cover graph runs end-to-end (ADR-010); replaying a failed run from checkpoint is an SRE runbook item.

## Consequences
- Determinism boundary (PRD/tech-stack §) is test-enforced: no `domain/` module imports LangGraph.
- Adding a sixth agent requires a new ADR.

## Related decisions
D-021 (ModelGateway), D-028 (skills), D-029 (MCP boundary)
