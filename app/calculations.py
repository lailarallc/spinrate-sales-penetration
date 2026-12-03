"""Pure calculation functions for Spin Rate metrics.

Every function takes DataFrames (or scalars) and returns DataFrames or
scalars.  No database access -- all data is passed in by the caller.
Follows doormath's pattern: DataFrame in, scalar/DataFrame out.
"""

import numpy as np
import pandas as pd

from app.constants import DEFAULT_END_QUARTER, DEFAULT_START_QUARTER, QUADRANT_LABELS

# Speed is calculated per day and shown per week.
DAYS_PER_WEEK = 7


class PeriodMismatchError(ValueError):
    """Units from one period were about to be divided by another period's days."""


def classify_quadrant(sppd, acv_pct, median_sppd, median_acv):
    """Assign quadrant label based on position relative to medians."""
    if sppd >= median_sppd and acv_pct >= median_acv:
        return QUADRANT_LABELS["star"]
    elif sppd >= median_sppd and acv_pct < median_acv:
        return QUADRANT_LABELS["hidden_gem"]
    elif sppd < median_sppd and acv_pct >= median_acv:
        return QUADRANT_LABELS["wide_but_dead"]
    else:
        return QUADRANT_LABELS["question_mark"]


# Volume tier weights used for ACV% calculation.
VOLUME_TIER_WEIGHTS = {"A": 3, "B": 2, "C": 1}

# Velocity trend thresholds (slope of quarterly SPPD as fraction of mean).
# Rising: slope > +5% of mean; Declining: slope < -5% of mean; else Flat.
_TREND_THRESHOLD = 0.05


# ── SPPD ────────────────────────────────────────────────────────────

def calculate_sppd(scan_df, days_in_period):
    """Calculate Sales Per Point of Distribution (SPPD) per SKU.

    SPPD = Total Units / Carrying Stores / Days in Period

    Parameters
    ----------
    scan_df : DataFrame
        Must contain columns: sku, store_id, units_sold.
        Should be pre-filtered to the desired date range.
    days_in_period : int
        Number of days in the analysis period (e.g. 91 for one quarter).

    Returns
    -------
    DataFrame with columns: sku, total_units, door_count, sppd.
    """
    if scan_df.empty or days_in_period <= 0:
        return pd.DataFrame(columns=["sku", "total_units", "door_count", "sppd"])

    agg = scan_df.groupby("sku").agg(
        total_units=("units_sold", "sum"),
        door_count=("store_id", "nunique"),
    ).reset_index()

    # Exclude SKUs with 0 doors (shouldn't happen but defensive).
    agg = agg[agg["door_count"] > 0].copy()
    agg["sppd"] = agg["total_units"] / agg["door_count"] / days_in_period

    return agg


def _check_period(agg_df, days_in_period):
    """Refuse to divide units by a day count from a different period.

    db.get_scan_data_agg() reports what it actually summed: period_days (the
    window it queried) and first_week / last_week (the scan weeks found).
    The window must equal the divisor, and the weeks found can never span
    more days than the divisor. This is the guard for the bug where three
    years of units were divided by one year of days.
    """
    if "period_days" in agg_df.columns:
        periods = set(agg_df["period_days"])
        if periods != {days_in_period}:
            raise PeriodMismatchError(
                f"units cover {sorted(periods)} days but the divisor is {days_in_period}"
            )
    if {"first_week", "last_week"} <= set(agg_df.columns):
        first = pd.to_datetime(agg_df["first_week"]).min()
        last = pd.to_datetime(agg_df["last_week"]).max()
        span = (last - first).days + DAYS_PER_WEEK
        if span > days_in_period:
            raise PeriodMismatchError(
                f"scan weeks span {span} days but the divisor is {days_in_period}"
            )


