# 07 — LearnFlow AI — UI/UX Design Specification

- **Status:** Wave 0.7 — Draft
- **Version:** 0.1
- **Dependencies:** PRD v0.4, ADR-011, 06-API-RESOURCE-DESIGN.md, 06-PAGINATION-FILTERING.md, 06-API-ERROR-CONTRACTS.md
- **Design Workflow:** Stitch (exploration) → Figma (canonical) → Jira (implementation) per ADR-011

## 1. Design Principles

| Principle | Application |
|-----------|-------------|
| **Learning-first** | Every screen serves the 7-stage lifecycle (Discover→Understand→Visualize→Plan→Remember→Apply→Improve) |
| **India-first** | INR pricing, IST-aware scheduling, Hindi/English content ready, low-bandwidth friendly |
| **Accessible by default** | WCAG 2.1 AA target; semantic HTML, keyboard navigation, screen reader support, color contrast |
| **Thin client** | Streamlit consumes FastAPI only; no business logic, no DB access, no secrets |
| **Responsive** | Mobile-first breakpoints (375px, 768px, 1024px, 1440px); Streamlit limitations documented |
| **Consistent** | Design system tokens (colors, spacing, typography) shared via Figma Dev Mode export |
| **Trust-building** | Citations visible, progress transparent, privacy controls prominent, error states helpful |

## 2. User Flows (MVP Scope)

### 2.1 Journey A — "Lecture to Retained Knowledge" (Primary)

```
1. Onboarding (3 steps)          → 2. Import Source (URL/Upload)    → 3. Processing Status
      │                                  │                                  │
      ▼                                  ▼                                  ▼
4. Generated Notes + Citations   → 5. Memory Cards Created            → 6. Today's Plan
      │                                  │                                  │
      ▼                                  ▼                                  ▼
7. Active Recall Session         → 8. Review Complete                → 9. Analytics Dashboard
```

### 2.2 Journey B — "Reschedule My Week" (Secondary)

```
1. Missed Session Alert          → 2. Reschedule Proposal            → 3. One-Tap Apply
```

### 2.3 Journey C — "Interview Readiness" (P1)

```
1. Concept Question              → 2. Applied Exercise               → 3. Evaluation + Feedback
```

### 2.4 Journey D — "First 5 Minutes" (Critical)

```
1. Sign Up (email)               → 2. Goal/Topics/Time Budget        → 3. Sample Import
                                                                          │
                                                                          ▼
                                                                4. First Notes + Cards + Plan
                                                                (Target: < 5 minutes p50)
```

## 3. Screen Inventory (MVP)

### 3.1 Authentication & Onboarding

| Screen ID | Name | API Endpoints | Key Components |
|-----------|------|---------------|----------------|
| AUTH-01 | Sign Up | POST /auth/login (Cognito hosted UI) | Email input, password, TOS link, Google OAuth (P2) |
| AUTH-02 | Email Verification | — | Code input, resend timer, success state |
| AUTH-03 | Onboarding: Goals | PATCH /users/me | Goal selector (chips), custom input, continue button |
| AUTH-04 | Onboarding: Topics | PATCH /users/me | Multi-select chips, search, "Add custom" |
| AUTH-05 | Onboarding: Time Budget | PATCH /users/me | Weekly hours slider (1–20), daily distribution preview |
| AUTH-06 | Sample Import | POST /sources | Pre-curated YouTube/PDF cards, "Import" CTA |

### 3.2 Knowledge Bank

| Screen ID | Name | API Endpoints | Key Components |
|-----------|------|---------------|----------------|
| KB-01 | Sources List | GET /sources | Table: Title, Type, Status, Date; Filters (type, status); Empty state |
| KB-02 | Import Source | POST /sources | Tabs: YouTube URL, PDF Upload, Text/Markdown, Audio/Video; Progress indicator |
| KB-03 | Source Detail | GET /sources/{id} | Status badge, metadata, actions (retry, delete), link to notes |
| KB-04 | Source Processing | GET /sources/{id}/status | Stepper: Queued → Extracting → Embedding → Ready; Error state with retry |
| KB-05 | Search Results | GET /search | Tabs: Sources, Concepts, Notes; Highlights; Faceted filters |

