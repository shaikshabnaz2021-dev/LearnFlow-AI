# 01 — LearnFlow AI — Product Requirements Document

- **Status:** Wave 0.2 — approval-readiness pass — Pending Review
- **Version:** 0.4
- **Owner:** Product Manager / Solution Architect
- **Related docs:** `02-TECH-STACK.md`, `docs/spec/decisions/DECISION-LOG.md`

> **Wave 0.2 scope amendment (user-directed, recorded not silent):** market changed to India-first; pricing hypothesis ₹149/month; Visual Learning Studio, Application Coach, and expanded analytics re-scoped from MVP to **P1** (not MVP release blockers). Full list in §14.

---

## 1. Product Vision and Positioning

### 1.1 Vision Statement

Every learner deserves a companion that understands what they study, remembers what they have learned, reminds them at the right moment, and coaches them until they can apply knowledge confidently in the real world.

### 1.2 Positioning

**LearnFlow AI — Your Personal AI Learning and Memory Companion.**

- Product promise: **Learn anything. Understand deeply. Remember longer. Apply confidently.**
- Market: **India-first** B2C SaaS, with potential for broader markets (design must not hardcode locale assumptions: pricing displayed in INR first, i18n-ready strings, UTC + IST-aware scheduling).
- Multi-user B2C SaaS. ₹149/month Pro pricing is an **initial hypothesis, not a validated price**.

- Not another note-taking app: notes are a by-product, not the product.
- Not another chatbot tutor: conversation is one of several delivery modes for a structured learning lifecycle.
- The differentiator is the **closed loop**: content in → understanding built → memory scheduled and reinforced → application practiced → gaps measured and re-planned.

### 1.3 Mission

Help learners understand information, retain knowledge, retrieve it when needed, and confidently apply it in real-world situations.

### 1.4 Core Learning Lifecycle (product backbone)

`Discover → Understand → Visualize → Plan → Remember → Apply → Improve`

Every feature, user story, and metric must map to at least one lifecycle stage. Features that serve no lifecycle stage are out of scope by definition.

### 1.5 Core Modules

| # | Module | Lifecycle stages served |
|---|--------|--------------------------|
| 1 | Knowledge Bank | Discover, Understand |
| 2 | AI Knowledge Engine | Understand, Improve |
| 3 | Visual Learning Studio | Visualize, Understand — **P1** |
| 4 | AI Study Coach | Plan, Improve |
| 5 | Memory Coach | Remember, Improve |
| 6 | Application Coach | Apply, Improve — **P1** |
| 7 | Learning Analytics | Improve (all stages measured) |

### 1.6 Platform Strategy

- **Web-first MVP** with Streamlit as the initial interface.
- **FastAPI backend** with an API-first contract (OpenAPI) so future web and mobile clients consume the same APIs the Streamlit UI consumes. The Streamlit app is a thin client; no business logic lives in it.
- Migration path from Streamlit MVP to a dedicated frontend (React/Next.js) in Phase 3+ is a stated non-goal for Phase 1 but must not be blocked by Phase 0 decisions.

### 1.7 Explicit Non-Goals (MVP)

- Real-time collaboration / shared knowledge banks.
- Native mobile apps.
- Public marketplace of shared decks/courses.
- Live tutoring sessions with humans.
- Offline-first support.

---

## 2. Target Users and Personas

### 2.1 Persona 1 — Aisha, 19, University Student (primary)

- Studies computer science; heavy use of YouTube, lecture PDFs, slides.
- **Pain:** rereads notes, forgets 80% before exams, cannot convert videos into notes.
- **Jobs to be done:** turn a 45-minute lecture into structured notes and revision cards; know what to revise today.
- **Success:** passes exams with less cramming; spends < 10 min/day managing the system.
- **Willingness to pay:** low as student → freemium with student-friendly paid tier.

### 2.2 Persona 2 — Daniel, 31, Working Professional Upskilling (primary)