def calculate_sppd_from_agg(agg_df, days_in_period):
    """Calculate SPPD from pre-aggregated scan data (SQL GROUP BY).

    Raises PeriodMismatchError when the aggregate says it covers a different
    period than days_in_period (see _check_period).

    Parameters
    ----------
    agg_df : DataFrame
        Must contain columns: sku, total_units, door_count.
    days_in_period : int
        Number of days in the analysis period.

    Returns
    -------
    DataFrame with columns: sku, total_units, door_count, sppd.
    """
    if agg_df.empty or days_in_period <= 0:
        return pd.DataFrame(columns=["sku", "total_units", "door_count", "sppd"])

    _check_period(agg_df, days_in_period)

    result = agg_df[agg_df["door_count"] > 0].copy()
    result["sppd"] = result["total_units"] / result["door_count"] / days_in_period

    return result[["sku", "total_units", "door_count", "sppd"]]


# ── ACV% ────────────────────────────────────────────────────────────

def calculate_acv_pct(dist_df, stores_df):
    """Calculate weighted ACV% per SKU.

    ACV% = sum(carrying store weights) / sum(all addressable store weights)
    Weights: volume tier A=3, B=2, C=1.

    A carrying store that isn't in the store dimension (stores_df) is
    dropped from the numerator rather than defaulted to weight=1 -- it
    isn't part of the addressable universe that makes up the denominator
    either, so counting it would let the numerator exceed the denominator.
    acv_pct is additionally clipped to 1.0 as a defense-in-depth guard.

    Parameters
    ----------
    dist_df : DataFrame
        Active distribution rows.  Must contain: sku, store_id.
    stores_df : DataFrame
        Full store dimension.  Must contain: store_id, volume_tier.

    Returns
    -------
    DataFrame with columns: sku, carrying_weight, total_weight, acv_pct.
    acv_pct is always in [0, 1].
    """
    if dist_df.empty or stores_df.empty:
        return pd.DataFrame(columns=["sku", "carrying_weight", "total_weight", "acv_pct"])

    stores = stores_df[["store_id", "volume_tier"]].copy()
    stores["weight"] = stores["volume_tier"].map(VOLUME_TIER_WEIGHTS).fillna(1)
    total_weight = stores["weight"].sum()

    if total_weight == 0:
        return pd.DataFrame(columns=["sku", "carrying_weight", "total_weight", "acv_pct"])

    # Inner join: a carrying store absent from the store dimension isn't
    # part of the addressable universe, so it can't contribute to the
    # numerator either.
    carrying = dist_df[["sku", "store_id"]].drop_duplicates().merge(
        stores[["store_id", "weight"]], on="store_id", how="inner"
    )

    per_sku = carrying.groupby("sku")["weight"].sum().reset_index()
    per_sku.columns = ["sku", "carrying_weight"]
    per_sku["total_weight"] = total_weight
    per_sku["acv_pct"] = (per_sku["carrying_weight"] / total_weight).clip(upper=1.0)

    return per_sku


# ── Indexed SPPD ────────────────────────────────────────────────────

def calculate_category_median_sppd(full_sppd_df, products_df):
    """Category median SPPD per product line, from the FULL dataset.

    This must be computed over the entire, unfiltered dataset (not the
    user's current retailer/region/date selection) so the benchmark is a
    fixed point of comparison -- a SKU's indexed value doesn't shift
    depending on what else happens to be in the filtered view, and a lone
    SKU in a filtered selection doesn't trivially index to 1.0.

    Parameters
    ----------
    full_sppd_df : DataFrame
        SPPD computed over the full, unfiltered dataset. Must contain:
        sku, sppd.
    products_df : DataFrame
        SKU -> product_line mapping. Must contain: sku, product_line.

    Returns
    -------
    DataFrame with columns: product_line, category_median_sppd.
    """
    if full_sppd_df.empty or products_df.empty:
        return pd.DataFrame(columns=["product_line", "category_median_sppd"])

    merged = full_sppd_df[["sku", "sppd"]].merge(
        products_df[["sku", "product_line"]], on="sku", how="left"
    )
    medians = merged.groupby("product_line")["sppd"].median().reset_index()
    medians.columns = ["product_line", "category_median_sppd"]
    return medians


