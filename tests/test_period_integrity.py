"""Units must be divided by the days of the period they were sold in.

The bug: the default view summed three years of units and divided by one year
of days, so every speed read about three times too high. These tests run the
app's real SQL against a three-year fixture in SQLite. One store sells exactly
7 units of each item every week, so the right answer is 1.0 per day (7 per
week) for every period. Any mismatched divisor gives a different number.
"""

import ast
import sqlite3
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from app import db
from app.calculations import (
    PeriodMismatchError,
    calculate_sppd_from_agg,
    calculate_velocity_trend,
    days_in_quarter_range,
)
from app.filters import QUARTER_OPTIONS
from app.layout import _find_protagonists
from app.views.at_risk import build_at_risk_data
from app.views.expansion import build_expansion_data
from app.views.migration import _compute_period_metrics

QUARTERS = [o["value"] for o in QUARTER_OPTIONS]
RANGES = [(a, b) for i, a in enumerate(QUARTERS) for b in QUARTERS[i:]]
SKUS = [f"SKU-{i}" for i in range(6)]
APP = Path(__file__).resolve().parent.parent / "app"


def _filters(start, end, **extra):
    return {"retailers": [], "region": None, "start_quarter": start, "end_quarter": end, **extra}


@pytest.fixture
def three_years():
    """Patch the query layer with SQLite holding the real scan window."""
    con = sqlite3.connect(":memory:")
    con.execute("create table fct_scan_data (sku, store_id, week_ending, units_sold, dollars_sold)")
    con.execute("create table dim_stores (store_id, retailer, region, state, volume_tier)")
    con.execute("create table dim_products (sku, product_name, product_line, wholesale_price)")
    con.execute(
        "create table fct_distribution (sku, store_id, retailer_id, chain_name, region, state, "
        "volume_tier, authorized_date, deauthorized_date, is_active, weeks_with_sales, total_units, "
        "total_dollars, avg_weekly_units, first_scan_week, last_scan_week)"
    )
    con.execute("create table mart_quarterly_sppd (sku, year, quarter, total_units, carrying_stores, sppd)")
    # A trap: the all-history mart the old code divided by one year of days.
    con.execute("create table mart_sku_scan_totals (sku, total_units, total_dollars, door_count)")

    weeks = [d.strftime("%Y-%m-%d") for d in pd.date_range("2023-01-07", "2025-12-27", freq="W-SAT")]
    con.execute("insert into dim_stores values ('S1','Kroger','West','CA','B'), ('S2','Kroger','West','CA','B')")
    for sku in SKUS:
        con.execute("insert into dim_products values (?,?,?,5.0)", (sku, sku, "Line"))
        con.execute("insert into mart_sku_scan_totals values (?,?,?,1)", (sku, 7 * len(weeks), 35.0 * len(weeks)))
        con.execute(
            "insert into fct_distribution values (?,'S1','R','Kroger','West','CA','B','2022-01-01',"
            "null,true,1,1,1,1,'2023-01-07','2025-12-27')", (sku,)
        )
        con.executemany(
            "insert into fct_scan_data values (?,?,?,7,35.0)", [(sku, "S1", w) for w in weeks]
        )
        for q in QUARTERS:
            con.execute("insert into mart_quarterly_sppd values (?,?,?,91,1,1.0)",
                        (sku, int(q.split()[1]), int(q[1])))

    def run(sql, params=None):
        sql = sql.replace("::float", "").replace("::int", "").replace("%s", "?")
        return pd.read_sql_query(sql, con, params=params or None)

    db.clear_cache()
    with patch("app.db._execute_query", side_effect=run):
        yield
    db.clear_cache()
    con.close()


# ── every period, every caller ─────────────────────────────────────────────

@pytest.mark.parametrize("start,end", RANGES)
def test_speed_is_right_for_every_period(three_years, start, end):
    agg = db.get_scan_data_agg(_filters(start, end))
    sppd = calculate_sppd_from_agg(agg, days_in_quarter_range(start, end))
    assert sppd["sppd"].tolist() == pytest.approx([1.0] * len(SKUS))


@pytest.mark.parametrize("filters", [
    None, {}, {"start_quarter": None, "end_quarter": None}, {"retailers": ["Conventional grocer"]},
    {"region": "West"},
])
def test_default_period_without_dates(three_years, filters):
    agg = db.get_scan_data_agg(filters)
    sppd = calculate_sppd_from_agg(agg, days_in_quarter_range("Q1 2025", "Q4 2025"))
    assert sppd["sppd"].tolist() == pytest.approx([1.0] * len(SKUS))
    assert agg["total_dollars"].tolist() == pytest.approx([35.0 * 52] * len(SKUS))