### 3.3 AI Knowledge Engine (Understand)

| Screen ID | Name | API Endpoints | Key Components |
|-----------|------|---------------|----------------|
| KE-01 | Notes View | GET /sources/{id}/notes | Markdown renderer, citation chips (link to chunk), version history |
| KE-02 | Note Editor | PATCH /notes/{id} | Markdown editor (toolbar), auto-save, citation preservation |
| KE-03 | Concepts List | GET /concepts | Cards: Name, Mastery badge, Source count; Filter by mastery |
| KE-04 | Concept Detail | GET /concepts/{id} | Definition, description, relationships graph, source citations |
| KE-05 | Ask Your Docs | POST /search (Q&A mode) | Chat interface, streaming response, citation cards, follow-up suggestions |

### 3.4 Memory Coach (Remember)

| Screen ID | Name | API Endpoints | Key Components |
|-----------|------|---------------|----------------|
| MC-01 | Due Queue | GET /memory/cards/due | Count badge, "Start Review" CTA, filter by concept/source |
| MC-02 | Review Session | POST /memory/cards/{id}/review | Card front/back, 4-button grading (Again/Hard/Good/Easy), timer, progress |
| MC-03 | Review Complete | — | Summary: reviewed X, next due, streak, mastery changes |
| MC-04 | Mastery Overview | GET /memory/mastery | Concept mastery bars, weak concepts list, trend sparklines |
| MC-05 | Card Manager | GET/POST/PATCH /memory/cards | List with status badges, create/edit modal, bulk actions |

### 3.5 Study Coach (Plan)

| Screen ID | Name | API Endpoints | Key Components |
|-----------|------|---------------|----------------|
| SC-01 | Today View | GET /plans/today | Merged timeline: Plan items + Due reviews; Time blocks; "Start Session" |
| SC-02 | Plan Builder | POST/GET /plans | Goal input, deadline picker, weekly availability grid (drag-select), session length |
| SC-03 | Plan Detail | GET /plans/{id} | Weekly calendar view, item list, status badges, reschedule button |
| SC-04 | Reschedule Proposal | POST /plans/{id}/reschedule | Diff view: current vs proposed; "Apply" / "Dismiss" |
| SC-05 | Focus Session | POST/PATCH /sessions | Timer (Pomodoro/Deep Work), task name, distraction log, end summary |

### 3.6 Analytics (Improve)

| Screen ID | Name | API Endpoints | Key Components |
|-----------|------|---------------|----------------|
| LA-01 | Core Dashboard | GET /analytics/dashboard | KPI cards: Streak, Reviews, Study Time, Recall Trend; Mastery distribution; Plan adherence |
| LA-02 | Concept Mastery | GET /analytics/concepts/mastery | Table: Concept, Mastery, Reviews, Trend; Drill-down to concept detail |
| LA-03 | Review History | GET /analytics/reviews/history | Calendar heatmap, daily review count, rating distribution |
| LA-04 | Plan Adherence | GET /analytics/plans/adherence | Weekly adherence %, missed sessions, reschedule count |

### 3.7 Platform & Settings

| Screen ID | Name | API Endpoints | Key Components |
|-----------|------|---------------|----------------|
| PL-01 | Profile | GET/PATCH /users/me | Avatar, name, email, timezone, locale, learning preferences |
| PL-02 | Subscription | GET/POST /users/me/subscription | Plan comparison (Free/Pro), current usage bars, upgrade CTA, provider portal link |
| PL-03 | Usage Meter | GET /users/me/usage | Progress bars per metric (sources, AI generations, storage, cards, exercises) |
| PL-04 | Data Export | POST /jobs (export_data) | Format selector (JSON/CSV), scope checkboxes, progress, download link |
| PL-05 | Account Deletion | DELETE /users/me | Warning modal, reason selector, confirmation typing, certificate download |
| PL-06 | Integrations (P2) | GET/POST /integrations | Connected badges, "Connect" buttons, scopes display, disconnect |

