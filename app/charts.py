"""Shared Economist-style chart defaults and SVG config for Plotly figures."""

from app.constants import (
    CANVAS,
    FONT_SANS,
    FONT_SERIF,
    GRIDLINE,
    INK,
    QUADRANT_LABELS,
    TEXT_SECONDARY,
)


def quadrant_corner_labels():
    """The four quadrant names, just outside the plot area's four corners.

    Owner ruling 2026-12-12: an unreadable label fails at any width, overlap
    included. The names used to sit inside the plot at the quadrants' centres
    (paper x 0.25 / 0.75, y 0.08 / 0.92): the bottom pair lay on the dashed
    median line with markers drawn through them, and on a phone they printed
    over each other. Inside the plot no spot is clear of data at every width,
    so each name now sits outside it, at its own corner:
    - "Hidden Gems" and "Stars" in the top margin, above the top-left and
      top-right corners;
    - "Question Marks" and "Wide but Dead" on the x-axis title row, under the
      bottom-left and bottom-right corners.
    Each is anchored inward, so it never runs past the chart. No marker, line
    or other label can sit under them, and every data point stays visible.
    """
    # Muted subtitle text, not DISABLED (London-70) -- these labels are
    # always visible, never a disabled UI state.
    corners = [
        ("hidden_gem", 0.0, "left", 1.0, "bottom", 4),
        ("star", 1.0, "right", 1.0, "bottom", 4),
        # Below the x tick labels, on the same row as the "ACV%" title.
        ("question_mark", 0.0, "left", 0.0, "top", -24),
        ("wide_but_dead", 1.0, "right", 0.0, "top", -24),
    ]
    return [
        dict(
            x=x, y=y, xref="paper", yref="paper",
            xanchor=xanchor, yanchor=yanchor, yshift=yshift,
            text=QUADRANT_LABELS[key], showarrow=False,
            font=dict(family=FONT_SANS, size=13, color=TEXT_SECONDARY),
        )
        for key, x, xanchor, y, yanchor, yshift in corners
    ]


def economist_layout(**overrides):
    """Return a Plotly layout dict with Lailara/Economist-style defaults."""
    defaults = dict(
        paper_bgcolor=CANVAS,
        plot_bgcolor=CANVAS,
        font=dict(family=FONT_SANS, size=12, color=TEXT_SECONDARY),
        title=dict(font=dict(family=FONT_SERIF, size=22, color=INK)),
        xaxis=dict(
            showgrid=False,
            showline=True,
            linecolor=GRIDLINE,
            tickfont=dict(family=FONT_SANS, size=12, color=TEXT_SECONDARY),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor=GRIDLINE,
            gridwidth=1,
            showline=False,
            tickfont=dict(family=FONT_SANS, size=12, color=TEXT_SECONDARY),
        ),
        margin=dict(l=60, r=20, t=60, b=40),
        hoverlabel=dict(
            bgcolor=CANVAS,
            font=dict(family=FONT_SANS, size=13, color=INK),
            bordercolor=GRIDLINE,
        ),
        dragmode=False,
        showlegend=True,
        # Bottom, horizontal, small swatches -- every figure inherits this
        # unless it explicitly overrides. Keeps legend placement consistent
        # across Quadrant, Migration, and any other chart.
        legend=dict(
            orientation="h",
            yanchor="top",
            y=-0.14,
            xanchor="left",
            x=0,
            font=dict(family=FONT_SANS, size=12, color=TEXT_SECONDARY),
            bgcolor="rgba(0,0,0,0)",
            itemsizing="constant",
        ),
    )
    defaults.update(overrides)
    return defaults


CHART_CONFIG = {
    "displayModeBar": False,
    "responsive": True,
    "toImageButtonOptions": {"format": "svg"},
}
