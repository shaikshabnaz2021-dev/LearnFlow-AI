"""Global CSS string injected once by main.py via st.markdown(..., unsafe_allow_html=True)."""

from __future__ import annotations

from streamlit_app.theme import tokens as T


def get_global_css() -> str:
    """Return the full <style> block for LearnFlow AI."""
    return f"""
<style>
/* ===== Google Fonts ===== */
@import url('https://fonts.googleapis.com/css2?family=Alata&family=Instrument+Sans:wght@400;500;600&family=Source+Code+Pro:wght@600&display=swap');

/* ===== CSS Custom Properties ===== */
:root {{
    --lf-primary:            {T.PRIMARY};
    --lf-primary-container:  {T.PRIMARY_CONTAINER};
    --lf-primary-soft:       {T.PRIMARY_SOFT};
    --lf-secondary:          {T.SECONDARY};
    --lf-secondary-container:{T.SECONDARY_CONTAINER};
    --lf-tertiary:           {T.TERTIARY};
    --lf-tertiary-container: {T.TERTIARY_CONTAINER};
    --lf-teal:               {T.TEAL};
    --lf-teal-container:     {T.TEAL_CONTAINER};
    --lf-success:            {T.SUCCESS};
    --lf-success-container:  {T.SUCCESS_CONTAINER};
    --lf-warning:            {T.WARNING};
    --lf-warning-container:  {T.WARNING_CONTAINER};
    --lf-background:         {T.BACKGROUND};
    --lf-surface:            {T.SURFACE};
    --lf-surface-container:  {T.SURFACE_CONTAINER};
    --lf-outline:            {T.OUTLINE_VARIANT};
    --lf-on-surface:         {T.ON_SURFACE};
    --lf-on-surface-variant: {T.ON_SURFACE_VARIANT};
    --lf-shadow:             {T.CARD_SHADOW};
    --lf-radius:             {T.RADIUS_DEFAULT}px;
    --lf-radius-lg:          {T.RADIUS_LG}px;
    --lf-space-sm:           {T.SPACE_SM}px;
    --lf-space-md:           {T.SPACE_MD}px;
    --lf-space-lg:           {T.SPACE_LG}px;
}}

/* ===== Base typography ===== */
html, body, [class*="css"] {{
    font-family: {T.FONT_BODY};
    color: {T.ON_SURFACE};
}}

/* ===== Display text ===== */
.lf-display {{
    font-family: {T.FONT_DISPLAY};
    font-size: 28px;
    font-weight: 400;
    color: {T.ON_SURFACE};
    line-height: 1.2;
    margin: 0 0 {T.SPACE_SM}px 0;
}}
.lf-headline {{
    font-family: {T.FONT_DISPLAY};
    font-size: 20px;
    font-weight: 400;
    color: {T.ON_SURFACE};
    line-height: 1.3;
    margin: 0 0 {T.SPACE_SM}px 0;
}}
.lf-title {{
    font-family: {T.FONT_BODY};
    font-size: 16px;
    font-weight: 600;
    color: {T.ON_SURFACE};
    margin: 0 0 {T.SPACE_XS}px 0;
}}
.lf-label-sm {{
    font-family: {T.FONT_BODY};
    font-size: 12px;
    font-weight: 500;
    color: {T.ON_SURFACE_VARIANT};
    letter-spacing: 0.01em;
}}
.lf-mono {{
    font-family: {T.FONT_MONO};
    font-size: 13px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
}}

.lf-header, .lf-title, .lf-headline, .lf-label-sm, .lf-card, .lf-row > * {{
    min-width: 0;
    overflow-wrap: anywhere;
}}

/* ===== Cards ===== */
.lf-card {{
    background: {T.SURFACE};
    border: 1px solid {T.OUTLINE_VARIANT};
    border-radius: {T.RADIUS_DEFAULT}px;
    padding: {T.SPACE_MD}px;
    box-shadow: {T.CARD_SHADOW};
    margin-bottom: {T.SPACE_MD}px;
}}
.lf-card-header {{
    display: flex;
    align-items: center;
    gap: {T.SPACE_SM}px;
    margin-bottom: {T.SPACE_MD}px;
}}
.lf-card-title {{
    font-family: {T.FONT_BODY};
    font-size: 15px;
    font-weight: 600;
    color: {T.ON_SURFACE};
}}

/* ===== Accent card variants ===== */
.lf-purple-card {{
    border-left: 4px solid {T.TERTIARY} !important;
}}
.lf-teal-card {{
    border-left: 4px solid {T.TEAL} !important;
}}
.lf-blue-card {{
    border-left: 4px solid {T.SECONDARY} !important;
}}

/* ===== Chips / Pills ===== */
.lf-chip {{
    display: inline-block;
    padding: 2px {T.SPACE_SM}px;
    border-radius: {T.RADIUS_FULL}px;
    font-size: 12px;
    font-weight: 500;
    line-height: 20px;
    max-width: 100%;
    white-space: normal;
    overflow-wrap: anywhere;
}}
.lf-chip-primary {{
    background: {T.SECONDARY_CONTAINER};
    color: {T.SECONDARY};
}}
.lf-chip-teal {{
    background: {T.TEAL_CONTAINER};
    color: {T.TEAL};
}}
.lf-chip-purple {{
    background: {T.TERTIARY_CONTAINER};
    color: {T.TERTIARY};
}}
.lf-chip-success {{
    background: {T.SUCCESS_CONTAINER};
    color: {T.SUCCESS};
}}
.lf-chip-warning {{
    background: {T.WARNING_CONTAINER};
    color: {T.WARNING};
}}
.lf-chip-surface {{
    background: {T.SURFACE_CONTAINER};
    color: {T.ON_SURFACE_VARIANT};
}}

/* ===== Numeric badge ===== */
.lf-badge-numeric {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 20px;
    height: 20px;
    padding: 0 6px;
    border-radius: {T.RADIUS_FULL}px;
    background: {T.SECONDARY};
    color: {T.ON_PRIMARY};
    font-size: 11px;
    font-weight: 600;
    font-variant-numeric: tabular-nums;
    line-height: 1;
}}

/* ===== Avatar initial circle ===== */
.lf-avatar {{
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    border-radius: {T.RADIUS_FULL}px;
    background: {T.PRIMARY};
    color: {T.ON_PRIMARY};
    font-size: 15px;
    font-weight: 600;
    text-transform: uppercase;
    flex-shrink: 0;
}}

/* ===== Progress bar ===== */
.lf-progress-container {{
    width: 100%;
    height: 6px;
    background: {T.SURFACE_CONTAINER};
    border-radius: {T.RADIUS_FULL}px;
    overflow: hidden;
    margin: 4px 0;
}}
.lf-progress-fill {{
    height: 100%;
    border-radius: {T.RADIUS_FULL}px;
    transition: width 0.3s ease;
}}
.lf-progress-green  {{ background: {T.SUCCESS}; }}
.lf-progress-amber  {{ background: {T.WARNING}; }}
.lf-progress-red    {{ background: {T.ERROR_COLOR}; }}
.lf-progress-blue   {{ background: {T.SECONDARY}; }}
.lf-progress-purple {{ background: {T.TERTIARY}; }}

/* ===== Brand logo ===== */
.lf-brand {{
    font-family: {T.FONT_DISPLAY};
    font-size: 20px;
    font-weight: 400;
    color: {T.ON_PRIMARY};
    display: flex;
    align-items: center;
    gap: {T.SPACE_SM}px;
}}

/* ===== Section headers ===== */
.lf-section-header {{
    display: flex;
    align-items: center;
    gap: {T.SPACE_SM}px;
    margin-bottom: {T.SPACE_MD}px;
    padding-bottom: {T.SPACE_SM}px;
    border-bottom: 1px solid {T.OUTLINE_VARIANT};
}}
.lf-section-title {{
    font-family: {T.FONT_BODY};
    font-size: 15px;
    font-weight: 600;
    color: {T.ON_SURFACE};
    margin: 0;
}}
.lf-section-icon {{
    font-size: 18px;
    color: {T.ON_SURFACE_VARIANT};
}}

/* ===== Method tile ===== */
.lf-method-tile {{
    background: {T.SURFACE};
    border: 1px solid {T.OUTLINE_VARIANT};
    border-radius: {T.RADIUS_MD}px;
    padding: {T.SPACE_MD}px;
    height: 100%;
    box-shadow: {T.CARD_SHADOW};
}}
.lf-method-icon {{
    font-size: 24px;
    margin-bottom: {T.SPACE_SM}px;
}}

/* ===== Dev placeholder ===== */
.lf-placeholder {{
    background: {T.WARNING_CONTAINER};
    border: 1px dashed {T.WARNING};
    border-radius: {T.RADIUS_DEFAULT}px;
    padding: {T.SPACE_SM}px {T.SPACE_MD}px;
    font-size: 12px;
    color: {T.WARNING};
    margin: {T.SPACE_SM}px 0;
}}

/* ===== Sidebar overrides ===== */
[data-testid="stSidebar"] {{
    background-color: {T.PRIMARY} !important;
}}
[data-testid="stSidebar"] * {{
    color: rgba(255,255,255,0.9) !important;
}}
[data-testid="stSidebar"] a {{
    color: rgba(255,255,255,0.9) !important;
}}
[data-testid="stSidebarNav"] {{
    background-color: {T.PRIMARY} !important;
}}

/* ===== Header area ===== */
.lf-header {{
    background: {T.SURFACE};
    border-bottom: 1px solid {T.OUTLINE_VARIANT};
    padding: {T.SPACE_MD}px 0;
    margin-bottom: {T.SPACE_LG}px;
}}
.lf-welcome-text {{
    font-family: {T.FONT_DISPLAY};
    font-size: 22px;
    font-weight: 400;
    color: {T.ON_SURFACE};
    margin: 0;
}}
.lf-tagline {{
    font-size: 13px;
    color: {T.ON_SURFACE_VARIANT};
    margin: 4px 0 0 0;
}}

/* ===== Utility ===== */
.lf-row {{
    display: flex;
    align-items: center;
    gap: {T.SPACE_SM}px;
    flex-wrap: wrap;
}}
.lf-spacer {{ height: {T.SPACE_MD}px; }}
.lf-divider {{
    height: 1px;
    background: {T.OUTLINE_VARIANT};
    margin: {T.SPACE_MD}px 0;
}}
</style>
"""
