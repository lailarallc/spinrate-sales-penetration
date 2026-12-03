"""Tests for expansion case list view (U5)."""

from unittest.mock import patch

import pandas as pd
import pytest

from app.calculations import calculate_speed_reach_gap
from app.views.expansion import (
    MIN_DOOR_THRESHOLD,
    build_expansion_data,
    layout,
)


def _agg_scan(scan_df):
    """Aggregate raw scan fixture to match get_scan_data_agg() output."""
    if scan_df.empty:
        return pd.DataFrame(columns=["sku", "total_units", "total_dollars", "door_count"])
    return scan_df.groupby("sku").agg(
        total_units=("units_sold", "sum"),
        total_dollars=("dollars_sold", "sum"),
        door_count=("store_id", "nunique"),
    ).reset_index()


# ── Fixtures specific to expansion tests ─────────────────────────────


@pytest.fixture
def mock_db_returns(
    sample_scan_df, sample_dist_df, sample_stores_df, sample_products_df, sample_benchmarks_df
):
    """Patch db module to return conftest sample DataFrames."""
    with patch("app.db", create=True) as mock_db:
        mock_db.get_scan_data_agg.return_value = _agg_scan(sample_scan_df)
        mock_db.get_distribution.return_value = sample_dist_df.copy()
        mock_db.get_stores.return_value = sample_stores_df.copy()
        mock_db.get_global_medians.return_value = pd.DataFrame([{"median_sppd": 0.1, "median_acv": 0.9}])
        mock_db.get_products.return_value = sample_products_df.copy()
        yield mock_db


@pytest.fixture
def default_filters():
    return {"start_quarter": "Q1 2025", "end_quarter": "Q1 2025"}


# ── build_expansion_data ─────────────────────────────────────────────


class TestBuildExpansionData:
    def test_returns_hidden_gems_only(self, mock_db_returns, default_filters):
        rows_df, summary = build_expansion_data(default_filters)
        if not rows_df.empty:
            for _, row in rows_df.iterrows():
                assert row["sku"] != "CHP-PS-001", "Full-distribution SKU should not appear"

    def test_excludes_below_threshold(self, default_filters, sample_stores_df, sample_benchmarks_df, sample_products_df):
        """SKU with fewer than MIN_DOOR_THRESHOLD stores is excluded."""
        scan_df = pd.DataFrame([
            {"sku": "LOW-001", "store_id": f"STR-{i:04d}", "week_ending": "2025-01-07",
             "units_sold": 50, "dollars_sold": 250.0}
            for i in range(1, 4)  # Only 3 stores
        ])
        dist_df = pd.DataFrame([
            {"sku": "LOW-001", "store_id": f"STR-{i:04d}", "retailer_id": "RET-WALMART",
             "chain_name": "Walmart", "region": "Northeast", "state": "NY",
             "volume_tier": "A", "authorized_date": "2024-01-01",
             "deauthorized_date": None, "is_active": True, "weeks_with_sales": 10,
             "total_units": 150, "total_dollars": 750.0, "avg_weekly_units": 15.0,
             "first_scan_week": "2024-01-07", "last_scan_week": "2025-01-07"}
            for i in range(1, 4)
        ])
        products_df = pd.DataFrame([
            {"sku": "LOW-001", "product_name": "Low Door Item", "product_line": "Artisan Sauces", "wholesale_price": 5.0}
        ])

        with patch("app.db", create=True) as mock_db:
            mock_db.get_scan_data_agg.return_value = _agg_scan(scan_df)
            mock_db.get_distribution.return_value = dist_df
            mock_db.get_stores.return_value = sample_stores_df
            mock_db.get_global_medians.return_value = pd.DataFrame([{"median_sppd": 0.1, "median_acv": 0.9}])
            mock_db.get_products.return_value = products_df

            rows_df, summary = build_expansion_data(default_filters)
            if not rows_df.empty:
                assert "LOW-001" not in rows_df["sku"].values

    def test_empty_scan_data(self, default_filters):
        with patch("app.db", create=True) as mock_db:
            mock_db.get_scan_data_agg.return_value = pd.DataFrame()
            mock_db.get_distribution.return_value = pd.DataFrame()
            mock_db.get_stores.return_value = pd.DataFrame()
            mock_db.get_benchmarks.return_value = pd.DataFrame()
            mock_db.get_products.return_value = pd.DataFrame()
            rows_df, summary = build_expansion_data(default_filters)
            assert rows_df.empty
            assert summary == {}

    def test_hidden_gem_is_ranked_without_projected_dollars(self, mock_db_returns, default_filters):
        rows_df, summary = build_expansion_data(default_filters)
        assert "CHP-AS-001" in set(rows_df["sku"])
        assert not [c for c in rows_df.columns if "upside" in c]
        assert set(summary) == {"count", "items_ranked"}

    def test_gems_use_the_fixed_medians(self, mock_db_returns, default_filters):
        """Same lines as the Quadrant tab, not medians of the selection."""
        mock_db_returns.get_global_medians.return_value = pd.DataFrame(
            [{"median_sppd": 1e9, "median_acv": 0.9}]
        )
        rows_df, summary = build_expansion_data(default_filters)
        assert rows_df.empty and summary == {}


class TestSpeedReachGap:
    def test_gap_is_speed_rank_minus_reach_rank(self):
        out = calculate_speed_reach_gap(pd.DataFrame({
            "sku": list("ABCDE"),
            "sppd": [5.0, 4.0, 3.0, 2.0, 1.0],
            "acv_pct": [0.1, 0.5, 0.3, 0.2, 0.4],
        })).set_index("sku")
        assert out.loc["A", "speed_pct"] == 100 and out.loc["A", "reach_pct"] == 0
        assert out.loc["A", "gap_points"] == 100
        assert out.loc["B", "gap_points"] == 75 - 100
        assert out["gap_points"].sum() == 0

    def test_rows_sorted_by_gap(self, mock_db_returns, default_filters):
        rows_df, _ = build_expansion_data(default_filters)
        gaps = rows_df["gap_points"].tolist()
        assert gaps == sorted(gaps, reverse=True)


# ── Layout structure ─────────────────────────────────────────────────


class TestExpansionLayout:
    def test_layout_returns_div(self):
        result = layout()
        assert result is not None

    def test_layout_has_grid(self):
        result = layout()
        ids = _collect_ids(result)
        assert "expansion-grid" in ids

    def test_layout_has_detail_card_area(self):
        result = layout()
        ids = _collect_ids(result)
        assert "expansion-detail-card" in ids

    def test_layout_has_summary_area(self):
        result = layout()
        ids = _collect_ids(result)
        assert "expansion-summary" in ids

    def test_min_door_threshold_is_ten(self):
        assert MIN_DOOR_THRESHOLD == 10


# ── Helpers ──────────────────────────────────────────────────────────


def _collect_ids(component):
    """Recursively collect all component IDs from a Dash layout tree."""
    ids = set()
    if hasattr(component, "id") and component.id:
        ids.add(component.id)
    children = getattr(component, "children", None)
    if isinstance(children, list):
        for child in children:
            ids.update(_collect_ids(child))
    elif children is not None and hasattr(children, "id"):
        ids.update(_collect_ids(children))
    return ids
