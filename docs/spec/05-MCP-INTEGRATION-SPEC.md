# 05 — LearnFlow AI — MCP and External Integrations Specification

- **Status:** Wave 0.5 — Pending Review
- **Version:** 0.1
- **Fixed inputs (approved):** ADR-013 (MCP boundary), ADR-005 (ModelGateway), 03-SYSTEM-ARCHITECTURE (TokenStorePort, ports), D-029 (encrypted token store), PRD v0.4

## 1. Boundary restated (binding)

MCP is an **interoperability boundary** (ADR-013): internal Python calls stay internal; external tools are allow-listed, consented, audited; untrusted content never drives control flow. Internal MCP server exposure is **P2+** — the surface is specified here so Wave 0.6 (API) designs compatible contracts.

## 2. Internal capability surface (for external MCP clients, P2+)

| Capability group | Exposed tools (allow-listed) | Read/write | Notes |
|---|---|---|---|
| Knowledge operations | `search_sources`, `get_source`, `get_notes`, `get_concepts` | R | RLS-scoped to the delegating user |
| Memory & revision | `get_due_reviews`, `get_recall_strength`, `get_weak_concepts`, `answer_card` (grade) | R / W (grade only) | FSRS computes; grade is a user action recorded as such |
| Study planning | `get_today_plan`, `propose_reschedule` (returns deterministic proposal) | R / R | Applying a reschedule requires in-app confirmation (P2: explicit MCP grant) |
| Learning ops | `get_progress_summary`, `get_streak` | R | Analytics reads |

Rules: read-only by default; every call rate-limited per user+client; every call audited (who, which tool, what data, when); delegated tokens narrow, revocable, consent-recorded; **no** tool exposes another tenant's data (RLS enforced at the port layer).

## 3. External integrations (adapters in infrastructure layer)

| Integration | Purpose | Track | Auth | Key risks/limits |
|---|---|---|---|---|
| YouTube Data API | Metadata, captions access for import | MVP (complements S1; caption fallback remains) | API key (app-level, Secrets Manager) + OAuth where user-scoped | ToS, quota; S1 skill abstracts (R1) |
| Google Drive | Source import (PDFs/docs) | P2 | OAuth 2.0 per user → token store | Scope creep; consent UX |
| Google Calendar | Plan sync (two-way) | P2 | OAuth 2.0 → token store | Conflict rules; TZ (IST-aware) |
| Notion | Import/export of notes | P2 | OAuth 2.0 → token store | Rate limits; content mapping |
| Notifications (email) | Digests, billing | P2 (in-app MVP) | Provider key (app-level) | Deliverability |
| Payment provider | Checkout/portal/webhooks | MVP (X6: Razorpay/UPI vs Stripe) | Provider-neutral PaymentPort; webhook signature verify | India-first rails; idempotency |

### 3.1 Integration adapter pattern (all providers)

```mermaid
flowchart LR
    UC[Use case / skill] --> PORT[Provider-neutral Port<br/>e.g. CalendarPort, DrivePort, PaymentPort]
    PORT --> ADP[Adapter: provider impl]
    ADP --> TS[TokenStorePort<br/>per-user OAuth tokens<br/>KMS envelope encrypted]
    ADP --> RL[Rate limiter<br/>per user + per provider]
    RL --> EXT[External provider API]
    ADP --> AUD[(Audit log)]
    EXT -->|webhook/callback| HOOK[Webhook endpoint<br/>signature verify + idempotency]
    HOOK --> UC
```

- Adapters implement ports (03-SYSTEM-ARCHITECTURE §3); domain logic never imports provider SDKs.
- App-level provider credentials → Secrets Manager; **user OAuth tokens → encrypted token store only** (D-029).
- Every adapter: contract tests with recorded fixtures; failure modes mapped to the error taxonomy (04 §G/H).

### 3.2 OAuth flows (Drive/Calendar/Notion pattern)

1. User initiates connect in-app; backend generates state (CSRF-safe, short-lived) and redirect.
2. Provider consent screen (minimum scopes; no offline-access beyond refresh).
3. Callback: code exchange server-side; tokens (access + refresh) encrypted into `integration_tokens` (user_id, provider, scopes, consent record).
4. Consent record: scopes, timestamp, surface — withdrawal revokes tokens (row delete + provider revoke).
5. Rotation: access refresh near expiry; data-key rotation per schedule; compromise → revoke + re-consent.
6. Audit: connect, refresh, every API use (tool + data class), disconnect.

### 3.3 Webhooks (payments)

- Signature verification, replay protection (timestamp window), **idempotency keys** (provider event id → processed-events table) before any state change.
- Plan-state transitions remain deterministic domain logic; webhooks only deliver facts.

## 4. Rate limits, quotas, and abuse prevention

| Surface | Limit (initial) | Enforcement |
|---|---|---|
| Public API (per user) | 100 req/min | 429 + Retry-After (NFR-14) |
| AI generation jobs (per user/day) | plan-metered (Free 20 / Pro 300) | job dispatch gate (deterministic) |
| External provider calls (per user) | provider-advised + local cap (e.g. Drive 10 imports/min) | adapter rate limiter + backoff |
| MCP client (P2) | 60 calls/min/user/client | port layer |

## 5. Error handling and resilience

- Provider 5xx/timeout → adapter backoff (3), then user-visible failure with retry (job stays resumable where applicable).
- Quota exhaustion → distinct error code, user guidance, no silent data loss.
- Webhook failure → dead-letter queue for events (replay tool, D-022 discipline).
- Consent withdrawal mid-flight → in-flight reads finish; no new calls; audit shows revocation time.

## 6. Security and privacy

- Egress classification per provider (what user data may leave, to whom); India DPDP consent alignment (Wave 0.8 spec).
- Imported content = untrusted data (R18): never executed as instructions (04 §B/E gating).
- Secrets only in Secrets Manager (app-level) and the encrypted token store (per-user).
- Full audit trail for integration access, exportable for compliance (Wave 0.8).

## 7. Decisions, risks, open points

- **D-035 (new, Proposed):** Integration adapter pattern + token-store flow as §3.1–3.2; internal MCP server deferred to P2 with the §2 surface frozen for API compatibility.
- **D-036 (new, Proposed):** Webhook ingestion standard (signature verify, replay window, idempotent event processing via processed-events table) applied to all providers incl. payments (X6).
- Risks: R19 (YouTube API quota/ToS changes block imports — mitigation: S1 abstraction, audio-upload fallback), R20 (OAuth consent/refresh UX friction degrades adoption — mitigation: minimal scopes, clear consent records, P2 build).
- Open: X6 payment provider; X15 (per-provider scope lists finalized at P2 build time); X16 (email provider selection, P2).