def calculate_indexed_sppd(sppd_df, category_median_df, products_df):
    """Calculate indexed SPPD: item SPPD / category median SPPD.

    category_median_df must come from calculate_category_median_sppd()
    over the FULL, unfiltered dataset -- not derived from sppd_df itself.
    Otherwise the "benchmark" is just the current filter selection's own
    median, which moves every time the filter changes and always sits a
    lone SKU at exactly 1.0.

    Parameters
    ----------
    sppd_df : DataFrame
        SPPD for the current (possibly filtered) selection. Output of
        calculate_sppd() / calculate_sppd_from_agg(). Must contain: sku,
        sppd.
    category_median_df : DataFrame
        Output of calculate_category_median_sppd(). Must contain:
        product_line, category_median_sppd.
    products_df : DataFrame
        SKU -> product_line mapping. Must contain: sku, product_line.

    Returns
    -------
    DataFrame with columns: sku, product_line, sppd, category_median_sppd,
    indexed_sppd. A SKU whose product line has no benchmark gets NaN
    indexed_sppd (excluded from at-risk flagging) rather than a default.
    """
    if sppd_df.empty or products_df.empty:
        return pd.DataFrame(
            columns=["sku", "product_line", "sppd", "category_median_sppd", "indexed_sppd"]
        )

    merged = sppd_df[["sku", "sppd"]].merge(
        products_df[["sku", "product_line"]], on="sku", how="left"
    )
    result = merged.merge(category_median_df, on="product_line", how="left")

    # NaN when no benchmark exists for the product line, or the benchmark
    # is non-positive -- never silently defaults to a quadrant/tier.
    result["indexed_sppd"] = np.where(
        result["category_median_sppd"] > 0,
        result["sppd"] / result["category_median_sppd"],
        np.nan,
    )

    return result[["sku", "product_line", "sppd", "category_median_sppd", "indexed_sppd"]]


# ── Global medians (fixed quadrant dividing lines) ─────────────────

def calculate_global_medians(full_sppd_df, full_acv_df):
    """Fixed SPPD/ACV% medians for the quadrant dividing lines.

    Same rationale as calculate_category_median_sppd: must be computed over
    the full, unfiltered dataset so the dividing lines are a fixed point of
    reference. Otherwise a SKU's quadrant reshuffles every time a retailer/
    region/date filter changes, even though nothing about the SKU itself
    changed. Tradeoff: a filtered-down weak selection can legitimately land
    entirely in one quadrant -- that's intended with a fixed benchmark.

    Parameters
    ----------
    full_sppd_df : DataFrame
        SPPD computed over the full, unfiltered dataset. Must contain: sku, sppd.
    full_acv_df : DataFrame
        ACV% computed over the full, unfiltered dataset. Must contain: sku, acv_pct.

    Returns
    -------
    DataFrame with exactly one row and columns: median_sppd, median_acv.
    Empty (no rows) if either input is empty.
    """
    if full_sppd_df.empty or full_acv_df.empty:
        return pd.DataFrame(columns=["median_sppd", "median_acv"])

    return pd.DataFrame([{
        "median_sppd": full_sppd_df["sppd"].median(),
        "median_acv": full_acv_df["acv_pct"].median(),
    }])


# ── Velocity trend ──────────────────────────────────────────────────

