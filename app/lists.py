"""What each list compares an item against, and which items sit on several lists."""

import logging

logger = logging.getLogger(__name__)

EXPANSION_COMPARES = (
    "What this list compares: each item's speed and reach against the middle of "
    "all items. It looks at the selected period only, with no trend. An item can "
    "be fast among all items and still slow for its own product line, so some "
    "items here are also on the At-Risk tab. The \"Also on\" column marks them."
)

AT_RISK_COMPARES = (
    "What these lists compare: each item's speed against the middle item in its "
    "own product line, plus the direction of its speed over the last 8 quarters. "
    "The Quadrant and Expansion tabs compare against all items instead, so an item "
    "can be here and on the Expansion list at once. The \"Also on\" column marks them."
)

QUADRANT_COMPARES = (
    "The lines sit at the middle item on each axis, so half the items always land "
    "on each side. The groups rank items against each other, not against a healthy "
    "line. The lines stay fixed at Q1 to Q4 2025 across all stores, so a filtered "
    "view can split unevenly. The At-Risk tab compares each item with its own "
    "product line instead; items on both are marked in the lists below."
)

UNCHECKED = "Could not check"


def also_on(filters, exclude):
    """Map sku -> the other lists it is on, as display text.

    exclude is the list being drawn: "expansion" or "at_risk".
    Returns (mapping, default). default is "" normally, or UNCHECKED when a
    list could not be built, so a missing mark never reads as a clean result.
    """
    from app.views.at_risk import build_at_risk_data
    from app.views.expansion import build_expansion_data

    found, default = {}, ""
    try:
        if exclude != "expansion":
            rows, _ = build_expansion_data(filters)
            for sku in (rows["sku"] if not rows.empty else []):
                found.setdefault(sku, []).append("Expansion")
        if exclude != "at_risk":
            risk, watch, summary = build_at_risk_data(filters)
            if summary.get("trend_missing"):
                default = UNCHECKED
            for frame in (risk, watch):
                if not frame.empty:
                    for sku, tier in zip(frame["sku"], frame["tier_label"]):
                        found.setdefault(sku, []).append(
                            tier if tier == "Watchlist" else f"At-Risk: {tier}"
                        )
    except Exception:
        logger.exception("Could not build list membership")
        return {}, UNCHECKED
    return {sku: ", ".join(names) for sku, names in found.items()}, default