### 3.8 P1 Screens (Behind Feature Flags)

| Screen ID | Name | Feature Flag | API Endpoints |
|-----------|------|--------------|---------------|
| VS-01 | Mind Map Viewer | `visual_studio` | GET /exercises?type=mindmap |
| VS-02 | Infographic Gallery | `visual_studio` | GET /exercises?type=infographic |
| AC-01 | Exercise Generator | `application_coach` | POST /exercises |
| AC-02 | Exercise Attempt | `application_coach` | POST /exercises/{id}/attempt |
| LA-05 | Expanded Analytics | `expanded_analytics` | GET /analytics/dashboard/expanded |

## 4. Design System (Figma Tokens)

### 4.1 Color Palette

| Token | Light | Dark | Usage |
|-------|-------|------|-------|
| `color-primary` | #2563EB | #3B82F6 | Primary actions, links, focus rings |
| `color-primary-hover` | #1D4ED8 | #60A5FA | Hover states |
| `color-secondary` | #059669 | #10B981 | Success, completion, positive metrics |
| `color-warning` | #D97706 | #F59E0B | Warnings, soft limits, pending |
| `color-error` | #DC2626 | #EF4444 | Errors, destructive actions, hard limits |
| `color-bg-primary` | #FFFFFF | #111827 | Page background |
| `color-bg-secondary` | #F9FAFB | #1F2937 | Card background, elevated surfaces |
| `color-bg-tertiary` | #F3F4F6 | #374151 | Input backgrounds, subtle borders |
| `color-text-primary` | #111827 | #F9FAFB | Primary text |
| `color-text-secondary` | #4B5563 | #D1D5DB | Secondary text, labels |
| `color-text-muted` | #9CA3AF | #9CA3AF | Placeholders, disabled text |
| `color-border` | #E5E7EB | #374151 | Borders, dividers |
| `color-border-focus` | #2563EB | #3B82F6 | Focus borders |
| `color-citation` | #7C3AED | #A78BFA | Citation chips, source links |
| `color-mastery-0` | #EF4444 | #EF4444 | Mastery 0–0.2 (Weak) |
| `color-mastery-1` | #F97316 | #F97316 | Mastery 0.2–0.4 (Learning) |
| `color-mastery-2` | #EAB308 | #EAB308 | Mastery 0.4–0.6 (Building) |
| `color-mastery-3` | #84CC16 | #84CC16 | Mastery 0.6–0.8 (Strong) |
| `color-mastery-4` | #22C55E | #22C55E | Mastery 0.8–1.0 (Mastered) |

### 4.2 Typography

| Token | Value | Usage |
|-------|-------|-------|
| `font-family-base` | 'Inter', system-ui, sans-serif | All UI text |
| `font-family-mono` | 'JetBrains Mono', monospace | Code, timestamps, IDs |
| `font-size-xs` | 0.75rem (12px) | Captions, badges |
| `font-size-sm` | 0.875rem (14px) | Body small, labels |
| `font-size-base` | 1rem (16px) | Body, paragraphs |
| `font-size-lg` | 1.125rem (18px) | Body large, card titles |
| `font-size-xl` | 1.25rem (20px) | Section headers |
| `font-size-2xl` | 1.5rem (24px) | Page titles |
| `font-size-3xl` | 2rem (32px) | Hero, major headings |
| `font-weight-normal` | 400 | Body text |
| `font-weight-medium` | 500 | Labels, emphasis |
| `font-weight-semibold` | 600 | Buttons, card titles |
| `font-weight-bold` | 700 | Headings |
| `line-height-tight` | 1.25 | Headings |
| `line-height-normal` | 1.5 | Body text |
| `line-height-relaxed` | 1.75 | Long-form content |

### 4.3 Spacing Scale

