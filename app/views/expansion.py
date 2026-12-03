"""Expansion cases view: hidden gems ranked by the gap between speed and reach.

Lists items that sell fast but are in few stores, ranked by how far their
speed outruns their reach. It shows no dollar projection: the scan data holds
too few items that gained stores after its early 2023 start-up, so it cannot
show whether speed would hold.
"""

import json
import logging

import pandas as pd
from dash import Input, Output, callback, html

logger = logging.getLogger(__name__)

from app.calculations import (
    DAYS_PER_WEEK,
    calculate_acv_pct,
    calculate_speed_reach_gap,
    calculate_sppd_from_agg,
    days_in_quarter_range,
    period_label,
)
from app.components import annotation_callout, dark_callout_card, data_grid, definitions_panel
from app.constants import (
    DEFAULT_END_QUARTER,
    DEFAULT_START_QUARTER,
    FONT_SANS,
    INK,
    SPEED_COMPARISON_NOTE,
    SPPD_FORMULA,
    TEXT_SECONDARY,
    fmt_dollars,
    fmt_number,
    fmt_pct,
    fmt_speed,
)
from app.lists import EXPANSION_COMPARES, also_on

# ── Configuration ─────────────────────────────────────────────────

# Minimum store count for an item to qualify for the ranking. Below this the
# speed rests on too few stores to rank (per plan R16, AE1).
MIN_DOOR_THRESHOLD = 10

NO_DOLLARS_NOTE = (
    "No dollar total is shown. Every item added stores when the data begins in "
    "early 2023, and very few did after that, so the data cannot show whether an "
    "item keeps its speed in new stores. The ranking uses only what each item "
    "already does."
)

_EXPANSION_DEFINITIONS = {
    "heading": "On this screen: expansion ranking",
    "intro": (
        "This list ranks the \"hidden gems\" (fast-selling items in few stores) by "
        "how far their speed outruns their reach. It is a ranking of where to "
        "look first, not a sales forecast."
    ),
    "items": [
        ("Faster than", "the share of the other items that sell fewer units per store per week."),
        ("Reaches more than", "the share of the other items with lower ACV%."),
        (
            "Gap",
            "\"Faster than\" minus \"Reaches more than\", in points. A large gap means "
            "the item sells well where it is stocked but is missing from many stores.",
        ),
        ("Sales $", "retail scan dollars for the period named in the column header."),
        ("Also on", "the other lists this item is on; the note above the table says why that can happen."),
    ],
}


# ── Data assembly ─────────────────────────────────────────────────


def build_expansion_data(filters):
    """Rank hidden gems by speed percentile minus reach percentile.

    Gems are picked with the same fixed medians as the Quadrant tab, so both
    tabs name the same items. Returns (rows_df, summary); both empty when no
    item qualifies.
    """
    from app import db

    scan_agg = db.get_scan_data_agg(filters)
    dist_df = db.get_distribution(filters)
    stores_df = db.get_stores()
    products_df = db.get_products()

    if scan_agg.empty or dist_df.empty or stores_df.empty:
        return pd.DataFrame(), {}

    medians = db.get_global_medians()
    if medians.empty:
        return pd.DataFrame(), {}

    days = days_in_quarter_range(
        filters.get("start_quarter") or DEFAULT_START_QUARTER,
        filters.get("end_quarter") or DEFAULT_END_QUARTER,
    )
    sppd_df = calculate_sppd_from_agg(scan_agg, days)
    acv_df = calculate_acv_pct(dist_df, stores_df)
    if sppd_df.empty or acv_df.empty:
        return pd.DataFrame(), {}

    merged = sppd_df.merge(acv_df[["sku", "acv_pct"]], on="sku", how="inner")
    if merged.empty:
        return pd.DataFrame(), {}

    ranked = calculate_speed_reach_gap(merged)
    rows = ranked[
        (ranked["sppd"] >= medians["median_sppd"].iloc[0])
        & (ranked["acv_pct"] < medians["median_acv"].iloc[0])
        & (ranked["door_count"] >= MIN_DOOR_THRESHOLD)
    ].copy()
    if rows.empty:
        return pd.DataFrame(), {}

    rows = rows.merge(products_df[["sku", "product_name", "product_line"]], on="sku", how="left")
    rows = rows.merge(
        scan_agg[["sku", "total_dollars"]].rename(columns={"total_dollars": "current_dollars"}),
        on="sku", how="left",
    )
    rows["current_dollars"] = rows["current_dollars"].fillna(0)
    rows["product_name"] = rows["product_name"].fillna(rows["sku"])
    rows["speed_per_week"] = rows["sppd"] * DAYS_PER_WEEK
    # Ties on the gap go to the faster item.
    rows = rows.sort_values(["gap_points", "sppd"], ascending=False)

    return rows, {"count": len(rows), "items_ranked": len(ranked)}


