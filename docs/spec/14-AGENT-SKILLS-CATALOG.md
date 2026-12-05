# 14 — LearnFlow AI — Agent Skills Catalog

- **Status:** Wave 0.4 — Pending Review
- **Version:** 0.1
- **Framework:** ADR-012 (versioned skills: `skill.yaml`, typed IO, permissions, budgets, provenance, eval tests)
- **Location (Phase 1):** `src/skills/<name>/` · **MVP/P1** column states activation track

## Manifest schema (per skill)

```yaml
name: <kebab-name>
version: <semver>
owner_agent: [Knowledge|Memory|Tutor|Visual|Application]
track: MVP|P1
purpose: <one line>
inputs:  {schema ref}
outputs: {schema ref}
steps: [ordered, named]
tools: [retrieval, model_gateway:<profile>, fsrs, scheduler, storage, token_store]
permissions: [db tables r/w, s3 prefixes, egress class]
timeout_s: <n>
cost_budget_tokens: <n>
egress: {class: user-content|none, providers: [openai]}
provenance: {source_chunk_ids, prompt_version, model_id, timestamp}
validation: [schema, business rules]
error_policy: {retry: <n>, on_fail: fail-run|degrade}
tests: [unit, fixtures: golden in/out, contract: external mocks]
```

## Catalog

| # | Skill | Agent | Track | Purpose (summary) |
|---|---|---|---|---|
| S1 | youtube-content-extraction | Knowledge | MVP | URL → transcript (+metadata), raw preserved |
| S2 | pdf-understanding | Knowledge | MVP | PDF → text + structure + page map |
| S3 | concept-extraction | Knowledge | MVP | Chunks → concepts w/ chunk provenance |
| S4 | knowledge-chunking | Knowledge | MVP | Cleaned text → structured chunks + metadata (X13 defaults, eval-tuned) |
| S5 | rag-retrieval | Knowledge/Tutor | MVP | Hybrid vector+FTS retrieval, RRF (D-033) |
| S6 | memory-card-generation | Memory | MVP | Concepts → two-sided/cloze cards (editable, versioned) |
| S7 | active-recall-prompt | Memory | MVP | Card → recall prompt variants (schedule stays FSRS) |
| S8 | fsrs-revision-planning | Memory (tool) | MVP | Deterministic FSRS: grade → next interval (golden-tested) |
| S9 | study-timetable-generation | Study Coach (tool) | MVP | Deterministic plan from availability + due reviews |
| S10 | study-rescheduling | Study Coach (tool) | MVP | Missed sessions → conflict-free reschedule proposal |
| S11 | educational-infographic-generation | Visual | P1 | Concepts → six-image infographic spec + render |
| S12 | mind-map-generation | Visual | P1 | Concepts/edges → mind map (SVG + outline export) |
| S13 | learning-assessment | Application | P1 | Concept → assessment items + rubric |
| S14 | application-exercise-generation | Application | P1 | Concept/mastery → applied exercise + evaluation |

## Skill specifications (condensed; full manifests in Phase 1 implementation)

### S1 youtube-content-extraction (MVP)
- **Inputs:** `{source_id, url}` · **Outputs:** `{transcript_raw, transcript_clean, language, duration_s, metadata}` (+ S3 chunk handoff)
- **Steps:** resolve video → fetch transcript (captions or ASR per X4) → clean (filler removal, speaker labels, caption artifacts) → store raw + cleaned → emit chunk job.
- **Tools:** storage (S3), model_gateway (`text-gen/cheap` for cleanup), transcription provider (X4).
- **Permissions:** user's `sources`/`chunks` rows; egress class user-content (transcript text to model provider).
- **Validation:** non-empty transcript; duration sanity; language detect.
- **Errors:** no-transcript / geo-block / ToS → terminal job failure with reason (no infinite retry); retry 2 on transient fetch.
- **Tests:** recorded-fixture contract test (mocked provider); golden clean-transcript cases.