| Token | Value | Usage |
|-------|-------|-------|
| `space-1` | 0.25rem (4px) | Tight gaps, icon-text |
| `space-2` | 0.5rem (8px) | Small gaps, form fields |
| `space-3` | 0.75rem (12px) | Medium gaps, card padding |
| `space-4` | 1rem (16px) | Standard gaps, section spacing |
| `space-5` | 1.25rem (20px) | Large gaps, card margins |
| `space-6` | 1.5rem (24px) | Section margins |
| `space-8` | 2rem (32px) | Page section spacing |
| `space-10` | 2.5rem (40px) | Major layout spacing |
| `space-12` | 3rem (48px) | Hero spacing |

### 4.4 Border Radius

| Token | Value | Usage |
|-------|-------|-------|
| `radius-none` | 0 | Sharp corners (tables) |
| `radius-sm` | 0.25rem (4px) | Inputs, badges, small chips |
| `radius-md` | 0.375rem (6px) | Buttons, cards, modals |
| `radius-lg` | 0.5rem (8px) | Large cards, drawers |
| `radius-xl` | 0.75rem (12px) | Containers, sheets |
| `radius-full` | 9999px | Pills, avatars, progress rings |

### 4.5 Shadows

| Token | Value | Usage |
|-------|-------|-------|
| `shadow-sm` | 0 1px 2px rgba(0,0,0,0.05) | Cards, inputs |
| `shadow-md` | 0 4px 6px rgba(0,0,0,0.07) | Elevated cards, dropdowns |
| `shadow-lg` | 0 10px 15px rgba(0,0,0,0.1) | Modals, drawers |
| `shadow-xl` | 0 20px 25px rgba(0,0,0,0.15) | Sheets, dialogs |

### 4.6 Breakpoints

| Name | Width | Target |
|------|-------|--------|
| `mobile` | 375px | iPhone SE / Android small |
| `tablet` | 768px | iPad / Android tablet |
| `desktop` | 1024px | Laptop / small desktop |
| `desktop-lg` | 1440px | Large desktop |

## 5. Component Library (Figma)

### 5.1 Core Components

| Component | Variants | States | Notes |
|-----------|----------|--------|-------|
| Button | Primary, Secondary, Ghost, Destructive | Default, Hover, Active, Disabled, Loading | Icon-only, full-width, size (sm/md/lg) |
| Input | Text, Textarea, Select | Default, Focus, Error, Disabled, Filled | Label, helper text, error message, prefix/suffix |
| Card | Elevated, Outlined, Filled | Default, Hover, Selected | Header, content, actions slots |
| Badge | Status (6 colors), Count, Dot | Default | Size (sm/md) |
| Avatar | Image, Initials, Fallback | Default | Size (xs/sm/md/lg/xl), status indicator |
| Tooltip | Top, Bottom, Left, Right | Hover, Focus | Delay, arrow |
| Modal | Small, Medium, Large, Full | Open, Closing | Backdrop, focus trap, escape close |
| Table | Dense, Comfortable | Sortable, Selectable, Expandable | Pagination, column visibility |
| Tabs | Line, Enclosed | Active, Disabled | Keyboard navigation |
| Accordion | Single, Multiple | Expanded, Collapsed | Icon rotation |
| Progress | Linear, Circular | Determinate, Indeterminate | Label, color variants |
| Skeleton | Text, Card, Table | Pulse, Wave | Loading placeholders |
| Empty State | Illustrated, Minimal | Default | Action button, helpful copy |

### 5.2 Learning-Specific Components

| Component | Description | API Mapping |
|-----------|-------------|-------------|
| CitationChip | Clickable source reference with preview tooltip | `citations` in notes, concept sources |
| MasteryBadge | Colored dot + label (Weak→Mastered) | `mastery_score` 0.0–1.0 |
| FSRSGradeButtons | 4-button: Again/Hard/Good/Easy | POST /memory/cards/{id}/review |
| DueCard | Card front/back with progress | GET /memory/cards/due |
| TimelineItem | Time-block with type icon (study/review/focus/break) | plan_items + due reviews merged |
| ConceptGraph | Interactive node-link diagram | concept.relationships |
| SourceStatusStepper | Queued → Extracting → Embedding → Ready | source.status |
| UsageMeter | Progress bar with limit, soft/hard warning | usage_meters + plan limits |
| StreakRing | Circular progress with flame icon | analytics streak_days |
| ReviewHeatmap | Calendar grid with intensity colors | review_logs by date |

