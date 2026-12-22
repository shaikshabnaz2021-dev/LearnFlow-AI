"""Design tokens for LearnFlow AI — single source of truth for all colour and spacing values.

No hex values should appear in any other file. Import from here instead.
"""

from __future__ import annotations

# ---------------------------------------------------------------------------
# Colour tokens
# ---------------------------------------------------------------------------

# Primary — Deep Navy
PRIMARY = "#00236F"
PRIMARY_CONTAINER = "#1E3A8A"
PRIMARY_SOFT = "#EFF4FF"

# Secondary — Bright Blue
SECONDARY = "#0051D5"
SECONDARY_CONTAINER = "#DBEAFE"

# Tertiary — Purple (Memory Vault, Active Recall)
TERTIARY = "#5B21B6"
TERTIARY_CONTAINER = "#EDE9FE"

# Teal (Smart Revision, FSRS)
TEAL = "#0F766E"
TEAL_CONTAINER = "#CCFBF1"

# Semantic
SUCCESS = "#15803D"
SUCCESS_CONTAINER = "#DCFCE7"
WARNING = "#B45309"
WARNING_CONTAINER = "#FEF3C7"
ERROR_COLOR = "#B91C1C"
ERROR_CONTAINER = "#FEE2E2"

# Surface / Background
BACKGROUND = "#F8FAFC"
SURFACE = "#FFFFFF"
SURFACE_CONTAINER = "#F1F5F9"
OUTLINE_VARIANT = "#CBD5E1"

# Text
ON_SURFACE = "#0B1C30"
ON_SURFACE_VARIANT = "#475569"
ON_PRIMARY = "#FFFFFF"

# ---------------------------------------------------------------------------
# Typography tokens
# ---------------------------------------------------------------------------

FONT_DISPLAY = "Alata, 'Instrument Sans', sans-serif"
FONT_BODY = "'Instrument Sans', sans-serif"
FONT_MONO = "'Source Code Pro', monospace"

# ---------------------------------------------------------------------------
# Spacing scale (px)
# ---------------------------------------------------------------------------

SPACE_XS = 4
SPACE_SM = 8
SPACE_MD = 16
SPACE_LG = 24
SPACE_XL = 32
SPACE_SECTION = 40

# ---------------------------------------------------------------------------
# Border radius scale (px)
# ---------------------------------------------------------------------------

RADIUS_SM = 6
RADIUS_DEFAULT = 10
RADIUS_MD = 12
RADIUS_LG = 16
RADIUS_XL = 20
RADIUS_FULL = 9999

# ---------------------------------------------------------------------------
# Shadow
# ---------------------------------------------------------------------------

CARD_SHADOW = "0 1px 3px rgba(11,28,48,0.05), 0 4px 12px rgba(11,28,48,0.03)"
