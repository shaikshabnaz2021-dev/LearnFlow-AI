# ADR-005 — ModelGateway and Hybrid Inference

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-021; open X1, X2, X4, X5

## Context
Multiple LLM needs (notes, Q&A, cards, exercises, embeddings, transcription) with different cost/latency profiles. Cost ceiling (NFR-7) and privacy constraints. Ollama may serve cost-sensitive or privacy-sensitive workloads later, but is unvalidated.

## Problem statement
Integrate model providers without leaking provider specifics into domain logic, while enforcing budget, retry, cost, and data-egress rules — and keep the option of private inference open.

## Decision
- Implement an internal **provider-neutral ModelGateway** interface: `complete`, `embed`, `stream`, plus `generate_structured` (P1). Adapters: **OpenAI** (initial provider) and **Ollama** (optional, behind the same interface).
- **Model-specific code exists only in gateway adapters.** Domain and application code depends on capability profiles (e.g., `text-gen/standard`, `text-gen/cheap`, `embedding/default`), resolved to concrete models by configuration (open X1/X2).
- Gateway enforces per-call: timeout, retry with exponential backoff (idempotent calls only), token budget, cost accounting (recorded per request/user/job), and a **data-egress classification** (which payload fields may go to which provider).
- Provider failures degrade gracefully (queue retries, user-visible job status); no silent fallback that changes privacy posture.

## Alternatives considered
- Direct OpenAI SDK everywhere: couples domain logic to vendor; no budget control.
- LiteLLM as the router: acceptable adapter *inside* the gateway, but the boundary must be ours (interface stability, egress rules, cost hooks); vendor SDKs may change.
- Ollama-only: quality/capability risk; not benchmarked (open X5).

## Advantages
- Swap/parallel providers per capability without touching agents or skills.
- Single choke point for cost caps, egress rules, and telemetry.
- Clean path to private inference if benchmarks justify it.

## Disadvantages
- One more internal abstraction to maintain; capability-profile design must avoid leaky vendor concepts.

## Security implications
- Only the gateway may hold provider API keys (from Secrets Manager). Egress classification prevents sending non-required personal data in prompts; user content is the user's own material.
- Ollama, when used, runs on private EC2, never exposed publicly; no egress needed.

## Cost implications
- Routing cheap workloads to cheaper profiles is a config change; cost per user/request recorded for the KPI (≤ $1.50/active Free user/mo target, re-baselined for INR pricing).

## Operational implications
- Provider outages surface as retryable job errors (ADR-006) with alerting; capability→model mapping is versioned configuration.

## Consequences
- Deferred: exact models, embedding model/dims (X1/X2), transcription provider (X4), Ollama hardware (X5) — all gated on benchmarks, resolved at the stated milestones.

## Related decisions
D-022 (SQS), D-020 (LangGraph), D-030 (complexity posture)