- Learns cloud/AI/ML evenings and weekends for career growth.
- **Pain:** fragmented time; abandons courses; cannot retain across weeks.
- **Jobs to be done:** 30-minute focused study blocks, a realistic timetable that adapts when he misses days, proof of skill for interviews.
- **Success:** completes a certification path; can answer applied questions in interviews.
- **Willingness to pay:** moderate-high; the interview-application angle justifies Pro.

### 2.3 Persona 3 — Priya, 27, Technical Learner / Career Switcher (secondary)

- Switching from QA to ML engineering; needs applied practice and project-shaped learning.
- **Jobs to be done:** practice applying concepts to realistic problems; track competency gaps.
- **Willingness to pay:** moderate; values Application Coach and Analytics.

### 2.4 Persona 4 — Ken, 55, Lifelong Learner (secondary)

- Learns history, finance, languages for personal growth.
- **Pain:** overwhelmed by AI tools; needs simplicity and gentle reminders.
- **Willingness to pay:** low; free tier must satisfy most needs; simplicity is a requirement, not a nice-to-have.

### 2.5 Anti-persona (not served in MVP)

- Institutions/schools needing class management, teacher dashboards, bulk licensing (Phase 4+ / B2B track, separate evaluation).

---

## 3. User Journeys

### 3.1 Journey A — "Lecture video to retained knowledge" (Aisha, primary flow)
1. **Discover/Understand:** Aisha pastes a YouTube lecture URL into the Knowledge Bank. (MVP)
2. Source is imported: transcript extracted, cleaned, chunked, embedded. (MVP)
3. **Understand:** AI Knowledge Engine generates structured learning notes with concept extraction and source citations. (MVP)
4. **Visualize:** Visual Learning Studio produces a mind map and an infographic of the lecture's core concepts. (P1)
5. **Plan:** Study Coach proposes a 5-day learning plan fitted to her free slots. (MVP)
6. **Remember:** Memory Coach converts key concepts into memory cards; FSRS schedules first reviews. (MVP)
7. **Apply:** Application Coach generates 2 applied exercises; Aisha answers; the system evaluates. (P1)
8. **Improve:** Memory Analytics shows recall strength per concept and study-plan adherence; weak concepts feed re-planned revision. (MVP, core scope)

**Exit criteria for MVP:** steps 1, 2, 3, 5, 6 and 8 (MVP-scoped) work end-to-end for a YouTube URL and a PDF. Steps 4 and 7 are P1 and are explicitly **not** MVP acceptance criteria; the P1 track completes the full 8-step journey.

**MVP module confirmation:** Knowledge Bank (MVP) · AI Knowledge Engine (MVP) · Memory Coach incl. FSRS, Active Recall, due queue, weak-concept identification (MVP) · AI Study Coach deterministic timetable, today plan, rescheduling (MVP) · core Memory Analytics — review history, recall trends, concept memory status, plan adherence (MVP). Visual Learning Studio (P1) · Application Coach (P1) · expanded analytics (P1). The five-agent architecture is preserved; the Visual and Application agents are designed now and activated in the P1 track.
### 3.2 Journey B — "Reschedule my week" (Daniel)

1. Daniel missed two planned sessions.
2. Study Coach detects missed reviews/lessons, proposes a reschedule that keeps FSRS intervals roughly intact and respects his remaining free slots.
3. One tap: "Apply reschedule" → calendar and reminders update.

### 3.3 Journey C — "Interview readiness" (Priya)

1. Priya asks the Tutor Agent a conceptual question; answers come with citations to her own sources.
2. Application Coach generates a mock-interview style applied question on the topic.
3. Her answer is evaluated against rubric; gaps are written back to the knowledge state and to revision scheduling.

### 3.4 Journey D — "First 5 minutes" (Ken / all new users)

1. Sign up with email.
2. Three-question onboarding: goal, topics, weekly time budget.
3. Import one sample source from a starter library.
4. First generated notes + 5 memory cards + today's plan appear within the first session. **Time-to-first-value target: < 5 minutes.**

---

## 4. Functional Requirements

