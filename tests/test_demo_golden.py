"""Demo golden + P1 regression lock — Spin Rate.

Spin Rate renders its demo from Postgres at runtime (no committed demo JSON), so
the lock is on the **engine** plus the rules the UI must never regress:

1. **Window label.** Every dollar total names the period it covers, computed from
   the selected quarters.
2. **No projected dollars.** The Expansion tab ranks; it shows no upside total.

Plus engine goldens on speed (units / stores / days) and the speed-vs-reach gap.
If any assertion fails, STOP: a demo golden moved.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.calculations import calculate_speed_reach_gap, calculate_sppd, period_label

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
    return scan_df


def test_speed_engine_is_pinned():
    sppd = calculate_sppd(_fixture(), 91.0)
    assert set(sppd["sppd"]) == {2.0}          # 182 units / doors / 91 days = 2.0 per door-day


def test_gap_engine_is_pinned():
    ranked = calculate_speed_reach_gap(pd.DataFrame(
        {"sku": ["A", "B", "C"], "sppd": [3.0, 2.0, 1.0], "acv_pct": [0.1, 0.2, 0.3]}))
    assert ranked["gap_points"].tolist() == [100.0, 0.0, -100.0]


def test_no_dollar_forecast_code_remains():
    for path in [*(ROOT / "app").rglob("*.py"), ROOT / "client_mode.py"]:
        assert "upside" not in path.read_text(encoding="utf-8").lower(), path.name