### S2 pdf-understanding (MVP)
- **Inputs:** `{source_id, s3_key}` · **Outputs:** text, page map, structure hints.
- **Steps:** download → extract (library X3, pinned) → OCR fallback for image-only PDFs (P2) → emit chunk job.
- **Errors:** encrypted/corrupt → terminal with reason; size cap per FR-PL/NFR.
- **Tests:** golden PDF corpus (text, scanned, multi-column).

### S3 concept-extraction (MVP)
- **Inputs:** `{source_id, chunks[]}` · **Outputs:** `{concepts[]}` each with `name`, `definition`, `chunk_ids` list, typed `relationships` list.
- **Model:** `text-gen/standard`, `generate_structured`; prompt v1.
- **Validation:** every concept ≥1 chunk id; dedup by name+definition similarity; concept count 5–60.
- **Tests:** fixture corpus with expected concept sets (fuzzy match).

### S4 knowledge-chunking (MVP)
- **Inputs:** cleaned text + structure · **Outputs:** chunks (400–800 tok, 15% overlap, `section_path`, `ordinal`).
- **Deterministic (no LLM)**; parameters X13 defaults, tuned by retrieval eval.
- **Tests:** boundary/overlap/structure golden cases.

### S5 rag-retrieval (MVP)
- **Inputs:** `{user_id, query, k, filter?}` · **Outputs:** ranked chunks + scores.
- **Steps:** query prep → ANN + FTS (RLS-scoped) → RRF (k=60) → (P1: cross-encoder X14) → cap k.
- **Validation:** tenant scope enforced; ≥0 hits allowed (→ "not found" path).
- **Tests:** recall@k/MRR on golden sets; cross-tenant negative test.

### S6 memory-card-generation (MVP)
- **Inputs:** concepts (+ optional user prefs: depth, language) · **Outputs:** cards `{front, back, type, concept_id, cloze?}`.
- **Rules:** one concept → 1–3 cards; user edits preserved (versioned); regeneration creates new version, never overwrites edits.
- **Tests:** fixture concepts → expected card shapes; edit-preservation test.

### S7 active-recall-prompt (MVP)
- **Inputs:** card + variant request · **Outputs:** prompt variants (question phrasings).
- **Deterministic constraint:** FSRS/selection logic is NOT in this skill; it only phrases.

### S8 fsrs-revision-planning (MVP, deterministic tool)
- **Inputs:** `{card_state, grade(again|hard|good|easy), now}` · **Outputs:** `{next_review_at, new_state}`.
- **Pure function**; golden tests vs FSRS reference; per-user parameter optimizer as separate scheduled job.

### S9 study-timetable-generation (MVP, deterministic tool)
- **Inputs:** availability, goals, due-review load · **Outputs:** plan rows (conflict-free by construction).
- **Tests:** conflict impossibility property test; boundary cases (zero availability, deadline).

### S10 study-rescheduling (MVP, deterministic tool)
- **Inputs:** plan, completions, missed set, availability · **Outputs:** reschedule proposal (FSRS-interval-preserving within tolerance).
- **Tests:** golden reschedules; invariant: no review scheduled outside FSRS window.

### S11 educational-infographic-generation (P1)
- Concept set → 6-image educational series spec (SVG-native, D-004/X10), render + gallery write. Budget higher; egress user-content.

### S12 mind-map-generation (P1)
- Concepts + typed edges → mind map; expand/collapse data + PNG/outline export.

### S13 learning-assessment (P1)
- Concept → assessment item + rubric; deterministic rubric scoring assist.

### S14 application-exercise-generation (P1)
- Concept + mastery → applied exercise; evaluation writes to mastery via deterministic service (agent proposes, service decides).

## Cross-cutting rules

1. No duplicate capability across agents (S3/S5 shared by Knowledge and Tutor) — reuse, don't fork.
2. Skills never hold credentials; ModelGateway is the only egress for content.
3. Every persisted skill output carries provenance (chunk ids, prompt version, model id).
4. Every skill's eval fixtures are merge-blocking; a version bump without passing fixtures is rejected.