# ── AG Grid column definitions ────────────────────────────────────


def column_defs(period):
    """Grid columns; the dollar column names the period it covers."""
    return [
        {"field": "sku", "headerName": "SKU", "width": 110, "pinned": "left"},
        {
            "field": "product_name",
            "headerName": "Item Name",
            "minWidth": 170,
            "flex": 1,
            "tooltipField": "product_name",
            "cellStyle": {"textOverflow": "ellipsis", "overflow": "hidden", "whiteSpace": "nowrap"},
        },
        {
            "field": "gap_points",
            "headerName": "Gap (points)",
            "headerTooltip": "Faster than, minus Reaches more than",
            "width": 110,
            "valueFormatter": {"function": "d3.format('+.0f')(params.value)"},
            "cellStyle": {"fontWeight": "bold"},
        },
        {
            "field": "speed_pct",
            "headerName": "Faster than",
            "headerTooltip": "Share of the other items that sell fewer units per store per week",
            "width": 105,
            "valueFormatter": {"function": "d3.format('.0f')(params.value) + '%'"},
        },
        {
            "field": "reach_pct",
            "headerName": "Reaches more than",
            "headerTooltip": "Share of the other items with lower ACV%",
            "width": 145,
            "valueFormatter": {"function": "d3.format('.0f')(params.value) + '%'"},
        },
        {
            "field": "speed_per_week",
            "headerName": "Units / store / week",
            "headerTooltip": "Units per store per week over the selected period",
            "width": 135,
            "minWidth": 105,
            "valueFormatter": {"function": "d3.format('.1f')(params.value)"},
        },
        {"field": "door_count", "headerName": "Stores", "width": 80},
        {
            "field": "current_dollars",
            "headerName": f"Sales $, {period}",
            "headerTooltip": f"Retail scan dollars, {period}",
            "width": 165,
            "minWidth": 125,
            "valueFormatter": {"function": "d3.format('$,.0f')(params.value)"},
        },
        {
            "field": "also_on",
            "headerName": "Also on",
            "headerTooltip": "Other lists this item is on",
            "tooltipField": "also_on",
            "width": 190,
            "minWidth": 180,
        },
    ]


# ── Layout ────────────────────────────────────────────────────────


def layout():
    """Return the expansion cases view layout."""
    return html.Div(
        [
            html.Div(id="expansion-summary"),
            html.Div(id="expansion-annotation"),
            html.P(EXPANSION_COMPARES, className="formula-note"),
            data_grid(
                "expansion-grid",
                column_defs(period_label()),
                aria_label="Expansion cases: hidden gems ranked by the gap between speed and reach",
            ),
            html.Div(id="expansion-detail-card"),
            html.P(NO_DOLLARS_NOTE, className="formula-note"),
            html.P(SPPD_FORMULA, className="formula-note"),
            html.P(SPEED_COMPARISON_NOTE, className="formula-note"),
            definitions_panel(extra_section=_EXPANSION_DEFINITIONS),
        ],
    )