## 6. Screen Specifications (Detailed)

### 6.1 AUTH-01: Sign Up

```
┌─────────────────────────────────────────────────────────────┐
│                    LearnFlow AI                              │
│  Your Personal AI Learning & Memory Companion               │
├─────────────────────────────────────────────────────────────┤
│  Create your account                                        │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ Email                                        ▼      │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ Password                                    👁      │   │
│  └─────────────────────────────────────────────────────┘   │
│  8+ chars, 1 number, 1 symbol                              │
│                                                             │
│  [Create Account]  ← Primary, full-width                   │
│                                                             │
│  ────────────────── or ──────────────────                  │
│                                                             │
│  [Continue with Google]  ← Ghost, P2 only                  │
│                                                             │
│  By continuing, you agree to our Terms of Service          │
│  and Privacy Policy (DPDP Act 2023 compliant)              │
└─────────────────────────────────────────────────────────────┘
```

**Validation**: Email format, password strength (real-time), TOS checkbox
**Error States**: Invalid email, weak password, email exists, network error
**API**: Redirects to Cognito hosted UI; callback to AUTH-02

### 6.2 AUTH-03 to AUTH-05: Onboarding Flow (3 Steps)

```
Step 1: Goals                          Step 2: Topics                      Step 3: Time Budget
┌─────────────────────┐                ┌─────────────────────┐             ┌─────────────────────┐
│ What's your goal?   │                │ What do you want    │             │ Weekly study time   │
│                     │                │ to learn?           │             │                     │
│ ● Exam preparation  │                │ ████████████  ML    │             │ ┌───────────────┐  │
● Career growth       │                │ ██████████    Stats │             │ │  5  hours/week  │  │
○ Personal interest   │                │ ████████    Python  │             │ └───────────────┘  │
○ Skill certification │                │ + Add topic         │             │        1    20      │
○ Other...            │                │                     │             │ ←─────────────────→ │
                      │                │ [Skip]  [Continue]  │             │                     │
[Back]  [Continue]    │                └─────────────────────┘             [Back]  [Continue]  │
└─────────────────────┘                                                   └─────────────────────┘
```

**Progress Indicator**: 3-step dots at top
**Skip**: Only Goal required; Topics & Time Budget skippable (defaults applied)
**API**: Each step PATCH /users/me with partial profile

### 6.3 KB-01: Sources List

```
┌─────────────────────────────────────────────────────────────────┐
│ Knowledge Bank                              [+ Import Source]   │
├─────────────────────────────────────────────────────────────────┤
│ [Search...]  [Type ▼]  [Status ▼]  [Sort ▼]                     │
├─────────────────────────────────────────────────────────────────┤
│ ┌──────────────┬──────────┬──────────┬─────────┬────────────┐  │
│ │ Title        │ Type     │ Status   │ Chunks  │ Updated    │  │
│ ├──────────────┼──────────┼──────────┼─────────┼────────────┤  │
│ │ ML Lecture 1 │ YouTube  │ ✓ Ready  │ 24      │ 2h ago     │  │
│ │ Statistics   │ PDF      │ ⟳ Embed  │ 12      │ 5m ago     │  │
│ │ My Notes     │ Text     │ ✓ Ready  │ 8       │ 1d ago     │  │
│ └──────────────┴──────────┴──────────┴─────────┴────────────┘  │
│                                                                 │
│ ◄ Prev  1  2  3  Next ►   Showing 1–10 of 47                  │
└─────────────────────────────────────────────────────────────────┘
```

**Row Actions** (hover): View Notes, View Concepts, Retry (if failed), Delete
**Empty State**: Illustration + "Import your first source" CTA
**Filters**: Type chips, Status chips, Date range picker
**Pagination**: Cursor-based (API), page size selector (10/20/50)

### 6.4 KE-01: Notes View with Citations