def calculate_velocity_trend(scan_df, products_df, n_quarters=4):
    """Classify each SKU's velocity direction over trailing quarters.

    Fits a simple OLS slope to quarterly SPPD values.  Direction is
    determined by the slope relative to the mean:
        slope / mean > +5%  -> 'rising'
        slope / mean < -5%  -> 'declining'
        else                -> 'flat'

    Parameters
    ----------
    scan_df : DataFrame
        Must contain: sku, store_id, week_ending, units_sold.
    products_df : DataFrame
        Must contain: sku, product_line.
    n_quarters : int
        Number of trailing quarters to evaluate (default 4).

    Returns
    -------
    DataFrame with columns: sku, trend, slope, mean_sppd, quarters_with_data.
    """
    if scan_df.empty:
        return pd.DataFrame(
            columns=["sku", "trend", "slope", "mean_sppd", "quarters_with_data"]
        )

    df = scan_df.copy()

    # Assign quarter labels.
    df["week_ending"] = pd.to_datetime(df["week_ending"])
    df["quarter"] = df["week_ending"].dt.to_period("Q").astype(str)

    # Keep only the most recent n_quarters.
    all_quarters = sorted(df["quarter"].unique())
    recent_quarters = all_quarters[-n_quarters:] if len(all_quarters) > n_quarters else all_quarters

    df = df[df["quarter"].isin(recent_quarters)]

    # Compute SPPD per SKU per quarter.
    quarterly = df.groupby(["sku", "quarter"]).agg(
        total_units=("units_sold", "sum"),
        door_count=("store_id", "nunique"),
    ).reset_index()

    days = quarterly["quarter"].map(
        lambda q: days_in_quarter_range(f"{q[4:]} {q[:4]}", f"{q[4:]} {q[:4]}")
    )
    quarterly["sppd"] = quarterly["total_units"] / quarterly["door_count"] / days

    # Map quarters to numeric indices for slope calculation.
    quarter_order = {q: i for i, q in enumerate(recent_quarters)}
    quarterly["q_idx"] = quarterly["quarter"].map(quarter_order)

    results = []
    for sku, group in quarterly.groupby("sku"):
        if len(group) < 2:
            results.append({
                "sku": sku,
                "trend": "flat",
                "slope": 0.0,
                "mean_sppd": group["sppd"].mean(),
                "quarters_with_data": len(group),
            })
            continue

        x = group["q_idx"].values.astype(float)
        y = group["sppd"].values.astype(float)
        mean_sppd = y.mean()

        # Simple OLS slope: slope = cov(x,y) / var(x).
        slope = np.polyfit(x, y, 1)[0]

        if mean_sppd > 0:
            relative_slope = slope / mean_sppd
        else:
            relative_slope = 0.0

        if relative_slope > _TREND_THRESHOLD:
            trend = "rising"
        elif relative_slope < -_TREND_THRESHOLD:
            trend = "declining"
        else:
            trend = "flat"

        results.append({
            "sku": sku,
            "trend": trend,
            "slope": float(slope),
            "mean_sppd": float(mean_sppd),
            "quarters_with_data": len(group),
        })

    return pd.DataFrame(results)


def calculate_velocity_trend_from_quarterly(quarterly_sppd_df, n_quarters=8):
    """Classify velocity direction from pre-aggregated quarterly SPPD.

    Same logic as calculate_velocity_trend but skips the raw scan
    aggregation step — takes output from db.get_quarterly_sppd() instead
    of raw scan data. This avoids loading millions of raw rows.

    Parameters
    ----------
    quarterly_sppd_df : DataFrame
        Must contain: sku, quarter, sppd.
        Quarter format: '2025Q3' (sortable string).
    n_quarters : int
        Number of trailing quarters to evaluate (default 8).

    Returns
    -------
    DataFrame with columns: sku, trend, slope, mean_sppd, quarters_with_data.
    """
    if quarterly_sppd_df.empty:
        return pd.DataFrame(
            columns=["sku", "trend", "slope", "mean_sppd", "quarters_with_data"]
        )

    all_quarters = sorted(quarterly_sppd_df["quarter"].unique())
    recent_quarters = all_quarters[-n_quarters:] if len(all_quarters) > n_quarters else all_quarters

    df = quarterly_sppd_df[quarterly_sppd_df["quarter"].isin(recent_quarters)].copy()

    quarter_order = {q: i for i, q in enumerate(recent_quarters)}
    df["q_idx"] = df["quarter"].map(quarter_order)

    results = []
    for sku, group in df.groupby("sku"):
        if len(group) < 2:
            results.append({
                "sku": sku,
                "trend": "flat",
                "slope": 0.0,
                "mean_sppd": float(group["sppd"].mean()),
                "quarters_with_data": len(group),
            })
            continue

        x = group["q_idx"].values.astype(float)
        y = group["sppd"].values.astype(float)
        mean_sppd = float(y.mean())

        slope = float(np.polyfit(x, y, 1)[0])

        if mean_sppd > 0:
            relative_slope = slope / mean_sppd
        else:
            relative_slope = 0.0

        if relative_slope > _TREND_THRESHOLD:
            trend = "rising"
        elif relative_slope < -_TREND_THRESHOLD:
            trend = "declining"
        else:
            trend = "flat"

        results.append({
            "sku": sku,
            "trend": trend,
            "slope": slope,
            "mean_sppd": mean_sppd,
            "quarters_with_data": len(group),
        })

    return pd.DataFrame(results)