Requirement IDs: `FR-<module>-<n>`. Priority: **M** (MVP), **P2** (Phase 2), **F** (future). Acceptance criteria appear in §6; traceability in §6.4.

### 4.1 Knowledge Bank (KB)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-KB-1 | Import sources: YouTube URL, PDF upload, plain text, markdown | M |
| FR-KB-2 | Import audio/video files (MVP: ≤ 200 MB, mp3/mp4/m4a/wav) with transcription | M |
| FR-KB-3 | Transcript cleaning (captions, filler, speaker labels) with raw transcript preserved | M |
| FR-KB-4 | Per-source status tracking (queued, extracting, embedding, ready, failed) with resumable retry | M |
| FR-KB-5 | Metadata capture: title, author/channel, duration, language, import date, user tags | M |
| FR-KB-6 | Duplicate detection for re-imported URLs/files (per user) | M |
| FR-KB-7 | Full-text search over user's sources and notes | M |
| FR-KB-8 | Source management: rename, tag, archive, delete (with data deletion cascade) | M |
| FR-KB-9 | Web page / article URL import | P2 |
| FR-KB-10 | Google Drive / Notion import | P2 |
| FR-KB-11 | EPUB, DOCX, PPTX | P2 |

### 4.2 AI Knowledge Engine (KE)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-KE-1 | Generate structured learning notes per source: summary, key concepts, definitions, examples, Q&A prompts | M |
| FR-KE-2 | Concept extraction with links between concepts and to source chunks (provenance) | M |
| FR-KE-3 | All generated content carries per-claim citations to source chunks | M |
| FR-KE-4 | Notes are editable by the user; edits are preserved over regeneration (regeneration creates a new version) | M |
| FR-KE-5 | Ask-your-docs: grounded Q&A over the user's Knowledge Bank with citations | M |
| FR-KE-6 | Model routing via the internal provider-neutral ModelGateway (OpenAI initial provider; Ollama optional) with capability profiles and cost tiers — ADR-005 / D-021 | M (config), F (user-facing selection) |
| FR-KE-7 | Cross-source synthesis ("compare these two lectures") | P2 |

### 4.3 Visual Learning Studio (VS) — **P1 (not an MVP release blocker)**

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-VS-1 | Generate mind map (interactive: expand/collapse, link to notes) from source/concept set | P1 |
| FR-VS-2 | Generate educational infographic (concept diagrams, process flows) | P1 |
| FR-VS-3 | Infographic gallery with viewer, download (PNG/SVG), regenerate | P1 |
| FR-VS-4 | User editing of layout labels (P1) / full drag-edit (P2) | P1/P2 |
| FR-VS-5 | Export mind map as image and as outline text | P1 |

### 4.4 AI Study Coach (SC)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-SC-1 | Generate a study timetable from: learning goals, deadline (optional), weekly availability | M |
| FR-SC-2 | Deterministic scheduling core (Python service); AI only assists goal decomposition and plan narration | M |
| FR-SC-3 | Detect missed sessions/reviews and propose rescheduling | M |
| FR-SC-4 | Focus sessions: timer, single-task view, distraction-free mode, session log | M |
| FR-SC-5 | Daily "Today" plan merging timetable + due memory reviews | M |
| FR-SC-6 | Calendar export (ICS) and Google Calendar sync | P2 |
| FR-SC-7 | Deadline-aware plan rebalancing (exam countdown mode) | P2 |

### 4.5 Memory Coach (MC)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-MC-1 | Generate memory cards (two-sided; cloze variants) from concepts, editable | M |
| FR-MC-2 | Active Recall session runner: card presentation, self-grading (again/hard/good/easy) | M |
| FR-MC-3 | FSRS scheduling per card with per-user parameter optimization | M |
| FR-MC-4 | Smart Revision queue: "due today", "leech detection", "weak concepts" views | M |
| FR-MC-5 | Recall strength estimation per concept feeding Analytics and Study Coach | M |
| FR-MC-6 | Spaced free-recall prompts (write-what-you-remember, AI-evaluated) | P2 |

