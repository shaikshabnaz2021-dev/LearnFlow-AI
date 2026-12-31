# Parallel Development Model — LearnFlow AI

## Roles

| Track | Agent | Role | Tooling |
|-------|-------|------|---------|
| **A** | **Claude Code** | Backend implementation (Python / FastAPI / PostgreSQL / Alembic / tests) | `claude` CLI (`claude -p "<self-contained brief>"`, run in the task worktree; auth via FreeLLM env vars in `.claude/settings.local.json`) |
| **B** | **Google Stitch** | UI design exploration — one screen ahead of Codex | Google Stitch (web); exports land in `docs/ui-reference/<screen>/` |
| **C** | **Codex** | UI implementation (Streamlit) against approved Figma frame | `tool::codex::codex_exec` |
| **D** | **Kiro** | Orchestration: coordinate all tracks, Jira tickets, git/worktrees, PRs, traceability | This session |

## Hard rules — never violate

1. **Kiro never implements.** Kiro reads context, writes the brief, calls `claude -p` or `codex_exec`, and reports results. Kiro does not write application code, run tests, or fix bugs itself.
2. **Backend always goes to Claude Code.** Python, FastAPI, PostgreSQL, Alembic, tests — exclusively via the `claude` CLI. Never use `wf-coder`, `bundled://feature-pipeline`, or any Kiro workflow agent for implementation.
3. **UI implementation always goes to Codex.** Streamlit screens, components, API wiring — exclusively via `tool::codex::codex_exec`. Never use a workflow agent for UI implementation.
4. **Stitch output is never handed directly to engineering.** Per ADR-011, all Stitch exports require review and promotion to Figma (canonical) before Codex can build from them. No code is written from a Stitch export directly.
5. **Figma is the canonical design source.** Stitch is exploration only. ADR-011 is the governing decision; it must not be overridden.
6. **No track blocks another.** Backend does not block UI design; UI design does not block backend; Codex uses mocks/contracts when the backend is not ready.

## Track A — Claude Code Queue (priority order)

1. Backend Stabilization — auth gaps (`PATCH /me`, subscription, portal), 501 cleanup
2. Knowledge Engine — notes/concepts/mindmap/infographic generation APIs wired end-to-end
3. Memory Engine — card CRUD, weak-concept tracking, mastery aggregation
4. FSRS & Active Recall — review scheduling, due queue, lapse handling
5. Analytics Services — streak calculation, recall trends, plan adherence

## Track B — Google Stitch Queue (priority order)

Stitch stays **one screen ahead** of Track C. It designs the next screen before Codex needs it, so the Figma review gate is never on the critical path.

Stitch deliverables per screen:
1. Read the approved UI spec (`docs/spec/07-UI-UX-DESIGN.md`) and existing design system (`docs/ui-reference/stitch-dashboard/learnflow_ai_design_system.md`).
2. Generate the next pending screen in Stitch; apply the established color tokens, typography, spacing, and component patterns.
3. Design all three breakpoints: desktop (1440px), tablet (768px), mobile (375px).
4. Include all four states: loading, empty, error, success.
5. Compare the new design against previously completed screens for consistency.
6. Export artifacts to `docs/ui-reference/<screen>/` — images and a `design-spec.md` with layout annotations.
7. Produce a `handoff.md` in the same folder: component inventory, token mapping, responsive rules, state descriptions, and Codex implementation notes.
8. Mark the design as `Stitch-exploration` in the file header; promotion to Figma (canonical) is a separate, reviewed step per ADR-011.

Pending Stitch screens (priority order):
1. Dashboard — 10 components, all states *(stitch-dashboard export exists; needs promotion review)*
2. Today's Learning — topic card, switch-topic CTA, source preview
3. Knowledge Bank — source list, add source, ingest status, notes viewer
4. Memory Vault — weak concept bars, mastery drill-down, card browser
5. Smart Revision — FSRS due queue, review session, rating UI

## Track C — Codex Queue (priority order)

Codex builds only against an approved Figma frame. If Figma promotion is pending, Codex uses the Stitch `handoff.md` as a draft reference with mock data until the frame is approved.

1. Dashboard — compose all 10 components, real API wiring, loading/error/empty states
2. Today's Learning — topic card, switch-topic CTA, source preview
3. Knowledge Bank — source list, add source, ingest status, notes viewer
4. Memory Vault — weak concept bars, mastery drill-down, card browser
5. Smart Revision — FSRS due queue, review session, rating UI

Codex deliverables per screen:
1. Implement the approved design in Streamlit, reusing existing components and design tokens.
2. Connect to live backend APIs (or contract mocks when API is not ready).
3. Capture Playwright screenshots for all states.
4. Compare screenshots against the design reference image in `docs/ui-reference/<screen>/`.
5. Correct visual and functional mismatches before marking the screen complete.

## Track D — Kiro Orchestration Rules

1. Keep all three tracks moving concurrently. When one agent finishes, immediately queue its next task.
2. Never let a backend dependency block a UI task (Track B or C) — use mocks/contracts instead.
3. Stitch designs before Codex implements: Track B must be one screen ahead of Track C. If Stitch falls behind, pause Codex's current screen and unblock Stitch first.
4. Backend implementation → Claude Code CLI only. Kiro gathers context, then runs `claude -p "<brief>"` in the task worktree and reports back.
5. UI implementation → `tool::codex::codex_exec` only.
6. After both backend (Track A) and UI (Track C) sides of a feature land, run the integration check before marking the feature complete.
7. Report all three queue states to the user after any track completes a task.
8. Maintain design-to-implementation traceability: every Codex screen must link to its Stitch export path and (once promoted) its Figma frame ID in the traceability matrix.
9. Create and update Jira tickets for every screen: one ticket per Stitch design → one ticket per Codex implementation. Link each to its PRD FR-ID.
10. Manage independent git branches/worktrees per the worktree convention below. Validate, commit, push, and raise PRs when work is complete.

## Contract-First Integration Rule

Before Codex builds a screen that needs an endpoint not yet implemented:
- Kiro produces an API contract doc under `docs/spec/contracts/<feature>.md`
- Codex builds against the contract (mock data acceptable)
- Claude Code implements to the same contract
- Integration test confirms both sides match before merge

## Design-to-Implementation Gate (ADR-011)

```
Stitch export (exploration)
        │
        ▼ design review (accessibility, states, responsive, consistency)
Figma frame (canonical)
        │
        ▼ Figma Dev Mode + design-tokens export
Codex implementation (Streamlit)
        │
        ▼ Playwright screenshot comparison
Integration-tested screen
```

A PR that adds a new screen must include the Figma frame link in the PR template. PRs without this link (or a declared "reuses existing pattern" exception) are not mergeable. This is a CI-stage check per ADR-011.

## Traceability Chain (per screen)

`PRD FR-ID → Jira story → Stitch export path → Figma frame ID → API endpoint → DB table → Test case → Release`

The traceability matrix (`docs/planning/traceability-matrix.md`) must include the Stitch export path and Figma frame ID columns once a screen is designed. A screen without these entries is incomplete.

## Worktree Convention

Each agent gets its own worktree branched from `develop`:
- Backend: `.worktrees/<task>-backend` → branch `feat/<task>-backend`
- UI design: `docs/ui-reference/<screen>/` committed to `feat/<screen>-design` branch
- UI implementation: `.worktrees/<task>-ui` → branch `feat/<task>-ui`

Base commit for all branches: `486e3530f239179381f6b248a942530ce095c9c5` (HEAD of `develop`)
