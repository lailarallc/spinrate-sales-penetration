"""Lailara Design System v2 — Python color constants.

Import individual tokens or full palettes:

    from lailara_palette import LL_CANVAS, LL_CHICAGO, LL_HK
    from lailara_palette import LL_CAT_8, LL_SEQ, LL_STATUS
"""

# ── Canvas ─────────────────────────────────────────────────
LL_CANVAS = "#f5f3ee"

# ── Brand red (default = 42) ──────────────────────────────
LL_RED = "#cc100a"  # text, 1px rules, error markers; fill on delete buttons only
LL_RED_LIGHT = "#ee8880"
LL_RED_DARK = "#8e0b07"
LL_RED_SURFACE = "#fce8e7"
LL_RED_TEXT = "#7a0906"  # Red-18: fail text on a Red-95 surface

# ── Chicago accent blue (default = 20) ────────────────────
LL_CHICAGO = "#1f2e7a"
LL_CHICAGO_LIGHT = "#8e9ad0"
LL_CHICAGO_DARK = "#1f2e7a"
LL_CHICAGO_HOVER = "#141e52"
LL_CHICAGO_SURFACE = "#e8eaf4"

# ── Hong Kong evergreen (default = 35; teal until 2027) ───
LL_HK = "#00775a"
LL_HK_LIGHT = "#91bbaa"
LL_HK_DARK = "#195947"
LL_HK_SURFACE = "#e1ede8"

# ── Tokyo berry (default = 40) ────────────────────────────
LL_TOKYO = "#b04468"
LL_TOKYO_LIGHT = "#ee91ab"
LL_TOKYO_DARK = "#6f1037"
LL_TOKYO_SURFACE = "#fee8ed"

# ── Sky blue (default = 55; added 2027) ───────────────────
LL_SKY = "#3a8fd0"
LL_SKY_LIGHT = "#89c4f8"
LL_SKY_DARK = "#024671"
LL_SKY_SURFACE = "#e4f2fe"

# ── UI roles (2027 palette) ───────────────────────────────
LL_HEADING = "#141e52"       # Chicago-10: page headings, chart titles
LL_BUTTON = "#1f6b57"        # Hong Kong-25: primary button, small labels
LL_BUTTON_HOVER = "#134838"  # Hong Kong-15
LL_FOOTER_BG = "#12231d"     # Hong Kong-5

# ── Singapore orange. RETIRED 2027: do not use ────────────
LL_SG = "#ee8a2a"
LL_SG_LIGHT = "#f6b97c"
LL_SG_DARK = "#7a3d10"
LL_SG_SURFACE = "#fdeee0"

# ── New York amber. RETIRED 2027: do not use ──────────────
LL_NY = "#f9c31f"
LL_NY_SURFACE = "#fef5d8"

# ── London greyscale ──────────────────────────────────────
LL_INK = "#0d0d0d"
LL_TEXT = "#333333"
LL_TEXT_SEC = "#595959"
LL_REFERENCE = "#666666"
LL_DISABLED = "#b3b3b3"
LL_GRIDLINE = "#d9d9d9"
LL_SEPARATOR = "#e0e0e0"
LL_SURFACE = "#f2f2f2"

# ── Dark card tokens ──────────────────────────────────────
LL_CARD_BG = "#12231d"
LL_CARD_TEXT = "#ffffff"
LL_CARD_SUBTITLE = "#d8d8d8"
LL_CARD_MUTED = "#9a9a9a"
LL_CARD_BORDER = "rgba(255,255,255,0.12)"
LL_CARD_ITEM = "#ededed"

# ── Categorical chart palette (8 slots, paired; 2027) ─────
LL_CAT_8 = [
    "#1f2e7a", "#8e9ad0",  # Chicago navy main/light
    "#00775a", "#91bbaa",  # Hong Kong green main/light
    "#3a8fd0", "#89c4f8",  # Sky blue main/light
    "#b04468", "#ee91ab",  # Tokyo berry main/light
]

# Deprecated. The 8 slots plus two greys for "Other", so older code that asks
# for a 9th or 10th series still runs. Use LL_CAT_8.
LL_CAT_10 = LL_CAT_8 + ["#595959", "#b3b3b3"]

# ── Sequential palettes (steps 5-85, darkest first) ───────
LL_SEQ = [
    "#12231d", "#134838", "#1f6b57", "#00775a",
    "#3d8a70", "#609d87", "#91bbaa", "#c1d9cf",
]

LL_SEQ_CHICAGO = [
    "#0a0f29", "#141e52", "#1f2e7a", "#3348a8",
    "#475ed1", "#6474c0", "#8e9ad0", "#c5cbe6",
]

LL_SEQ_TOKYO = [
    "#40001b", "#5e092d", "#6f1037", "#8f2b4f",
    "#b04468", "#bb4e71", "#ee91ab", "#fac3d0",
]

LL_SEQ_SKY = [
    "#012139", "#024671", "#065a8e", "#0c6ead",
    "#3a8fd0", "#63a9e4", "#89c4f8", "#bce0ff",
]

# Deprecated aliases. Singapore's ramp is now Sky; red is not a chart color.
LL_SEQ_SINGAPORE = LL_SEQ_SKY
LL_SEQ_RED = LL_SEQ_TOKYO

# ── Divergent palette (HK pos -> London neutral -> Tokyo neg)
LL_DIV_POS = ["#134838", "#00775a", "#91bbaa"]
LL_DIV_NEU = "#d9d9d9"
LL_DIV_NEG = ["#ee91ab", "#b04468", "#5e092d"]

# ── Typography ─────────────────────────────────────────────
LL_SERIF = "Source Serif 4"
LL_SANS = "Source Sans 3"

# ── Semantic status colors (for conditional formatting) ───
LL_STATUS = {
    "pass":    {"fill": LL_HK_SURFACE,      "text": "#1f6b57"},
    "warn":    {"fill": LL_TOKYO_SURFACE,   "text": "#6f1037"},
    "fail":    {"fill": LL_RED_SURFACE,     "text": LL_RED_TEXT},
    "info":    {"fill": LL_CHICAGO_SURFACE, "text": "#1f2e7a"},
    "neutral": {"fill": LL_SURFACE,         "text": LL_TEXT_SEC},
}