# ── At-risk scoring ─────────────────────────────────────────────────

def calculate_at_risk_score(indexed_sppd_df, trend_df):
    """Assign at-risk tier based on indexed SPPD and velocity trend.

    Tiering logic:
        act_now              - indexed_sppd < 1.0 AND trend == 'declining'
        fix_or_rationalize   - indexed_sppd < 1.0 AND trend == 'flat'
        watchlist            - indexed_sppd >= 1.0 AND trend == 'declining'
        (no tier)            - indexed_sppd >= 1.0 AND trend != 'declining'

    Parameters
    ----------
    indexed_sppd_df : DataFrame
        Must contain: sku, indexed_sppd.
    trend_df : DataFrame
        Must contain: sku, trend.

    Returns
    -------
    DataFrame with columns: sku, indexed_sppd, trend, at_risk_tier.
    Only includes SKUs that received a tier (excludes healthy items).
    """
    if indexed_sppd_df.empty or trend_df.empty:
        return pd.DataFrame(columns=["sku", "indexed_sppd", "trend", "at_risk_tier"])

    merged = indexed_sppd_df[["sku", "indexed_sppd"]].merge(
        trend_df[["sku", "trend"]], on="sku", how="inner"
    )

    conditions = [
        (merged["indexed_sppd"] < 1.0) & (merged["trend"] == "declining"),
        (merged["indexed_sppd"] < 1.0) & (merged["trend"] == "flat"),
        (merged["indexed_sppd"] >= 1.0) & (merged["trend"] == "declining"),
    ]
    choices = ["act_now", "fix_or_rationalize", "watchlist"]

    merged["at_risk_tier"] = np.select(conditions, choices, default="")

    # Only return rows with a tier assignment.
    result = merged[merged["at_risk_tier"] != ""].copy()
    return result[["sku", "indexed_sppd", "trend", "at_risk_tier"]]


# ── Expansion gap (speed rank minus reach rank) ─────────────────────

def calculate_speed_reach_gap(merged_df):
    """Rank items by how far their speed outruns their reach.

    speed_pct = share of the other items this one outsells per store.
    reach_pct = share of the other items this one out-reaches on ACV%.
    gap_points = speed_pct - reach_pct, in percentile points.

    No assumption about what happens to speed when stores are added, and no
    dollar projection: it only ranks what the scan data already shows.

    Parameters
    ----------
    merged_df : DataFrame
        One row per item, every item in view. Must contain: sku, sppd, acv_pct.

    Returns
    -------
    Copy of merged_df with speed_pct, reach_pct and gap_points (0-100 scale).
    """
    out = merged_df.copy()
    others = max(len(out) - 1, 1)
    out["speed_pct"] = (out["sppd"].rank(method="min") - 1) / others * 100
    out["reach_pct"] = (out["acv_pct"].rank(method="min") - 1) / others * 100
    out["gap_points"] = out["speed_pct"] - out["reach_pct"]
    return out


# ── Expansion upside (client mode only) ────────────────────────────────────────────────

