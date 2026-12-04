# ADR-011 — Stitch, Figma and Jira Workflow

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-027

## Context
UI design must move fast (Stitch exploration) while maintaining a canonical, reviewed source of truth (Figma) and a traceable backlog (Jira).

## Problem statement
Standardize a design-to-development workflow that prevents unreviewed AI-generated designs from leaking into production code, and ties every screen to requirements and tickets.

## Decision
Workflow: `Google Stitch (exploration) → Figma (canonical) → Jira (implementation) → Testing → Deployment`

- **Stitch** is used only for generating and comparing early interface concepts and alternative layouts. All Stitch output requires review; it is never directly handed to engineering.
- **Figma is the canonical design source.** All production screens, components, states (loading/empty/error/success), tokens, and responsive rules are finalized in Figma. Components use the naming and versioning conventions of the design system doc.
- **Jira** receives stories with links to the approved Figma frames and to PRD FR-IDs. A story without a Figma link (or a declared "reuses existing pattern") is not Ready.
- **Handoff** uses Figma's Dev Mode plus a generated design-tokens export consumed by the Streamlit theme config.
- The traceability chain `PRD FR → Jira story → Figma frame → API endpoint → DB table → test` is populated per wave (existing traceability matrix).

## Alternatives considered
- Skipping Stitch (design from scratch in Figma): slower exploration.
- Using Stitch output directly as build reference: rejected — quality and accessibility unverified; explicit prohibition per brief.
- Linear/Jira alternatives: Jira selected by organizational preference (Phase 0 brief).

## Advantages
- Fast divergent exploration, controlled convergence to a canonical, accessible, reviewed design.
- Screens and tickets remain traceable to requirements, supporting the no-silent-change rule.

## Disadvantages
- Two design tools require a documented transition (Stitch export → Figma rebuild, not copy-paste of screenshots).

## Security implications
- Design files must not contain real user data in mockups; use synthetic sample content.

## Cost implications
- Stitch free; Figma Professional per-seat; Jira free tier adequate for MVP team.

## Operational implications
- Design review gate: a Figma frame is "production-ready" only after a review checklist (states, a11y, responsive, error cases) is passed.

## Consequences
- No UI code is written from Stitch output directly; this is a CI-stage review check (PR template includes the Figma frame link).

## Related decisions
D-028 (skills — design-related skills inherit this gate), D-024 (agent boundaries unaffected)