def test_fixed_medians_use_one_matching_period(three_years):
    assert db.get_global_medians()["median_sppd"].iloc[0] == pytest.approx(1.0)
    assert db.get_category_median_sppd()["category_median_sppd"].tolist() == pytest.approx([1.0])


@pytest.mark.parametrize("start,end", [("Q1 2025", "Q4 2025"), ("Q1 2023", "Q1 2023"),
                                       ("Q3 2023", "Q3 2023"), ("Q1 2023", "Q4 2025")])
def test_every_view_gets_the_right_speed(three_years, start, end):
    f = _filters(start, end)
    agg, dist = db.get_scan_data_agg(f), db.get_distribution(f)
    stores, products = db.get_stores(), db.get_products()

    with patch("app.views.expansion.MIN_DOOR_THRESHOLD", 1), patch(
        "app.db.get_global_medians",
        return_value=pd.DataFrame([{"median_sppd": 0.0, "median_acv": 2.0}]),
    ):
        rows, _ = build_expansion_data(f)
    assert rows["speed_per_week"].tolist() == pytest.approx([7.0] * len(SKUS))

    found = _find_protagonists(agg, dist, stores, products, f, prev_q_agg=agg.iloc[:0], end_q_agg=agg.iloc[:0])
    assert found["star"]["sppd"] == pytest.approx(1.0)

    risk, watch, summary = build_at_risk_data(f)   # steady sales: nothing at risk
    assert risk.empty and watch.empty and not summary.get("trend_missing")

    if start == end:
        metrics = _compute_period_metrics(agg, dist, stores, products, start)
        assert metrics["sppd"].tolist() == pytest.approx([1.0] * len(SKUS))


@pytest.mark.parametrize("quarter", QUARTERS)
def test_quarterly_paths_divide_by_that_quarter(quarter):
    q, y = quarter.split()
    period = pd.Period(f"{y}{q}", freq="Q")
    weeks = pd.date_range(period.start_time, period.end_time, freq="W-SAT")
    scan = pd.DataFrame([{"sku": "A", "store_id": "S1", "week_ending": w, "units_sold": 7} for w in weeks])
    trend = calculate_velocity_trend(scan, pd.DataFrame())
    assert trend["mean_sppd"].iloc[0] == pytest.approx(1.0)

    row = pd.DataFrame([{"sku": "A", "yr": int(y), "qtr": int(q[1]),
                         "total_units": 7.0 * len(weeks), "door_count": 1.0}])
    with patch("app.db._execute_query", return_value=row):
        assert db._quarterly_sppd_from_scan([], [])["sppd"].iloc[0] == pytest.approx(1.0)


# ── the guard itself ───────────────────────────────────────────────────────

def test_three_years_of_units_over_one_year_of_days_is_refused(three_years):
    agg = db.get_scan_data_agg(_filters("Q1 2023", "Q4 2025"))
    with pytest.raises(PeriodMismatchError):
        calculate_sppd_from_agg(agg, 364)


def test_one_year_of_units_over_three_years_of_days_is_refused(three_years):
    agg = db.get_scan_data_agg(_filters("Q1 2025", "Q4 2025"))
    with pytest.raises(PeriodMismatchError):
        calculate_sppd_from_agg(agg, 1092)


def test_scan_weeks_outside_the_window_are_refused_even_if_the_label_matches(three_years):
    """If the query drops its date limit, the label alone must not save it."""
    agg = db.get_scan_data_agg(_filters("Q1 2023", "Q4 2025"))
    agg["period_days"] = 364
    with pytest.raises(PeriodMismatchError):
        calculate_sppd_from_agg(agg, 364)


# ── nothing bypasses the guard ─────────────────────────────────────────────

def test_app_never_reads_the_all_history_mart_or_hardcodes_days():
    """Enumerated over every app module: no query on the three-year totals, and
    no division by a literal day count."""
    for path in APP.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docs = {
            id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr)
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs:
                assert "mart_sku_scan_totals" not in node.value, f"{path.name}:{node.lineno}"
            if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div) and isinstance(node.right, ast.Constant):
                assert node.right.value not in (7, 84, 91, 98, 182, 273, 364, 365, 1092), (
                    f"{path.name}:{node.lineno} divides by a fixed day count"
                )