### 4.6 Application Coach (AC) — **P1 (not an MVP release blocker)**

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-AC-1 | Generate applied exercises per concept (scenario, task, expected shape of answer) | P1 |
| FR-AC-2 | Evaluate free-text answers against a rubric with structured feedback | P1 |
| FR-AC-3 | Write evaluation results into knowledge state (concept mastery) | P1 |
| FR-AC-4 | Difficulty progression: beginner → applied → interview-style | P2 |
| FR-AC-5 | Project-shaped learning paths with milestones | F |

### 4.7 Learning Analytics (LA)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-LA-1 | Dashboard: study time, cards reviewed, streak, recall strength trend | M |
| FR-LA-2 | Per-concept mastery and per-source coverage | M |
| FR-LA-3 | Plan adherence (planned vs completed) | M |
| FR-LA-4 | Weak-concept report feeding Study Coach re-planning | M |
| FR-LA-5 | Weekly learning digest (in-app / email) | P2 |
| FR-LA-6 | Exportable progress reports (PDF) | P2 |

### 4.8 Platform / Cross-cutting (PL)

| ID | Requirement | Priority |
|----|-------------|----------|
| FR-PL-1 | Email/password auth + magic link; Google OAuth | M (OAuth P2 if Cognito effort is high — decision required) |
| FR-PL-2 | Learner profile: goal, interests, weekly time budget, preferred depth of detail | M |
| FR-PL-3 | Subscription tiers: Free / Pro with provider-neutral payment integration (checkout, portal, webhook-driven state); provider selection open (X6: Razorpay/UPI vs Stripe) | M |
| FR-PL-4 | Usage metering per plan (imports, AI generations, reviews) | M |
| FR-PL-5 | Data export (user's sources, notes, cards — JSON/CSV) and full account deletion (DPDP/GDPR-style) | M |
| FR-PL-6 | In-app notifications (due reviews, plan changes, job completion) | M |
| FR-PL-7 | Email notifications (digest, billing) | P2 |
| FR-PL-8 | Multi-language UI | F (content is multi-language from MVP via model capability) |
| FR-PL-9 | Admin console: user lookup, job inspection, feature flags | M (internal-only, minimal) |

---

## 5. Non-Functional Requirements

| ID | Category | Requirement (MVP target) |
|----|----------|--------------------------|
| NFR-1 | Performance | p95 API latency < 800 ms for non-AI endpoints; AI generation endpoints streaming or job-based |
| NFR-2 | Async processing | Source import (extract → chunk → embed) completes < 3 min for a 60-min video (p50), jobs queue-visible with status |
| NFR-3 | Availability | 99.5% monthly for MVP (single-region, documented RTO/RPO) |
| NFR-4 | Security | OWASP ASVS L2-aligned; encryption in transit and at rest; per-user tenant isolation enforced at the database layer via PostgreSQL RLS with transaction-scoped tenant context, plus cross-tenant negative tests in CI (see §6.1) |
| NFR-5 | Privacy | User data never used for model training; deletion within 30 days; consent records; India DPDP Act 2023 compliance alongside GDPR/CCPA for India-first market (full obligations in Wave 0.8 privacy spec) |
| NFR-6 | Scalability | Designed for 1,000 registered / 100 concurrent MVP users; architecture must not block 100× growth |
| NFR-7 | Cost | MVP infra ≤ $150/month steady-state (excluding LLM token costs, which are metered and capped per plan) |
| NFR-8 | Maintainability | Modular monolith, typed Python, 80% unit coverage on domain logic, Ruff + mypy clean |
| NFR-9 | Testability | All agent skills independently testable; RAG retrieval has an offline evaluation harness |
| NFR-10 | Accessibility | WCAG 2.1 AA for the Streamlit UI within practical Streamlit limits; documented exceptions |
| NFR-11 | Observability | Structured logs, traces on every AI/agent run, token/cost accounting per request and user |
| NFR-12 | Recoverability | RPO ≤ 24 h (daily backups + WAL), RTO ≤ 4 h |
| NFR-13 | Browser support | Chrome, Edge, Firefox, Safari (last 2 versions) |
| NFR-14 | Rate limits | Per-user and per-plan API limits; graceful 429 with retry-after |

**Assumption flags (to validate in Wave 0.10, not asserted as fact):** user load (NFR-6), import latency (NFR-2), cost ceiling (NFR-7). These are planning targets to be revisited with measured data during Phase 1 hardening.

---

## 6. MVP Scope, User Stories, and Acceptance Criteria

### 6.1 Scope Definition

**In scope (MVP):** FR items marked M, as a **multi-user B2C SaaS** (every learner is an isolated tenant of their own data; no shared data in MVP), web (Streamlit), English UI (multi-lingual content accepted), YouTube/PDF/audio/text imports, Knowledge Agent + Memory Agent + Tutor Agent MVP skills, deterministic Study Coach, FSRS memory, Memory Analytics (core dashboard: review history, recall trends, concept memory status, plan adherence), Free/Pro billing (₹149/mo hypothesis; payment provider open, X6), AWS deployment, export/delete, usage metering, basic administration.

**Tenant isolation (binding, all user-owned data):**
- Every user-owned row carries `user_id`; **PostgreSQL Row-Level Security (RLS)** policies enforce `user_id = current_setting('app.current_user_id')` on all user-owned tables. Application roles connect **without** BYPASSRLS.
- **Transaction-scoped tenant context:** the API/worker sets the tenant context per request/job transaction (`SET LOCAL app.current_user_id`), so a session cannot leak another tenant's rows even on connection reuse.
- **Worker isolation:** job payloads carry the owning `user_id`; the worker sets the same transaction-scoped RLS context before touching user data. No worker code path may read or write user data without tenant context set.
- **Cross-tenant negative tests are required in every test suite** touching user data: for each repository and endpoint, a test asserts tenant A cannot read, list, update, or delete tenant B's resources (404/403, not 200). These tests are a merge-blocking quality gate (Wave 0.9 strategy).

**P1 (post-MVP, first priority wave — not MVP release blockers):** Visual Learning Studio (mind maps, six-image educational infographic generation, infographic gallery), Application Coach (applied exercises + rubric evaluation), expanded analytics (weak-concept reports beyond core, additional depth).

**Out of scope (MVP):** everything marked P2/F, mobile, collaboration, B2B, advanced integrations (Drive/Notion/Calendar), EPUB/DOCX, email digests, multi-UI language.

### 6.2 Epic-level User Stories

**Epic E1 — Onboarding and Profile**

- US-1.1: As a new learner, I sign up with email so I can start within 2 minutes. *AC:* confirmation email, session issued, onboarding reached; invalid inputs show field-level errors.
- US-1.2: As a new learner, I set my goal, topics, and weekly time budget so my plan fits my life. *AC:* 3-step form, skippable except goal; profile persisted; Study Coach receives values.

**Epic E2 — Knowledge Bank**

- US-2.1: As a learner, I import a YouTube URL and receive structured notes. *AC:* job completes < 3 min (p50, 60-min video); notes include ≥ 5 concepts with citations; failure produces a user-readable error with retry.
- US-2.2: As a learner, I import a PDF and ask questions about it. *AC:* answers cite chunks with source location; unsupported PDF types rejected with clear message.
- US-2.3: As a learner, I can search my sources. *AC:* full-text search returns ranked results in < 1 s for 1,000 chunks.
- US-2.4: As a learner, I delete a source and all derived data. *AC:* deletion cascades to chunks, embeddings, derived cards (with confirmation), audit entry written.

**Epic E3 — Understand (visualize items moved to P1)**

- US-3.1: As a learner, I view AI-generated notes and edit them. *AC:* edit persists; regeneration creates a new version; version list viewable. (MVP)
- US-3.2: As a learner, I generate a mind map. *AC:* render < 10 s; nodes link to concepts; export as PNG + outline. (**P1**)
- US-3.3: As a learner, I generate an infographic. *AC:* gallery entry created; PNG/SVG downloadable; regenerate produces alternative. (**P1**)

**Epic E4 — Plan and Remember**

- US-4.1: As a learner, I get a weekly study timetable. *AC:* plan respects weekly time budget and existing due reviews; conflicts impossible by construction (validated by scheduler tests).
- US-4.2: As a learner, I do my due reviews. *AC:* FSRS scheduling correct vs reference implementation on golden test set; session results persist; grade UI 4-button.
- US-4.3: As a learner, I missed sessions and get a reschedule proposal. *AC:* missed work detected; proposal respects FSRS intervals within tolerance; one-tap apply.
- US-4.4: As a learner, I run a focus session. *AC:* timer, single task, session logged to analytics.

**Epic E5 — Apply and Improve (Application Coach items moved to P1)**

- US-5.1: As a learner, I get applied exercises and feedback. *AC:* exercise maps to concept; evaluation returns rubric scores + text feedback < 60 s; result updates concept mastery. (**P1**)
- US-5.2: As a learner, I see my analytics (core: review history, recall trends, concept memory status, plan adherence). *AC:* dashboard shows streak, review history, recall strength trend, per-concept mastery; numbers reconcile with raw event data (tested). (MVP)

**Epic E6 — Account, Billing, Trust**

- US-6.1: As a learner, I subscribe to Pro via the selected payment provider. *AC:* checkout success grants limits within 1 min of webhook; webhook idempotency (provider-neutral contract); failure path keeps Free limits.
- US-6.2: As a learner, my data is invisible to other users. *AC:* cross-tenant negative tests prove tenant A cannot read/list/modify/delete tenant B resources via API or repository (404/403); RLS active in all environments including tests.
- US-6.3: As a learner, I export or delete all my data. *AC:* export delivered < 24 h; deletion removes all rows/files/embeddings and produces a deletion certificate entry in audit log.
- US-6.4: As a subscriber, I manage billing through the provider portal. *AC:* portal handoff via the provider-neutral payment interface; cancellation downgrades to Free limits at period end. (Provider selection: X6)

### 6.3 Definition of Ready / Done (product level)

- **DoR:** story has AC, Figma screen (or declared "uses existing pattern"), API + DB impact identified, test approach named.
- **DoD:** AC verified by automated tests (where feasible), docs updated, no open Sev-1/Sev-2 bugs, feature-flagged rollout possible, telemetry present.

### 6.4 Traceability Chain (structure to be populated per wave)

`PRD FR-ID → Jira Epic/Story → Figma screen → API endpoint → DB table → Test case → Release`

Traceability matrix skeleton is maintained in `docs/planning/traceability-matrix.md` (populated progressively in Waves 0.6–0.9: API/DB in 0.6, Figma in 0.7, Jira in 0.8, test cases in 0.9).

---

## 7. Business Model and Subscription Architecture

### 7.1 Tiers

| Capability | Free | Pro (₹149/month hypothesis — unvalidated; INR, India-first pricing) |
|---|---|---|
| Sources | 10 | Unlimited (fair-use cap) |
| Storage | 500 MB | 10 GB |
| AI note generations | 20/mo | 300/mo |
| Mind maps / infographics | 5/mo (P1 feature) | 100/mo (P1 feature) |
| Memory cards | 500 | Unlimited |
| Active recall + FSRS | Full | Full |
| Application Coach | 5 evals/mo (P1 feature) | 100/mo (P1 feature) |
| Analytics | Core dashboard (MVP) | Expanded analytics (P1) |
| Model tier | Cost-efficient routing | Best-available routing |

Rationale: the memory loop (the habit-forming core) is fully free; paid value concentrates on AI generation volume and depth — monetizes engaged learners without blocking the hook.

### 7.2 Metering and Enforcement

- Usage counters per plan cycle, checked before job dispatch (fail-fast) and after (audit).
- Soft limits: warnings at 80%; graceful degradation messages at 100%; never corrupt data.
- Payment-provider webhooks are the source of truth for plan state; the integration is behind a provider-neutral internal interface (checkout, portal, webhook verify, plan-state events) so Razorpay/UPI or Stripe can be selected under X6 without touching billing domain logic. App enforces limits from local plan state updated by webhooks (idempotent).

### 7.3 Revenue KPIs (targets, to be re-baselined post-launch)

- Free→Pro conversion: 3–5% within 90 days of signup.
- MRR targets set after first 500 signups; not asserted now.

---

## 8. Success Metrics and KPIs

| Category | Metric | MVP target |
|---|---|---|
| Activation | % new users importing 1 source + generating cards in first session | ≥ 40% |
| Time-to-first-value | Time from signup to first generated notes | < 5 min (p50) |
| Engagement | Weekly active learners completing ≥ 1 recall session | ≥ 50% of WAU |
| Retention | Week-4 retention | ≥ 25% |
| Learning efficacy | Mean recall strength of practiced concepts (trend up) | rising trend |
| Trust | % AI answers with ≥ 1 verifiable citation | ≥ 95% |
| Reliability | p95 API latency, error rate, job success rate | NFR-1/3 |
| Cost | LLM cost per active learner per month | ≤ $1.50 (Free blended) |
| Support | Tickets per 100 MAU | ≤ 5 |

Efficacy metrics are instrumented (per-concept FSRS state) but **causal claims about learning outcomes are not made in marketing without a designed study** (Phase 3).

---

## 9. Roadmap

### Phase 0 (this phase) — Architecture and Planning (weeks 1–3, doc-only)

All 10 waves, approval gates as defined in the phase brief.

### Phase 1 — MVP Build (target 8 weeks, 5 two-week sprints with buffer)

- S1: Foundation — repo, CI, FastAPI skeleton, auth, DB schema + Alembic, Knowledge Bank import (PDF/text) end-to-end.
- S2: RAG pipeline, AI Knowledge Engine notes, citations, Ask-your-docs.
- S3: Memory Coach (cards, Active Recall, FSRS) + Study Coach timetable.
- S4: P1 track — Visual Learning Studio (mind maps, infographics, gallery), Application Coach, expanded analytics (post-MVP; MVP proceeds without them).
- S5: Billing, notifications, hardening, E2E tests, launch readiness.

### Phase 2 — Depth and Integrations (post-MVP, ~8 weeks)

- Web/article import, Drive/Notion import, Google Calendar sync, ICS export.
- Cross-source synthesis, deadline mode, free-recall prompts, exercise difficulty progression.
- Email digests, PDF progress reports, OAuth (if deferred), React frontend evaluation decision.

### Phase 3 — Growth and Efficacy

- Efficacy study, referral, search/SEO content surface, performance work at scale.

### Future (undated)

- Mobile (API-first contract preserved), collaboration, B2B/institutional, offline packs, community decks.

---

## 10. MVP vs Phase 2 vs Future — Summary Table

| Area | MVP | Phase 2 | Future |
|---|---|---|---|
| Imports | YouTube, PDF, text, markdown, audio/video transcription | Web/Drive/Notion, EPUB/DOCX/PPTX | Batch imports, RSS |
| AI | Notes, grounded Q&A, exercises, mind maps, infographics | Cross-source synthesis, recall evaluation, difficulty ladders | Multi-lingual UI, adaptive curricula |
| Memory | Cards, Active Recall, FSRS, due queue | Free-recall prompts, leech handling UX | Shared decks |
| Planning | Timetable, reschedule, focus sessions, today view | Calendar sync, exam countdown | Auto-goal coaching |
| Analytics | Core dashboard (review history, recall trends, concept status, adherence) | Expanded analytics (P1: weak-concept reports, depth) | Digests, exports, cohort insights |
| Platform | Auth, Free/Pro, export/delete, in-app notifications | Email, OAuth, ICS | Mobile, B2B, collaboration |

---

## 11. Open Decisions Requiring User Input (Waves 0.1–0.2; live list in decision log)

| # | Decision | Options | Default if no input |
|---|----------|---------|---------------------|
| D1 | Google OAuth in MVP or Phase 2? | MVP / P2 | P2 (Cognito hosted UI with email first) |
| D2 | Pro pricing point | **Resolved → ₹149/month hypothesis (D-010, INR, India-first); annual plan TBD at launch; validation in Wave 0.8** | Resolved |
| D3 | Audio/video transcription provider in MVP | Whisper API / self-hosted (Ollama box) | Whisper API with size caps |
| D4 | Infographic rendering approach | Mermaid/SVG-native vs image-gen model | SVG-native (deterministic, cheap, citation-friendly) — detail in Wave 0.4 |
| D5 | Streamlit-only MVP or parallel React? | Streamlit only / hybrid | Streamlit only |

---

## 12. Risks (initial register, expanded per wave in `docs/planning/risk-register.md`)

| ID | Risk | Impact | Likelihood | Mitigation |
|----|------|--------|------------|------------|
| R1 | YouTube transcript access blocked/changed (ToS and technical) | Core journey broken | Medium | Abstract extraction behind skill interface; support audio-upload fallback; monitor ToS; prefer official API where permitted |
| R2 | LLM cost overrun on Free tier | Unit economics broken | Medium | Hard metering, cost-efficient routing, per-request cost accounting from day 1 |
| R3 | Streamlit limits block UX/accessibility goals | UX debt | Medium | Thin-client architecture; Phase 2 React decision point |
| R4 | FSRS/scheduling correctness bugs | Trust loss | Low | Golden tests vs reference implementation |
| R5 | Single-region MVP availability | Outages | Low-Med | Backups, RTO plan; accept for MVP |
| R6 | Privacy non-compliance (India DPDP Act 2023, GDPR, CCPA) | Legal | Medium | Wave 0.8 compliance spec covering DPDP (consent, notice, data-fiduciary duties, breach notification) alongside GDPR/CCPA; deletion pipeline in MVP |

---

## 13. Change History

| Version | Date | Change |
|---|---|---|
| 0.1 | Wave 0.1 | Initial draft for review |
| 0.2 | Wave 0.2 | User-directed scope amendment (§14): India-first market; ₹149/mo Pro hypothesis; Visual Learning Studio, Application Coach, expanded analytics re-scoped MVP→P1. No other Wave 0.1 content altered. |
| 0.3 | Wave 0.2 correction pass | Six review findings resolved: multi-user B2C + RLS tenant isolation (§6.1, NFR-4, US-6.2); payment interfaces made provider-neutral (FR-PL-3, US-6.1/6.4, §7.2); ADR statuses normalized to Proposed — Pending User Approval; OAuth token storage moved to encrypted token store; transactional outbox for async jobs; DPDP added to privacy planning; roadmap wave references corrected (§6.4). |
| 0.4 | Wave 0.2 approval-readiness pass | Journey A (§3.1) corrected for MVP/P1 consistency: steps 4 (Visualize) and 7 (Apply) marked P1 and removed from MVP exit criteria; MVP module confirmation paragraph added. No P1 feature is required for MVP acceptance. |

---

## 14. Wave 0.2 Scope Amendment Record

User-directed changes accepted in the Wave 0.2 brief; applied with change tracking, not silently:

1. **Market:** India-first B2C; broader markets possible. Locale assumptions removed (INR-first pricing, i18n-ready, IST-aware scheduling).
2. **Pricing:** ₹149/month is a hypothesis, not a validated price; validation milestone in Wave 0.8 business planning.
3. **Re-scoped MVP → P1 (not MVP release blockers):** Visual Learning Studio (FR-VS-1..5, US-3.2, US-3.3), Application Coach (FR-AC-1..3, US-5.1), expanded analytics. MVP focus: Knowledge Bank, AI Knowledge Engine, Memory Coach (FSRS + Active Recall), deterministic AI Study Coach, Memory Analytics (core), platform foundation.
4. **Product promise:** "Learn anything. Understand deeply. Remember longer. Apply confidently."
5. **Study Coach** confirmed deterministic Python service; the five-agent architecture is unchanged (Visual and Application Agents become P1-delivered; their skills ship in the P1 track).

