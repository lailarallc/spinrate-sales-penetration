"""Demo golden + P1 regression lock — Spin Rate.

Spin Rate renders its demo from Postgres at runtime (no committed demo JSON), so
the lock is on the **engine** plus the rules the UI must never regress:

1. **Window label.** Every dollar total names the period it covers, computed from
   the selected quarters.
2. **No projected dollars.** The Expansion tab ranks; it shows no upside total.

Plus an engine golden on `calculate_expansion_upside` (upside = incremental
doors × SPPD × days × wholesale price).

If any assertion fails, STOP: a demo golden moved.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.calculations import calculate_expansion_upside, calculate_sppd, period_label

ROOT = Path(__file__).resolve().parent.parent
EXPANSION_SRC = (ROOT / "app" / "views" / "expansion.py").read_text(encoding="utf-8")


# ── window labels ───────────────────────────────────────────────────────────

def test_no_hardcoded_quarter_window_literals_in_ui():
    lowered = EXPANSION_SRC.lower()
    assert "this quarter" not in lowered
    assert "quarterly upside" not in lowered


def test_period_label_is_computed_from_selected_quarters():
    assert period_label({}) == "Q1 to Q4 2025"
    assert period_label({"start_quarter": "Q3 2025", "end_quarter": "Q3 2025"}) == "Q3 2025"
    assert period_label({"start_quarter": "Q1 2023", "end_quarter": "Q4 2025"}) == "Q1 2023 to Q4 2025"


# ── no projected dollars on the page ────────────────────────────────────────

def test_expansion_page_projects_no_dollars():
    assert "upside" not in EXPANSION_SRC.lower()
    assert "calculate_expansion_upside" not in EXPANSION_SRC


# ── engine golden ────────────────────────────────────────────────────────────

def _fixture():
    doors = {"A": 3, "B": 6, "C": 9}
    scans = [(sku, f"S{s}", 91 * 2) for sku, n in doors.items() for s in range(n)]
    scan_df = pd.DataFrame(scans, columns=["sku", "store_id", "units_sold"])
    dist = scan_df[["sku", "store_id"]].drop_duplicates()
    stores = pd.DataFrame([(f"S{s}", "B") for s in range(10)], columns=["store_id", "volume_tier"])
    products = pd.DataFrame([("A", "AS", 10.0), ("B", "AS", 10.0), ("C", "AS", 10.0)],
                            columns=["sku", "product_line", "wholesale_price"])
    bench = pd.DataFrame([("AS",)], columns=["product_line"])
    return scan_df, dist, stores, products, bench


def test_expansion_upside_engine_is_pinned():
    scan_df, dist, stores, products, bench = _fixture()
    sppd = calculate_sppd(scan_df, 91.0)
    assert set(sppd["sppd"]) == {2.0}          # 182 units / doors / 91 days = 2.0 per door-day
    up = calculate_expansion_upside(sppd, dist, stores, products, bench, days_in_period=91.0)
    a = up[up["sku"] == "A"].iloc[0]
    # (6-3) doors × 2.0 sppd × 91 days × $10 wholesale = $5,460 at median.
    assert round(a["upside_median_dollars"], 2) == 5460.00
    assert round(a["upside_leader_dollars"], 2) == 10920.00   # (9-3) × 2 × 91 × 10
    assert round(up["upside_median_dollars"].sum(), 2) == 5460.00
    assert round(up["upside_leader_dollars"].sum(), 2) == 16380.00
