# ADR-002 — FastAPI Backend and Streamlit Frontend

- **Status:** Accepted — user-approved 2026-12-04
- **Related decisions:** D-018; PRD D-005 (Streamlit-only MVP confirmed)

## Context
Web-first MVP; a future React frontend and mobile clients must not be blocked. The UI must stay replaceable.

## Problem statement
Select an API framework and MVP presentation layer that maximize velocity while keeping the API contract canonical.

## Decision
- **FastAPI** backend with **Pydantic v2** request/response schemas; OpenAPI generated and published as the contract.
- **Streamlit** as the MVP frontend, implemented as a **thin client**: it may only import the generated API client. It never imports repositories, models, or infrastructure; it holds no DB credentials.
- Business logic, validation, and authorization live only in the backend.

## Alternatives considered
- Django REST + templates: heavier, weaker async story.
- React from day 1: higher initial cost for the MVP; Streamlit validates flows faster; React migration is a Phase 3 evaluation (open decision X11).
- Gradio: less suitable for multi-page structured workflows.

## Advantages
- Fast API iteration with automatic docs and typed schemas; simplest credible MVP UI.
- The OpenAPI contract makes the frontend replaceable without backend change.

## Disadvantages
- Streamlit rerun model and limited component control cap UX polish and accessibility; WebSocket session model complicates some interactions.
- Two deployables from day one (API + UI) — accepted for the isolation benefit.

## Security implications
- Streamlit service needs no data credentials; only an API token/session. Backend is the sole enforcement point (authz cannot be bypassed via UI logic).
- Streamlit apps must never embed secrets; S3 access is via presigned URLs issued by the API.

## Cost implications
Small second Fargate service; modest additional (~10–20%) compute vs single service.

## Operational implications
UI deploys independently; API versioning must keep backward compatibility for the deployed UI (contract tests).

## Consequences
- CI import-lint: `streamlit_app/` may import only the API client package.
- All state, auth, and metering flow through API endpoints.

## Related decisions
D-017 (monolith), D-020 (LangGraph), open X11 (React, Phase 3)
