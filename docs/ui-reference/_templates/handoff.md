# Codex Handoff — [Screen Name]

> **Status:** `Stitch-exploration` — awaiting Figma promotion before production build.
> Codex may implement against this document with **mock data only** until `Figma Frame ID` is populated in `design-spec.md`.

---

## 1. Quick Reference

| Field | Value |
|-------|-------|
| Screen ID | |
| Stitch export path | `docs/ui-reference/<screen>/` |
| Design spec | `docs/ui-reference/<screen>/design-spec.md` |
| Figma Frame URL | *(pending promotion)* |
| Design system | `docs/ui-reference/stitch-dashboard/learnflow_ai_design_system.md` |

---

## 2. Streamlit File Target

```
src/ui/pages/<screen_slug>.py
```

Reuse components from `src/ui/components/` where they exist. Create new ones in `src/ui/components/<component_name>.py` and register them in the component index.

## 3. Layout Implementation

Describe the Streamlit layout structure (columns, containers, tabs, expanders).

```python
# skeleton — replace with actual implementation
import streamlit as st

def render():
    st.title("...")
    col1, col2 = st.columns([2, 1])
    with col1:
        ...
    with col2:
        ...
```

## 4. Component Checklist

| Component | Streamlit equivalent | Existing? | File |
|-----------|---------------------|-----------|------|
| | | | |

## 5. State Implementations

### Loading
Use `st.spinner` or skeleton placeholders. API calls go in `with st.spinner("Loading...")`.

### Empty
Show an empty-state card with an action CTA. Copy from design spec §4.2.

### Error
Use `st.error()` with the exact copy from design spec §4.3. Log the raw error server-side only.

### Success / Default
Main content render path.

## 6. API Wiring

For each endpoint in design spec §9:

| Endpoint | Client function | Mock stub location |
|----------|-----------------|--------------------|
| | `src/ui/api/<module>.py` | `src/ui/mocks/<module>.py` |

Feature flag check before calling live API:
```python
from src.ui.config import USE_MOCK_DATA
if USE_MOCK_DATA:
    data = get_mock_<screen>()
else:
    data = api_client.<method>(...)
```

## 7. Design Token Wiring

Apply tokens via `src/ui/theme.py` or inline `st.markdown` CSS. Do not hardcode hex values in page files; always reference the token name.

## 8. Responsive Notes

Streamlit responsive constraints and workarounds specific to this screen.

## 9. Screenshot Capture

After implementation, run:
```bash
pytest tests/ui/screenshots/test_<screen>.py --screenshot=on
```
Screenshots land in `tests/ui/screenshots/output/<screen>/`.
Compare against reference images in `docs/ui-reference/<screen>/images/`.

## 10. Visual Mismatch Protocol

1. Run the screenshot comparison script: `python tools/ui/compare_screenshots.py <screen>`.
2. For each diff > 2% pixel change: document in `tests/ui/screenshots/diffs/<screen>/mismatch-log.md`.
3. Fix the mismatch (layout, token, copy) and re-run until all diffs are < 2%.
4. Attach the final diff report to the Jira implementation ticket before closing.

## 11. Acceptance Criteria

- [ ] All four states render without error.
- [ ] Screenshot diff < 2% against reference images for all breakpoints.
- [ ] All API calls use the correct client function (no raw `requests` calls).
- [ ] No hardcoded colors or pixel values.
- [ ] Keyboard navigation works across all interactive elements.
- [ ] Screen renders correctly at 375 px, 768 px, and 1440 px viewport widths.
