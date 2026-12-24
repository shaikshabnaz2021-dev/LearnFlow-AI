---
name: "LearnFlow AI Design System"
description: "A calm, structured SaaS design system for LearnFlow AI pairing deep navy authority with bright educational accents and crisp white surfaces."
---

> **⚠️ EXPLORATION REFERENCE ONLY (D-059, Proposed)** — This document is a non-canonical Stitch export per D-027/ADR-011. Canonical design tokens come from the Figma Dev Mode export. No code may be built from this document until it is linked to a reviewed Figma screen. See DECISION-LOG.md D-027 and D-059.

## Overview

LearnFlow AI is a personal AI learning companion for students and working professionals who want to learn any topic on any day, retain knowledge long-term through FSRS spaced repetition, and apply what they learn in real-world scenarios.

The visual language is **Modern SaaS & Structured Clarity**: clean white and cool-tinted surfaces, deep navy blue authority for primary navigation and key actions, and purposeful bright blue, purple, teal, and green accents to distinguish learning stages, memory strength, and study methods without visual clutter. Cards use generous rounded corners, crisp hairline borders, and subtle elevation so learners can scan their daily plan, Memory Vault, and FSRS revision queue effortlessly.

## Colors

The palette anchors on **Deep Navy** (`#00236F` / `#1E3A8A`) for primary focus and brand trust, supported by **Bright Blue** (`#0051D5`) for active learning flows, **Electric Purple** (`#37007E` / `#7C3AED`) for Memory Vault and cognitive recall, **Teal** (`#0F766E`) for FSRS smart revision and insights, and **Forest Green** (`#15803D`) for mastery and completion states.

- **Primary (Deep Navy):** Brand identity, active navigation highlights, and primary "Start Learning" CTAs.
- **Secondary (Bright Blue):** Interactive learning actions, progress indicators, and focus states.
- **Tertiary (Purple):** Memory Vault, Active Recall, and cognitive understanding modules.
- **Teal & Success:** FSRS Smart Revision, retention metrics, and completed milestones.
- **Warning & Error:** Concepts due soon, weak areas needing focus, and overdue reviews.

```yaml
colors:
  teal: "#0F766E"
  on-teal: "#FFFFFF"
  teal-container: "#CCFBF1"
  on-teal-container: "#134E4A"
  success: "#15803D"
  on-success: "#FFFFFF"
  success-container: "#DCFCE7"
  on-success-container: "#14532D"
  warning: "#B45309"
  on-warning: "#FFFFFF"
  warning-container: "#FEF3C7"
  on-warning-container: "#78350F"
  light:
    primary: "#00236F"
    on-primary: "#FFFFFF"
    primary-container: "#1E3A8A"
    on-primary-container: "#FFFFFF"
    primary-soft: "#EFF4FF"
    on-primary-soft: "#00236F"
    secondary: "#0051D5"
    on-secondary: "#FFFFFF"
    secondary-container: "#DBEAFE"
    on-secondary-container: "#002A78"
    tertiary: "#5B21B6"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#EDE9FE"
    on-tertiary-container: "#3B0764"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#F8FAFC"
    on-background: "#0B1C30"
    surface: "#FFFFFF"
    surface-dim: "#F1F5F9"
    surface-bright: "#FFFFFF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F8FAFC"
    surface-container: "#F1F5F9"
    surface-container-high: "#E5EEFF"
    surface-container-highest: "#D3E4FE"
    on-surface: "#0B1C30"
    surface-variant: "#E2E8F0"
    on-surface-variant: "#475569"
    outline: "#64748B"
    outline-variant: "#CBD5E1"
  dark:
    primary: "#B6C4FF"
    on-primary: "#05297A"
    primary-container: "#1E3A8A"
    on-primary-container: "#DBE1FF"
    primary-soft: "#102034"
    on-primary-soft: "#B6C4FF"
    secondary: "#B4C5FF"
    on-secondary: "#002A78"
    secondary-container: "#0053DB"
    on-secondary-container: "#EEF0FF"
    tertiary: "#D2BBFF"
    on-tertiary: "#3F008E"
    tertiary-container: "#5200B5"
    on-tertiary-container: "#EADDFF"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#031427"
    on-background: "#D3E4FE"
    surface: "#0B1C30"
    surface-dim: "#031427"
    surface-bright: "#2A3A4F"
    surface-container-lowest: "#000F21"
    surface-container-low: "#0B1C30"
    surface-container: "#102034"
    surface-container-high: "#1B2B3F"
    surface-container-highest: "#26364A"
    on-surface: "#D3E4FE"
    surface-variant: "#334155"
    on-surface-variant: "#CBD5E1"
    outline: "#94A3B8"
    outline-variant: "#334155"
```