```
┌─────────────────────────────────────────────────────────────────┐
│ ← Back                    ML Fundamentals Lecture          v1.2  │
├─────────────────────────────────────────────────────────────────┤
│ # Machine Learning Fundamentals                        [Edit]    │
│                                                                 │
│ ## Summary                                             ①        │
│ This lecture covers...                          [CitationChip]  │
│                                                                 │
│ ## Key Concepts                                                  │
│ • Gradient Descent ② ③                                          │
│ • Loss Functions ④                                              │
│ • Regularization ⑤                                              │
│                                                                 │
│ ## Definitions                                                   │
│ **Gradient Descent**: An optimization algorithm... ②            │
│                                                                 │
│ ## Examples                                                      │
│ ```python                                                        │
│ # Gradient descent step                                         │
│ w = w - lr * gradient                                           │
│ ```                                                              │
│                                                                 │
│ ┌─────────────────────────────────────────────────────────────┐  │
│ │ Citations                                                      │  │
│ │ ① 00:05–02:30 "Introduction to ML"          [View Source]   │  │
│ │ ② 05:15–08:45 "Gradient Descent Explained"  [View Source]   │  │
│ │ ③ 12:00–14:20 "Learning Rate Tuning"       [View Source]   │  │
│ └─────────────────────────────────────────────────────────────┘  │
│                                                                 │
│ [Regenerate Notes]  [Version History]  [Export]                 │
└─────────────────────────────────────────────────────────────────┘
```

**CitationChip**: Hover → tooltip with chunk preview + timestamp; Click → scroll to source chunk
**Version History**: Modal with diff view, restore button
**Edit**: Opens KE-02 (Markdown editor with citation preservation)

### 6.5 MC-02: Active Recall Session

```
┌─────────────────────────────────────────────────────────────────┐
│ Review Session                        3 of 12    ◀  ▶           │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│         ┌─────────────────────────────────┐                    │
│         │                                 │                    │
│         │     What is the update rule     │                    │
│         │     for gradient descent?       │                    │
│         │                                 │                    │
│         └─────────────────────────────────┘                    │
│                                                                 │
│                    [Show Answer]                               │
│                                                                 │
│ ─────────────────────────────────────────────────────────────  │
│                                                                 │
│         ┌─────────────────────────────────┐                    │
│         │     w = w - α∇L(w)              │                    │
│         │     (weight = weight - lr×grad) │                    │
│         └─────────────────────────────────┘                    │
│                                                                 │
│   [Again]  [Hard]  [Good]  [Easy]                              │
│   1        2        3        4                                 │
│                                                                 │
│   Session: 2m 34s    Streak: 7 days    Due today: 9 remaining │
└─────────────────────────────────────────────────────────────────┘
```

**Keyboard Shortcuts**: Space=Show Answer, 1/2/3/4=Grade, ←/→=Navigate
**Timer**: Auto-starts on card show, pauses on answer reveal
**Progress**: Top bar with current/total, streak, remaining
**Haptic**: Mobile vibration on grade (if supported)

### 6.6 SC-01: Today View (Merged Plan + Due Reviews)

```
┌─────────────────────────────────────────────────────────────────┐
│ Today · Dec 18, 2024                    Streak: 7 🔥  85%      │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│ ┌────────────────────────────────────────────────────────────┐  │
│ │ 09:00–10:00  📚 Study: Gradient Descent              [Start] │  │
│ │ 10:00–10:15  ☕ Break                                                         │  │
│ │ 10:15–11:15  🔁 Review: 12 cards due                  [Start] │  │
│ │ 11:15–11:30  ☕ Break                                                         │  │
│ │ 11:30–12:30  🎯 Focus: ML Concepts (Pomodoro)         [Start] │  │
│ └────────────────────────────────────────────────────────────┘  │
│                                                                 │
│ ┌────────────────────────────────────────────────────────────┐  │
│ │ Due Reviews (12 cards)                              [Start All]│  │
│ │ Concepts: Gradient Descent (5), Loss Functions (4),        │  │
│ │           Regularization (3)                               │  │
│ └────────────────────────────────────────────────────────────┘  │
│                                                                 │
│ Progress: 2/5 sessions complete  ████████░░  60%                │
└─────────────────────────────────────────────────────────────────┘
```

