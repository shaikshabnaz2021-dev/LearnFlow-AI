# ADR-008 — Cognito Identity Management

- **Status:** Accepted — user-approved 2026-12-04 (candidate IdP; final configuration deferred, open X7)
- **Related decisions:** D-024; final configuration deferred to Phase 1 S1, open X7

## Context
Multi-user B2C SaaS, India-first, MVP needs email/password auth, later Google OAuth (PRD D1 default: P2). Auth introduces security risk and vendor lock-in considerations.

## Problem statement
Select an identity provider approach that supports sign-up/sign-in, JWT issuance for API authorization, and future OAuth — without hand-rolling security.

## Decision
Adopt **Amazon Cognito** as the **candidate** identity provider for the MVP. Final configuration deferred to open decision X7: hosted UI vs custom UI, user-pool settings, MFA policy, and password policy are settled at Phase 1 S1 after auth flow design. FastAPI verifies Cognito-issued JWTs locally (JWKS) — no per-request call to Cognito.

## Alternatives considered
- Auth0: capable but another vendor + per-MAU cost; AWS-native is simpler given the stack.
- Firebase Auth: solid, but couples auth to Google ecosystem and a separate JWT validation path.
- Hand-rolled auth: rejected — security risk, MFA/OAuth reimplementation, audit complexity.

## Advantages
- JWT-based API authorization without per-request round trips; managed MFA, password reset, OAuth flows.
- IAM-native integration; same audit and secrets infrastructure.

## Disadvantages
- Cognito UX (hosted UI) is constrained; custom UI requires more work.
- Pricing model requires cost review at scale (free tier generous for MVP).

## Security implications
- Tokens short-lived, refresh-token rotation; JWKS cached with rotation.
- User-pool sign-in must be protected from abuse (rate limiting, lockout); audit events exported to CloudWatch.
- Authorization decisions (what a user may access) are enforced in FastAPI, keyed by Cognito `sub` as `user_id` — Cognito authenticates, the backend authorizes.

## Cost implications
Free tier ample for MVP MAU; cost review at scale milestone.

## Operational implications
- User-pool configuration is IaC-managed (Terraform), not console-tweaked.
- Account recovery flows must be tested before launch (Wave 0.9 checklist).

## Consequences
- If Cognito proves limiting during Phase 1 S1 auth design, a documented ADR supersedes this with an alternative (Auth0/Firebase) — decision is a candidate, explicitly reversible at X7.

## Related decisions
D-017, D-023 (AWS runtime), open X7