## Typography

A three-role Google Fonts pairing balances clarity with technical precision: **Alata** gives headings and KPIs geometric warmth, **Instrument Sans** keeps body copy, navigation, and dense learning cards effortlessly readable, and **Source Code Pro** renders technical terms, FSRS intervals, and numeric metrics with crisp alignment.

```yaml
typography:
  display-lg:
    fontFamily: "Alata"
    fontSize: 36px
    fontWeight: 400
    lineHeight: 44px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Alata"
    fontSize: 28px
    fontWeight: 400
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Alata"
    fontSize: 24px
    fontWeight: 400
    lineHeight: 32px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Alata"
    fontSize: 20px
    fontWeight: 400
    lineHeight: 28px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Instrument Sans"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Instrument Sans"
    fontSize: 15px
    fontWeight: 400
    lineHeight: 22px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0.1px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.2px
  mono-md:
    fontFamily: "Source Code Pro"
    fontSize: 13px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

LearnFlow AI uses a responsive SaaS application shell:
- **Desktop (`lg:` >= 1024px):** Fixed 248px left navigation sidebar, sticky 68px top utility header, and a 12-column fluid main content grid (8 columns primary learning workflow + 4 columns Memory Vault, Smart Revision, and Progress rail) with 24px gutters.
- **Tablet (`md:` 768px–1023px):** Collapsible drawer sidebar triggered from the top header, 2-column balanced bento grid.
- **Mobile (`< 768px`):** Slide-over navigation drawer, single-column stacked cards with 16px page margins and full-width primary actions.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy is established primarily through surface contrast (`surface-container-low` `#F8FAFC` canvas behind `surface` `#FFFFFF` cards) paired with crisp `1px` `outline-variant` (`#CBD5E1` / `#E2E8F0`) borders and soft, diffused ambient shadows (`0 1px 3px rgba(11, 28, 48, 0.05), 0 4px 12px rgba(11, 28, 48, 0.03)`). Interactive cards lift slightly on hover without heavy drop shadows or glassmorphic blur.

## Shapes

Cards and containers use generous, approachable radii that feel modern and friendly without looking toy-like. Nested elements step their radius down proportionally (`inner = outer - padding`).

```yaml
rounded:
  sm: 6px
  DEFAULT: 10px
  md: 12px
  lg: 16px
  xl: 20px
  full: 9999px
```

## Motion & Micro-interaction

Motion is crisp, purposeful, and respects `prefers-reduced-motion`. Hover and selection states respond within 120ms; drawers, tabs, and interactive modals enter smoothly in 220ms with an ease-out curve. Only `transform`, `opacity`, and color properties animate.

```yaml
motion:
  state-change:
    duration: 120ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone:** Encouraging, clear, and practical—like a sharp, supportive tutor. Avoid hype or buzzwords.
- **Capitalisation:** Title Case for navigation items, section titles, and primary CTAs (`Start Learning`, `Start Revision`, `Memory Vault`); sentence case for descriptions and tips.
- **Terminology:** Consistently use *Memory Vault* (past topics), *Smart Revision* (FSRS due queue), *Active Recall*, and *Today's Learning*. Never imply a rigid 90-day lock-in—emphasize *Any Topic, Any Day*.
- **P1 nav items:** *Application Practice* is a P1 feature (Application Coach, D-012); do not treat it as an MVP navigation requirement in dashboard-parity work.
- **Button Labels:** Action-oriented verb phrases (`Start Learning`, `Start Revision`, `Review Now`, `Explore Topic`).
- **Numbers:** Always use `tabular-nums` for percentages, FSRS intervals (`in 1 day`, `Due today`), and study durations (`15 min`, `25:00`).

## Components

> **NOTE (Proposed, D-059):** This design system document is a non-canonical Stitch exploration reference per D-027/ADR-011. The `@components/*.html` sticker sheet paths below are documentation placeholders — those files do not exist in this repository. Do not use this document as an engineering source until it is linked to a reviewed Figma screen.

Component implementations are documented as individual HTML sticker sheet files in
`components/`. Each file would contain the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. **These files are not present in this
repository and must be sourced from the reviewed Figma export before use.**

- **Badge** → `@components/badge.html` *(placeholder — file not in repository)*
- **Button** → `@components/button.html` *(placeholder — file not in repository)*
- **Card** → `@components/card.html` *(placeholder — file not in repository)*
- **Input Field** → `@components/input-field.html` *(placeholder — file not in repository)*
- **Typography** → `@components/typography.html` *(placeholder — file not in repository)*