# ── Callbacks ─────────────────────────────────────────────────────

_GRID_COLUMNS = [
    "sku", "product_name", "product_line", "gap_points", "speed_pct", "reach_pct",
    "speed_per_week", "sppd", "acv_pct", "door_count", "current_dollars", "also_on", "period",
]


def register_callbacks():
    """Register all expansion view callbacks."""

    @callback(
        Output("expansion-grid", "rowData"),
        Output("expansion-grid", "columnDefs"),
        Output("expansion-summary", "children"),
        Output("expansion-annotation", "children"),
        Input("filter-state", "data"),
    )
    def _update_expansion_view(filter_json):
        """Recompute the expansion ranking when filters change."""
        filters = json.loads(filter_json) if filter_json else {}
        period = period_label(filters)
        cols = column_defs(period)

        try:
            rows_df, summary = build_expansion_data(filters)
        except Exception:
            logger.exception("Expansion view callback failed")
            return [], cols, _empty_message("Could not load expansion data."), []

        if rows_df.empty:
            return (
                [],
                cols,
                _empty_message(
                    "No hidden gems meet the minimum of "
                    f"{MIN_DOOR_THRESHOLD} stores for the current filters. Items in fewer "
                    "stores still appear on the Quadrant chart."
                ),
                [],
            )

        marks, default = also_on(filters, exclude="expansion")
        rows_df["also_on"] = [marks.get(sku, default) for sku in rows_df["sku"]]
        rows_df["period"] = period
        row_data = rows_df[_GRID_COLUMNS].to_dict("records")

        summary_children = html.Div(
            [
                html.Span(
                    fmt_number(summary["count"]),
                    className="ll-benchmark-value",
                    style={"color": INK},
                ),
                html.Span(
                    " hidden gems, ranked by the gap between speed and reach",
                    style={
                        "fontFamily": FONT_SANS,
                        "fontSize": "17px",
                        "color": TEXT_SECONDARY,
                        "marginLeft": "8px",
                    },
                ),
            ],
            style={"padding": "24px 0 8px"},
        )

        top = row_data[0]
        annotation = annotation_callout(
            f"Widest gap: {top['product_name']}. It sells faster than "
            f"{top['speed_pct']:.0f}% of the other items and has wider reach (ACV%) than "
            f"{top['reach_pct']:.0f}% of them ({period}, {fmt_number(summary['items_ranked'])} "
            "items ranked)."
        )
        return row_data, cols, summary_children, annotation

    @callback(
        Output("expansion-detail-card", "children"),
        Input("expansion-grid", "selectedRows"),
        prevent_initial_call=True,
    )
    def _show_detail_card(selected_rows):
        """Show an inline detail card for the selected row."""
        if not selected_rows:
            return []
        row = selected_rows[0]
        return dark_callout_card(
            title=row["product_name"],
            subtitle=f"{row['product_line']}, {row['sku']}",
            rows=[
                {"label": "Gap", "value": f"{row['gap_points']:+.0f} points"},
                {"label": "Units per store per week", "value": fmt_speed(row["sppd"])},
                {"label": "Faster than", "value": f"{row['speed_pct']:.0f}% of other items"},
                {"label": "ACV%", "value": fmt_pct(row["acv_pct"])},
                {"label": "Reaches more than", "value": f"{row['reach_pct']:.0f}% of other items"},
                {"label": "Stores", "value": fmt_number(row["door_count"])},
                {
                    "label": f"Retail scan sales, {row['period']}",
                    "value": fmt_dollars(row["current_dollars"]),
                },
                {"label": "Also on", "value": row["also_on"] or "No other list"},
            ],
        )


def _empty_message(text):
    """Render an empty-state message."""
    return html.Div(
        html.P(
            text,
            style={
                "fontFamily": FONT_SANS,
                "fontSize": "17px",
                "color": TEXT_SECONDARY,
                "padding": "24px 0",
            },
        ),
    )
