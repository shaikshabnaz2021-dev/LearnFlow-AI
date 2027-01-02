# Stitch/Figma Validation (Track B)

## CURRENT — LEARNFLOW-17 · Phase 1

**promotion pending user approval; Stitch-exploration remains non-canonical**

[Review packet and exact proposed frame tree](../../ui-reference/stitch-dashboard/figma-promotion-evidence.md) · [Screen traceability](../../planning/traceability-matrix.md) · [ADR-011](../../adr/ADR-011-design-development-workflow.md)

The starting tree contains the design-system Markdown. The Dashboard HTML and its avatar were removed in `db9f132`. The source review used their last pre-removal tree `451cd84` and the registered Streamlit pages at `1b64e0b`. No design assets were restored or promoted. Historical browser evidence does not establish current responsive parity.

| Screen | Consistency observed in code | Difference or check before approval |
| --- | --- | --- |
| Dashboard | Navy navigation, learning hero, five stages, method tiles, metrics and memory rail | HTML places progress beside Next Milestone and uses a preview modal and six methods. The UI has rail progress, inline preview, four methods and no milestone card. Preserve frozen scope. |
| Today's Learning | Blue topic accent, five stages, teal review count, bordered activity panel | Topic selection uses a popover. Check order and focus after switching at narrow widths. |
| Knowledge Bank | Status labels, source disclosures, badges and detail tabs | Native expanders replace custom cards. Check long titles and retry controls at 375 px. |
| Notes / Concepts | Version chip, citation disclosure, labelled edit form, concept score paired with text | Check native column stacking, long citations and distinct missing versus measured-zero scores. |
| Memory Vault | Purple weakness accent, search and state controls, labelled progress and review detail | Weak list and browser use equal grid tracks. Verify drill-down focus and filtered empty state. |
| Active Recall | Purple prompt, answer form, score and labelled hit/missed chips | Check keyboard submit, busy form, recovery and text wrapping. |
| Smart Revision | Teal due label, textual counts, progress semantics and four named ratings | Queue uses a two-track flashcard plus one-track rail. Check reveal shortcut, rating order and count retry. |
| Analytics / History | Teal recall trends, metrics, chart descriptions, text-labelled tables and topic filter | Native table and chart controls need keyboard, zoom and contrast review. History uses review aggregates. |

MEDIUM-B1 remains open for independent screen exports. Seven groups reuse patterns under the recorded ADR-011 exception. MEDIUM-B2 remains open for user-approved Figma promotion. The design-system narrative and token table differ on purple. Error colors, desktop display size, native shell sizing and dark-mode parity also require review. No browser, accessibility certification or Figma approval is claimed.

## HISTORICAL — provider package at e987e17

Unchanged this pass. The only Stitch export remains docs/ui-reference/stitch-dashboard/ (design-system + dashboard export), marked Stitch-exploration and non-canonical per D-027/ADR-011. All other screens ship under the recorded pattern-reuse exception. No new design features introduced; visual identity preserved. Figma promotion review remains pending (carried finding MEDIUM-B2) and is an explicit approval gate before any M4 UI work consumes new frames. Per-screen traceability rows retained in the matrix copy (12-TRACEABILITY-MATRIX.md).
