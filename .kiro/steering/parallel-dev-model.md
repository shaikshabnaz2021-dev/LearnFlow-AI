# Parallel Development Model — LearnFlow AI

## Roles

| Agent | Role | Tooling |
|---|---|---|
| **Kiro** | Spec, orchestration, contracts, review, decisions | This session |
| **Claude Code** | Backend implementation (Python / FastAPI / PostgreSQL) | `wf-coder` via `bundled://feature-pipeline` or `workflowPrompt` |
| **Codex** | UI implementation (Streamlit) | `tool::codex::codex_exec` |

## Continuous Parallel Queue

Two queues run independently. Neither waits for the other unless a hard dependency exists.
Integration happens when both sides of a feature are ready (API + UI screen).

### Claude Queue — Backend (priority order)
1. Backend Stabilization — auth gaps (`PATCH /me`, subscription, portal), 501 cleanup
2. Knowledge Engine — notes/concepts/mindmap/infographic generation APIs wired end-to-end
3. Memory Engine — card CRUD, weak-concept tracking, mastery aggregation
4. FSRS & Active Recall — review scheduling, due queue, lapse handling
5. Analytics Services — streak calculation, recall trends, plan adherence

### Codex Queue — UI (priority order)
1. Dashboard — compose all 10 components, real API wiring, loading/error/empty states
2. Today's Learning — topic card, switch-topic CTA, source preview
3. Knowledge Bank — source list, add source, ingest status, notes viewer
4. Memory Vault — weak concept bars, mastery drill-down, card browser
5. Smart Revision — FSRS due queue, review session, rating UI

## Contract-First Integration Rule

Before Codex builds a screen that needs an endpoint not yet implemented:
- Kiro produces an API contract doc under `docs/spec/contracts/<feature>.md`
- Codex builds against the contract (mock data acceptable)
- Claude implements to the same contract
- Integration test confirms both sides match before merge

## Worktree Convention

Each agent gets its own worktree branched from `develop`:
- Backend: `.worktrees/<task>-backend` → branch `feat/<task>-backend`
- UI: `.worktrees/<task>-ui` → branch `feat/<task>-ui`

Base commit for all branches: `486e3530f239179381f6b248a942530ce095c9c5` (HEAD of `develop`)

## Orchestration Rules for Kiro

1. Keep both queues moving. When one agent finishes, immediately queue the next task for it.
2. Never let a backend dependency block a UI task — use mocks/contracts instead.
3. Launch backend task as `workflowPrompt` workflow (wf-coder + wf-code-reviewer loop).
4. Launch UI task via `tool::codex::codex_exec`.
5. After both sides of a feature land, run integration check before marking feature complete.
6. Report queue state to user after each agent completes a task.
