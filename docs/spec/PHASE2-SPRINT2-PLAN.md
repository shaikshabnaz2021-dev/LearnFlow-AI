# Phase 2 Sprint 2 Implementation Plan
# Calendar Sync, Cross-source Synthesis, Deadline Mode, Free-Recall, Exercise Difficulty

## Sprint Overview
- **Duration**: 2 weeks (10 working days)
- **Focus**: Calendar integration, AI-powered synthesis, advanced scheduling, enhanced exercises
- **PRD References**: FR-KB-9, FR-KE-7, FR-SC-7, FR-MC-6, FR-AC-4, FR-AC-5, FR-LA-5, FR-LA-6

## Sprint Goals
1. **Google Calendar Sync** - Two-way sync with ICS export
2. **Cross-source Synthesis** - AI-powered comparison across sources
3. **Deadline Mode** - Exam countdown scheduling
4. **Free-Recall Prompts** - Write-what-you-remember exercises
5. **Exercise Difficulty Progression** - Beginner → Applied → Interview
6. **API Endpoints** - New endpoints for all Sprint 2 features

## Day-by-Day Breakdown

### Week 1: Calendar & Synthesis Foundation

#### Day 1-2: Google Calendar Integration
- [ ] Create `sync_calendar` skill (2-way sync)
- [ ] Implement `export_ics` skill (ICS export)
- [ ] OAuth 2.0 flow with Google Calendar API
- [ ] Conflict resolution rules (LearnFlow wins / Google wins / manual)
- [ ] Incremental sync with sync tokens
- [ ] Unit tests with mock Google Calendar API

#### Day 3-4: Cross-source Synthesis Skill
- [ ] Create `synthesize_sources` skill
- [ ] Compare/contrast across multiple sources
- [ ] Identify contradictions and agreements
- [ ] Generate synthesis report with citations
- [ ] Support for different synthesis types (compare, contrast, integrate)
- [ ] Golden evaluation fixtures

#### Day 5: Deadline Mode Scheduler
- [ ] Extend `StudyCoachScheduler` with deadline mode
- [ ] Exam countdown scheduling
- [ ] Front-loading sessions before deadlines
- [ ] Buffer time for review
- [ ] Constraint satisfaction tests

### Week 2: Advanced Features & API

#### Day 6: Free-Recall Prompts
- [ ] Create `generate_free_recall` skill
- [ ] "Write what you remember" prompts
- [ ] AI evaluation of free-recall answers
- [ ] Mastery delta calculation
- [ ] Integration with Memory Coach

#### Day 7: Exercise Difficulty Progression
- [ ] Extend `generate_exercise` with difficulty levels
- [ ] Beginner → Applied → Interview progression
- [ ] Adaptive difficulty based on mastery
- [ ] Project-shaped learning paths (future)

#### Day 8: API Endpoints for Sprint 2
- [ ] Calendar sync endpoints (`/calendar/sync`, `/calendar/export`)
- [ ] Synthesis endpoints (`/synthesis/generate`, `/synthesis/history`)
- [ ] Deadline mode endpoints (`/plans/deadline-mode`)
- [ ] Free-recall endpoints (`/memory/free-recall`)
- [ ] Exercise difficulty endpoints (`/exercises/generate` with difficulty)

#### Day 9: Integration Tests & E2E
- [ ] End-to-end tests for calendar sync
- [ ] Synthesis quality evaluation
- [ ] Deadline mode scheduling tests
- [ ] Free-recall evaluation tests
- [ ] Cross-tenant isolation for all new features

#### Day 10: Documentation & Sprint Review
- [ ] Update API docs (OpenAPI)
- [ ] Update traceability matrix
- [ ] Update risk register
- [ ] Sprint 2 completion report
- [ ] Sprint 3 planning

## Technical Specifications