def calculate_expansion_upside(sppd_df, dist_df, stores_df, products_df, benchmarks_df,
                               days_in_period=91.0):
    """Project dollarized upside at three distribution benchmarks.

    For each SKU, projects incremental revenue if ACV% were raised to:
        1. Category median ACV%
        2. 75th percentile ACV% (computed from peer SKUs)
        3. Category leader ACV% (max among peers)

    Incremental units = (target_doors - current_doors) * current_sppd * days_in_period
    Incremental dollars = incremental_units * wholesale_price

    Parameters
    ----------
    sppd_df : DataFrame
        Output of calculate_sppd().  Must contain: sku, door_count, sppd.
    dist_df : DataFrame
        Active distribution.  Must contain: sku, store_id.
    stores_df : DataFrame
        Store dimension.  Must contain: store_id, volume_tier.
    products_df : DataFrame
        Must contain: sku, product_line, wholesale_price.
    benchmarks_df : DataFrame
        Must contain: product_line.

    Returns
    -------
    DataFrame with columns: sku, product_line, current_doors, current_sppd,
    median_doors, p75_doors, leader_doors,
    upside_median_dollars, upside_p75_dollars, upside_leader_dollars.
    """
    if sppd_df.empty or dist_df.empty or stores_df.empty:
        return pd.DataFrame(columns=[
            "sku", "product_line", "current_doors", "current_sppd",
            "median_doors", "p75_doors", "leader_doors",
            "upside_median_dollars", "upside_p75_dollars", "upside_leader_dollars",
        ])

    total_stores = stores_df["store_id"].nunique()

    # Current door count per SKU.
    sku_doors = dist_df.groupby("sku")["store_id"].nunique().reset_index()
    sku_doors.columns = ["sku", "current_doors"]

    # Merge with product line info.
    base = sppd_df[["sku", "sppd"]].rename(columns={"sppd": "current_sppd"}).merge(
        sku_doors, on="sku", how="left"
    ).merge(
        products_df[["sku", "product_line", "wholesale_price"]], on="sku", how="left"
    )
    base["current_doors"] = base["current_doors"].fillna(0)

    # Compute door-count percentiles per product line from actual data.
    pl_stats = base.groupby("product_line")["current_doors"].agg(
        median_doors="median",
        p75_doors=lambda x: np.percentile(x, 75) if len(x) > 0 else 0,
        leader_doors="max",
    ).reset_index()

    result = base.merge(pl_stats, on="product_line", how="left")

    # Ensure target doors are at least current doors (no negative upside).
    for col in ["median_doors", "p75_doors", "leader_doors"]:
        result[col] = result[[col, "current_doors"]].max(axis=1)

    for target, label in [("median_doors", "median"), ("p75_doors", "p75"), ("leader_doors", "leader")]:
        incremental_doors = result[target] - result["current_doors"]
        incremental_units = incremental_doors * result["current_sppd"] * days_in_period
        result[f"upside_{label}_dollars"] = incremental_units * result["wholesale_price"].fillna(0)

    return result[[
        "sku", "product_line", "current_doors", "current_sppd",
        "median_doors", "p75_doors", "leader_doors",
        "upside_median_dollars", "upside_p75_dollars", "upside_leader_dollars",
    ]]


# ── Utility: days in period for quarter ranges ──────────────────────

def _parse_quarter(quarter):
    """Return (year, quarter number) for "Q<1-4> <year>", or raise ValueError."""
    q, year = quarter.split()
    num = int(q[1:])
    if q[0] != "Q" or not 1 <= num <= 4:
        raise ValueError(f"not a quarter: {quarter}")
    return int(year), num


def quarter_bounds(start_quarter, end_quarter):
    """First and last calendar day of an inclusive quarter range."""
    sy, sq = _parse_quarter(start_quarter)
    ey, eq = _parse_quarter(end_quarter)
    start = pd.Timestamp(year=sy, month=(sq - 1) * 3 + 1, day=1)
    end = pd.Timestamp(year=ey, month=eq * 3, day=1) + pd.offsets.MonthEnd(0)
    return start, end


def days_in_quarter_range(start_quarter, end_quarter):
    """Days of sales in an inclusive quarter range.

    The data is weekly and each week is filed under the Saturday it ends on,
    so a range holds seven days for every Saturday inside it. Most quarters
    have 13 (91 days), but not all: Q1 2023 has 12 and Q3 2023 has 14. A flat
    91 would divide those by the wrong number of days.

    Falls back to 91 (one quarter) for any input that isn't a valid
    "Q<1-4> <year>" string, and for a range that ends before it starts.
    """
    try:
        start, end = quarter_bounds(start_quarter, end_quarter)
    except (ValueError, IndexError, AttributeError):
        return 91
    saturdays = len(pd.date_range(start, end, freq="W-SAT"))
    return saturdays * DAYS_PER_WEEK or 91


def period_label(filters=None):
    """Plain-words period for a dollar total, e.g. "Q1 to Q4 2025"."""
    filters = filters or {}
    start_q = filters.get("start_quarter") or DEFAULT_START_QUARTER
    end_q = filters.get("end_quarter") or DEFAULT_END_QUARTER
    if start_q == end_q:
        return start_q
    if start_q.split()[1] == end_q.split()[1]:
        return f"{start_q.split()[0]} to {end_q}"
    return f"{start_q} to {end_q}"