**Merge Logic**: Plan items + due reviews sorted by time; conflicts resolved by priority
**Quick Actions**: "Start" buttons launch SC-05 (Focus) or MC-02 (Review)
**Reschedule**: If behind, inline "Reschedule remaining" → SC-04

### 6.7 LA-01: Core Analytics Dashboard

```
┌─────────────────────────────────────────────────────────────────┐
│ Analytics Dashboard                                    [Export] │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐   │
│ │  7 days │ │  84     │ │  5.2 hrs│ │  78%    │ │  3      │   │
│ │ Streak  │ │ Reviews │ │ Study   │ │ Recall  │ │ Weak    │   │
│ │ 🔥      │ │ this wk │ │ this wk │ │ Strength│ │ Concepts│   │
│ └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘   │
│                                                                 │
│ ┌─────────────────────────┐ ┌────────────────────────────────┐ │
│ │ Recall Strength Trend   │ │ Concept Mastery Distribution   │ │
│ │                         │ │                                 │ │
│ │ 1.0 ┤        ╭──╮       │ │ ████████████ Mastered (12)     │ │
│ │ 0.8 ┤    ╭──╯  ╰──╮     │ │ ████████ Strong (8)            │ │
│ │ 0.6 ┤╭──╯        ╰──╮   │ │ ██████ Building (15)           │ │
│ │ 0.4 ┤╯            ╰──╮  │ │ ████ Learning (6)              │ │
│ │ 0.2 ┤                ╰──│ │ ██ Weak (3)                    │ │
│ │     └─Mon─Tue─Wed─Thu─Fri│ │                                 │ │
│ └─────────────────────────┘ └────────────────────────────────┘ │
│                                                                 │
│ ┌─────────────────────────┐ ┌────────────────────────────────┐ │
│ │ Plan Adherence          │ │ Review Rating Distribution     │ │
│ │                         │ │                                 │ │
│ │ Week 1  ████████░░  82% │ │ Again  ████  (12%)             │ │
│ │ Week 2  ██████████  94% │ │ Hard   ████████  (28%)         │ │
│ │ Week 3  ████████░░  78% │ │ Good   ████████████  (45%)     │ │
│ │ Week 4  ████████████ 100%│ │ Easy   █████  (15%)            │ │
│ └─────────────────────────┘ └────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

**Interactivity**: Hover charts for values; Click concept bar → KE-04; Date range picker
**Export**: PDF report (P2), CSV data

## 7. Accessibility Requirements (WCAG 2.1 AA)

| Requirement | Implementation |
|-------------|----------------|
| **Keyboard Navigation** | All interactive elements reachable; focus visible; tab order logical |
| **Screen Readers** | Semantic HTML (Streamlit limitations: use ARIA labels); alt text for images; live regions for dynamic content |
| **Color Contrast** | 4.5:1 text, 3:1 UI elements; verified in Figma; dark mode tested |
| **Focus Indicators** | 2px solid `color-border-focus` outline; never removed |
| **Error Identification** | Inline field errors + summary; `aria-invalid`, `aria-describedby` |
| **Language** | `lang="en"` default; `lang="hi"` for Hindi content; `dir="ltr"` |
| **Zoom/Resize** | Content reflows at 200% zoom; no horizontal scroll at 320px |
| **Motion** | Respect `prefers-reduced-motion`; disable non-essential animations |
| **Touch Targets** | Minimum 44×44px; 8px spacing between adjacent targets |

## 8. Streamlit Implementation Constraints

| Limitation | Workaround |
|------------|------------|
| No custom HTML/JS | Use native components; inject CSS via `st.markdown(unsafe_allow_html=True)` |
| Limited component library | Build composites from primitives; document patterns |
| Rerun model | Use `st.session_state` for persistence; debounce inputs |
| No true modal dialogs | Use `st.expander` or sidebar for secondary flows |
| Fixed layout width | Use `st.columns` for responsive grids; max-width container |
| WebSocket session | Handle reconnection gracefully; persist draft state |
| Theming | Config via `.streamlit/config.toml` + custom CSS injection |

## 9. Figma Deliverables Checklist

| Deliverable | Status | Notes |
|-------------|--------|-------|
| Design System (Tokens) | 📋 Planned | Colors, Typography, Spacing, Shadows, Radius, Breakpoints |
| Component Library | 📋 Planned | All core + learning-specific components with variants/states |
| Screen Designs (MVP) | 📋 Planned | 25 screens per Screen Inventory §3 |
| Screen Designs (P1) | 📋 Planned | 5 screens behind feature flags |
| User Flow Diagrams | 📋 Planned | 4 journeys with decision points |
| Responsive Breakpoints | 📋 Planned | Mobile/Tablet/Desktop for each screen |
| Accessibility Annotations | 📋 Planned | Focus order, ARIA labels, contrast notes |
| Dev Mode Export | 📋 Planned | Tokens JSON, component specs, CSS variables |
| Design Handoff | 📋 Planned | Jira story links per ADR-011 |

## 10. Traceability to API & Requirements

| Screen | API Endpoints | PRD FR | Wave 0.6 Spec |
|--------|---------------|--------|---------------|
| AUTH-01–06 | /auth/*, PATCH /users/me, POST /sources | FR-PL-1, FR-PL-2 | 06-API-RESOURCE-DESIGN §3.9 |
| KB-01–05 | GET/POST /sources, GET /search | FR-KB-1..8 | §3.1, §3.2 |
| KE-01–05 | GET /notes, /concepts, POST /search | FR-KE-1..6 | §3.2, §3.3 |
| MC-01–05 | GET/POST /memory/* | FR-MC-1..5 | §3.5 |
| SC-01–05 | GET/POST /plans, /sessions, /plans/today | FR-SC-1..7 | §3.5 |
| LA-01–04 | GET /analytics/* | FR-LA-1..4 | §3.7 |
| PL-01–06 | GET/PATCH /users/me, /subscription, /usage, /integrations | FR-PL-1..9 | §3.9 |

## 11. Open Decisions for Wave 0.7

| Decision | Options | Owner | Target |
|----------|---------|-------|--------|
| D-044 | Figma component library approach: Atomic vs Composite-first | UX Designer | Week 1 |
| D-045 | Streamlit theming: Config.toml only vs CSS injection hybrid | Frontend Engineer | Week 1 |
| D-046 | Mobile layout strategy: Stack all columns vs horizontal scroll | UX Designer | Week 2 |
| D-047 | Citation UX: Inline chips vs sidebar panel vs modal | UX Designer | Week 2 |
| D-048 | Empty state illustrations: Custom vs licensed library | UX Designer | Week 2 |
| D-049 | Dark mode: Full support vs light-only MVP | Frontend Engineer | Week 3 |

## 12. Wave 0.7 Timeline (2 Weeks)

| Week | Focus | Deliverables |
|------|-------|--------------|
| **Week 1** | Design System + Core Components | Tokens JSON, Component library (Figma), 5 core screens |
| **Week 2** | Screen Completion + Handoff | All 25 MVP screens, 5 P1 screens, Flow diagrams, Dev Mode export, Jira story links |

## 13. Acceptance Criteria for Wave 0.7

- [ ] Design system tokens exported as JSON + CSS variables
- [ ] All 30 screens designed in Figma (25 MVP + 5 P1)
- [ ] All components have variants/states documented
- [ ] Responsive designs for 4 breakpoints per screen
- [ ] Accessibility annotations on all screens
- [ ] User flow diagrams for 4 journeys
- [ ] Dev Mode links added to Jira stories (per ADR-011)
- [ ] Design review passed (UX + Accessibility + Engineering)
- [ ] Traceability matrix updated with Figma frame links
- [ ] check-docs.ps1 extended for Wave 0.7 required docs