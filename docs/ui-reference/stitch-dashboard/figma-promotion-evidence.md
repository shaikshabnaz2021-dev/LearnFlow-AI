# M3 design review packet · LEARNFLOW-17

**promotion pending user approval; Stitch-exploration remains non-canonical**

No Figma file, node ID, approved tokens or design ticket was created. This packet describes the current UI for review under [ADR-011](../../adr/ADR-011-design-development-workflow.md) and D-027. It does not authorize implementation from Stitch.

## What was compared

- [Design system](learnflow_ai_design_system.md) at `e987e17`, including its D-059 notice, light/dark tables and placeholder sticker-sheet paths.
- [Historical Dashboard HTML](https://github.com/shaikshabnaz2021-dev/LearnFlow-AI/blob/451cd8423c4d8dc665bab86c07547d454082b42f/docs/ui-reference/stitch-dashboard/learnflow_ai_main_dashboard/code.html) and the referenced avatar `images/image_1.png` at `451cd84`. Commit `db9f132` removed both. The image is a profile asset. No separate exports for the other seven screen groups are present. To inspect locally run `git show 451cd84:docs/ui-reference/stitch-dashboard/learnflow_ai_main_dashboard/code.html`.
- Streamlit entrypoint, sidebar, dashboard components, registered page scripts, `theme/tokens.py`, `theme/styles.py` and root `.streamlit/config.toml`. Screen-level findings appear in [the validation record](../../reviews/m3-ollama-provider-package/11-STITCH-FIGMA-VALIDATION.md). This comparison covers source structure, copy and token values. Phase 2 will supply rendered evidence.

## Proposed Figma structure for review

Use synthetic examples in Figma. Rebuild editable Auto Layout frames and instances. Do not import learner screenshots into the design file. These names are proposed labels. All node IDs remain **PENDING**.

| Page | Contents in layer order |
| --- | --- |
| 00 · Review | Cover, ADR-011 gate, LEARNFLOW-17, source revision, [FR and API links](../../planning/traceability-matrix.md), open decisions |
| 01 · Foundations | Color variables, type styles, spacing and radius, shadow, motion, focus and contrast examples |
| 02 · Components | Shell, controls, feedback, learning, memory and analytics component sets from the inventory below |
| 03 · M3 screens | The ten numbered sections below, grouped into eight scenarios |
| 04 · Review notes | Responsive checks, state transitions, keyboard order, exceptions, approval record and future Dev Mode export reference |

For each section on page 03, create rows in the order **Desktop 1440×960**, **Desktop 1024×768**, **Tablet 768×1024**, **Mobile 375×812**. Each row has four frames in order **Loading / Empty / Error / Success**. Name frames `<section> / <width> / <state>`. The 1024 row is a design boundary check from the [UI spec](../../spec/07-UI-UX-DESIGN.md). The browser evidence set uses 1440, 768 and 375. Keep viewport height fixed in prototypes and allow vertical scroll. Use nested variants for partial failures, disclosure and interaction states.

Each root contains **Shell** with **Navigation** and **Main**. Main contains **Header**, **Feedback** and **Content** in reading order. Navigation contains brand, active destination, account controls, conditional due count and study CTA. Dashboard uses the greeting and account header. Other views use page title and supporting copy. Keep hidden destinations reachable through their existing paths.

| Section | Content layers in reading order | Additional variants |
| --- | --- | --- |
| 01 Dashboard | Primary → latest import, plan schedule, five stages, methods. Rail → learning progress, revision, weak concepts, session preview | Partial card failure, no plan, no due cards, unavailable profile |
| 02 Today's Learning | Topic and switcher → activities and session controls → global due count → stages and recommendations | No active topic, switching, in progress, completed |
| 03 Knowledge Bank | Refresh → source list → expanded source metadata and actions → Notes and Concepts tabs | First import, queued, processing, ready, failed, retry conflict, generation pending |
| 04a Notes | Filter and refresh → title and version → body → citations → edit form → version history | Viewing, editing, saving, restore confirmation or failure |
| 04b Concepts | Filter and refresh → concept name, aliases, score and definition → detail → relationships → mastery → provenance | Embedded tab, unassessed, measured zero, missing citations |
| 05 Memory Vault | Refresh → search and state filter → card expanders → weak list and explorer → selected mastery, related cards and review log | No matches, front/back, no snapshot, review history |
| 06 Active Recall Coach | Prompt and position → answer form → result, score and feedback → key points → next action | Checking, unevaluable, correct, incorrect, finished |
| 07 Smart Revision | Progress and due total → flashcard → reveal and four ratings → due queue → recent reviews and summary | Question, answer, saving, unconfirmed review, count retry, caught up |
| 08a Memory Analytics | Trend → totals → distribution and weakest concepts → topic table | Zero cards, nullable mastery, no weak scores, unavailable trend |
| 08b Learning History | Streak metrics → trend → topic filter → pagination and session table | No reviews, no recent trend, filtered page, unavailable streak |

## Component inventory and states

| Set | Variants and properties |
| --- | --- |
| Shell | Sidebar expanded, drawer open/closed, nav active/default, due count hidden/available, greeting and avatar fallback |
| Controls | Primary, secondary and tertiary actions with default, hover, focus, pressed, disabled and busy states. Labelled input, select, textarea, popover, tabs, disclosure, pagination and page link |
| Feedback | Skeleton for reads, spinner for work in progress, information for empty results, warning for partial data, error with retry, confirmed success. Include offline, timeout, unavailable provider, unauthorized and forbidden variants. Never show provider diagnostics. |
| Learning | Source row, import status chip, stage tile, activity list, method tile, note version and citation, concept detail |
| Memory | Numeric badge, percentage bar plus text, recall card, score and key-point chips, queue row, reveal control, rating group and completion summary |
| Analytics | Metric with label and unit, trend with text equivalent, distribution with counts, topic mastery and review tables |

## Mapping for design review

| Role | Stitch light reference | Streamlit mapping and review notes |
| --- | --- | --- |
| Navigation / primary | #00236F, #1E3A8A, #EFF4FF | PRIMARY, PRIMARY_CONTAINER, PRIMARY_SOFT. Root primaryColor matches navy. |
| Study / interaction | #0051D5, #DBEAFE | SECONDARY, SECONDARY_CONTAINER |
| Memory / recall | #5B21B6, #EDE9FE | TERTIARY pair matches the token table. The narrative also mentions #37007E and #7C3AED. Resolve in review. |
| Revision / mastery | #0F766E on #CCFBF1, #15803D on #DCFCE7 | TEAL and SUCCESS pairs |
| Warning / error | #B45309 on #FEF3C7, #BA1A1A on #FFDAD6 | WARNING matches. ERROR_COLOR and ERROR_CONTAINER use #B91C1C and #FEE2E2. Native alerts may use Streamlit defaults. |
| Canvas / surface / inset / border | #F8FAFC, #FFFFFF, #F1F5F9, #CBD5E1 | BACKGROUND, SURFACE, SURFACE_CONTAINER, OUTLINE_VARIANT. Hairline 1 px. |
| Text | #0B1C30, #475569 | ON_SURFACE and ON_SURFACE_VARIANT |
| Type | Alata display 36/44 desktop, 28/36 mobile, headline 20/28. Instrument Sans title 16/22, body 14/20, label 12/16. Source Code Pro mono 13/18. | Custom display is 28 px at all widths. Headline, title, small label and mono sizes match. Native widgets can inherit system sans. Check loaded fonts and tabular numerals before approval. |
| Geometry | Spacing 4 / 8 / 16 / 24 / 32 / 40. Radii 6 / 10 / 12 / 16 / 20 / pill. | SPACE_XS through SPACE_SECTION and RADIUS_SM through RADIUS_FULL. CARD_SHADOW combines 0 1 3 at 5% and 0 4 12 at 3% in #0B1C30. |

### Reflow and accessibility checks

- Stitch specifies a 248 px sidebar, sticky 68 px header and 12 columns split 8 + 4 at ≥1024 px with 24 px gutters. Its HTML uses a 16 rem sidebar. Streamlit uses native navigation, inline header and 2:1 dashboard columns. Preserve the implementation for comparison and record fixed sizes as differences.
- At 768–1023 px check the drawer, two balanced columns where content fits and the point at which wide cards stack. Below 768 px check a single column, 16 px margins, full-width primary actions and unclipped long titles. Today and Vault use a 320 px minimum grid track, analytics 325 px and revision 250 px. Browser reflow remains unverified.
- Verify keyboard traversal from navigation to title, controls, detail and next action. Confirm visible focus, escape and focus return on drawer/popover close. Check labelled inputs, 44 px touch targets, readable chart text equivalents, table keyboard access and zoom at 200%. Verify status and score with text as well as color. Announce failed saves and avoid false zeroes.
- Check 4.5:1 body text and 3:1 large text and UI contrast. Verify reduced motion against the 120 ms state, 220 ms enter and 150 ms exit references. Dark tokens exist in the exploration. Dark parity, actual motion, focus and screen-reader behavior are open checks.

### Approval gate

Review the deviations, responsive frames, data states and accessibility findings with the user. Only after approval may the design owner publish canonical frames, record real node IDs in the matrix, link Jira and export reviewed variables through Dev Mode. No approval or promotion is inferred from this packet.