### Google Calendar Sync Skill
```yaml
name: sync_calendar
inputs:
  access_token: string (OAuth)
  sync_direction: "push" | "pull" | "both"
  conflict_resolution: "learnflow_wins" | "google_wins" | "manual"
outputs:
  synced_events: integer
  conflicts_resolved: integer
  last_sync: datetime
```

### ICS Export Skill
```yaml
name: export_ics
inputs:
  plan_id: uuid
  include_reviews: boolean
  date_range: {start, end}
outputs:
  ics_content: string
  filename: string
```

### Cross-source Synthesis Skill
```yaml
name: synthesize_sources
inputs:
  source_ids: array[uuid]
  synthesis_type: "compare" | "contrast" | "integrate" | "gap_analysis"
  model_id: string
outputs:
  synthesis_report: markdown
  key_agreements: array
  key_contradictions: array
  gap_analysis: markdown
  citations: array[chunk_id]
```

### Deadline Mode Scheduler
```python
# Extended StudyCoachScheduler
def generate_deadline_plan(
    concepts: List[Concept],
    deadline: datetime,
    weekly_hours: int,
    current_mastery: Dict[UUID, float]
) -> PlanGenerationResult:
    # Front-load high-priority concepts
    # Space sessions with increasing intensity
    # Include buffer days before deadline
```

### Free-Recall Skill
```yaml
name: generate_free_recall
inputs:
  concept_id: uuid
  prompt_type: "broad" | "specific" | "application"
  time_limit_minutes: integer
outputs:
  prompt_md: string
  expected_elements: array[string]
  evaluation_rubric: dict
```

### Exercise Difficulty Progression
```yaml
# Extended generate_exercise
difficulty_levels:
  beginner: "Basic recall and understanding"
  applied: "Apply concept to new situation"
  interview: "Explain to senior engineer / defend design"
```

## API Endpoints (Sprint 2)

### Calendar Endpoints
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/calendar/sync` | Trigger calendar sync |
| GET | `/api/v1/calendar/export` | Export ICS file |
| GET | `/api/v1/calendar/events` | List synced events |

### Synthesis Endpoints
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/synthesis/generate` | Generate cross-source synthesis |
| GET | `/api/v1/synthesis/history` | List synthesis reports |

### Deadline Mode
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/plans/deadline-mode` | Generate deadline-aware plan |
| GET | `/api/v1/plans/{id}/deadline-status` | Get deadline status |

### Free-Recall
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/memory/free-recall` | Generate free-recall prompt |
| POST | `/api/v1/memory/free-recall/evaluate` | Evaluate free-recall answer |

### Exercise Difficulty
| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/exercises/generate` | Generate exercise with difficulty |
| GET | `/api/v1/exercises/difficulty-levels` | List difficulty levels |

## Testing Strategy

### Golden Evaluation Fixtures
- `tests/fixtures/golden_sets/calendar_sync.json` - 10 sync scenarios
- `tests/fixtures/golden_sets/synthesis.json` - 15 synthesis cases
- `tests/fixtures/golden_sets/deadline_mode.json` - 10 deadline scenarios
- `tests/fixtures/golden_sets/free_recall.json` - 10 free-recall evaluations
- `tests/fixtures/golden_sets/exercise_difficulty.json` - 15 difficulty progression cases

### Integration Tests
- Calendar sync with mock Google Calendar
- Cross-source synthesis quality gates
- Deadline mode constraint satisfaction
- Free-recall evaluation accuracy
- Exercise difficulty progression

## Acceptance Criteria
- [ ] Google Calendar 2-way sync works with conflict resolution
- [ ] ICS export generates valid .ics files
- [ ] Cross-source synthesis produces coherent reports with citations
- [ ] Deadline mode generates valid plans before deadlines
- [ ] Free-recall evaluation provides meaningful feedback
- [ ] Exercise difficulty scales appropriately
- [ ] All API endpoints documented in OpenAPI
- [ ] Cross-tenant isolation for all new features
- [ ] Golden evaluations pass in CI