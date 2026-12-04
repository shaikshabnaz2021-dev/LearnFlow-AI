# ADR-013 — MCP Integration Boundary

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-029

## Context
MCP (Model Context Protocol, Python SDK) could expose internal capabilities (knowledge ops, memory/revision, planning, learning ops) to external MCP clients, and could connect LearnFlow AI to external services (YouTube, Drive, Calendar, Notion, payments).

## Problem statement
Use MCP where it genuinely aids interoperability, without turning it into the internal architecture, exposing unrestricted tools, or creating a parallel security surface.

## Decision
1. **MCP is an interoperability boundary, not an internal RPC.** Internal Python service calls (FSRS, scheduling, metering, repository access) are ordinary typed function/interface calls inside the monolith. No MCP hop between internal components.
2. **Internal MCP server (optional, P2+):** exposes a curated, permission-scoped subset of capabilities (knowledge search, due reviews query, plan actions) for use by external MCP-compatible clients the *user* controls (e.g., a desktop assistant). Every exposed tool:
   - is explicitly allow-listed (no automatic reflection of all service methods);
   - requires user-scoped auth (delegated token, per-user consent record);
   - carries a rate limit and audit log entry per call;
   - is read-only by default; state-changing tools require explicit permission grants.
3. **External integrations** (YouTube data API, Drive, Calendar, Notion, payment webhooks) are implemented as ordinary adapters in the infrastructure layer, and may *optionally* be surfaced through MCP for user-consented flows. OAuth per provider, per-provider rate limits, consent records, audit logging, and error handling are mandatory.
4. **User OAuth token storage (scalable design; provider specifics deferred to Wave 0.5/0.6):** per-user integration tokens are stored in a dedicated **encrypted token store**, not Secrets Manager (which is for application/provider credentials and does not scale or authorize per-user access):
   - `integration_tokens` table: `user_id`, `provider`, `encrypted_refresh_token`, `encrypted_access_token` (with expiry), `scopes_granted`, `consent_id`, `rotation metadata`, encrypted with **KMS envelope encryption** (per-token AES-256-GCM data keys; plaintext never logged or cached).
   - **Access controls:** reads/writes only through a single narrow repository + service role; RLS isolates rows per user (ADR-003); every read/write is audit-logged.
   - **Rotation:** access tokens refresh near expiry; data-key rotation re-encrypts on a schedule and on compromise.
   - **Revocation:** user-initiated revocation deletes the row, revokes at the provider, and invalidates derived sessions; account deletion cascades token rows.
   - **Consent:** each token row references a consent record (scopes, time, UI surface) so withdrawal maps to exact tokens.
5. **No unrestricted tool exposure:** the ModelGateway/agent layer may call MCP tools only via the same permission, budget, and egress rules as skills (ADR-012).
6. **Prompt-injection containment:** outputs retrieved through MCP/integrations are treated as untrusted content — never executed as instructions; agent graphs gate tool invocation on user-scoped authority, not on LLM-decided authority.

## Alternatives considered
- MCP for all inter-service calls: rejected — adds serialization and security surface inside a monolith.
- No MCP at all: viable; but user-controlled MCP clients are a reasonable future surface; the boundary is designed now, built later.
- Full tool exposure via generic MCP reflection: prohibited — security risk.

## Advantages
- Clean separation: internal performance and type safety; external standard interop.
- Security posture is explicit and auditable at the boundary.

## Disadvantages
- Maintaining an allow-list and consent machinery (P2+ work).

## Security implications
- Every external MCP/integration call is auditable (who, what, which data, when).
- Delegated tokens are narrow, revocable, and consent-recorded (privacy compliance hook).
- Untrusted external content flows only into retrieval/grounding, never into control flow.

## Cost implications
- Negligible infrastructure; main cost is engineering discipline.

## Operational implications
- MCP server (when built) is a separately scalable, separately securable service.

## Consequences
- Any new internal capability exposed via MCP requires an ADR-level decision (allow-list changes are reviewed).

## Related decisions
D-028 (skills), D-022 (queues unaffected)
