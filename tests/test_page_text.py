"""Page-wide text rules: no long dashes, no real retailer names, notice on top,
a period beside every dollar total."""

import ast
import json
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest

from app import db, layout as page
from app.retailer_labels import label, real_name
from app.views import at_risk, expansion, quadrant
from tests.test_narrative import _extract_text

ROOT = Path(__file__).resolve().parent.parent
LABELS = json.loads((ROOT / "reference" / "retailer_display_labels.json").read_text(encoding="utf-8"))
MASKED = [r for r in LABELS["retailers"].values() if r["name"] != r["label"]]


def _strings(path):
    """Every string literal in a module except docstrings."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = {
        id(n.body[0].value) for n in ast.walk(tree)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
        and isinstance(n.body[0], ast.Expr)
    }
    return [n for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs]


@pytest.mark.parametrize("path", [*sorted((ROOT / "app").rglob("*.py")), ROOT / "client_mode.py"],
                         ids=lambda p: p.name)
def test_no_long_dashes_in_page_text_or_exports(path):
    for node in _strings(path):
        for bad in ("—", "–", "&mdash;", "&ndash;", "&#8212;", "&#8211;"):
            assert bad not in node.value, f"{path.name}:{node.lineno} {node.value[:80]!r}"


@pytest.mark.parametrize("path", sorted((ROOT / "app").rglob("*.py")), ids=lambda p: p.name)
def test_no_real_retailer_name_in_page_text(path):
    for node in _strings(path):
        for entry in MASKED:
            assert entry["name"] not in node.value, f"{path.name}:{node.lineno}"


def test_every_retailer_gets_the_shared_label_and_maps_back():
    expected = {"National mass retailer", "Club retailer", "Natural grocer",
                "Conventional grocer", "Regional natural grocer", "Regional Group"}
    names = [r["name"] for r in LABELS["retailers"].values()]
    assert {label(n) for n in names} == expected
    assert [real_name(label(n)) for n in names] == names


def test_queries_use_real_names_while_the_page_sends_labels():
    db.clear_cache()
    with patch("app.db._execute_query", return_value=pd.DataFrame()) as q:
        f = {"retailers": ["Conventional grocer"], "start_quarter": "Q1 2025", "end_quarter": "Q4 2025"}
        db.get_scan_data_agg(f)
        db.get_distribution(f)
        db.get_quarterly_sppd(f)
    assert len(q.call_args_list) == 3
    for call in q.call_args_list:
        assert "Kroger" in call[0][1] and "Conventional grocer" not in call[0][1]


def test_synthetic_notice_is_the_first_thing_in_the_hero():
    first = page._build_hero().children[0]
    assert "Synthetic data" in _extract_text(first)


def test_list_notes_are_on_the_page():
    from app.lists import AT_RISK_COMPARES, EXPANSION_COMPARES, QUADRANT_COMPARES
    assert EXPANSION_COMPARES in _extract_text(expansion.layout())
    assert AT_RISK_COMPARES in _extract_text(at_risk.layout())
    text = _extract_text(quadrant.layout())
    assert QUADRANT_COMPARES in text
    assert "not against a healthy line" in text


# ── a period beside every dollar total ─────────────────────────────────────

def test_grid_dollar_columns_name_the_period():
    for module in (expansion, at_risk):
        for col in module.column_defs("Q1 2023 to Q4 2025"):
            if col["field"] == "current_dollars":
                assert "Q1 2023 to Q4 2025" in col["headerName"]


def test_at_risk_total_names_the_period():
    summary = {"total_at_risk_dollars": 5e6}
    text = _extract_text(at_risk._build_summary(summary, "Q3 2025"))
    assert "Q3 2025" in text


def test_quadrant_dollars_name_the_period():
    df = pd.DataFrame([{"sku": "A", "product_name": "Item", "sppd": 1.0, "acv_pct": 0.5,
                        "total_dollars": 9e6, "door_count": 20, "quadrant": "Stars"}])
    assert "Q3 2025" in quadrant._hover_text(df, "Q3 2025")[0]
    text = _extract_text(quadrant._build_quadrant_summary(df, "Q3 2025", {"A": "At-Risk: Fix or Rationalize"}))
    assert "(Q3 2025)" in text
    assert "Also on: At-Risk: Fix or Rationalize" in text


def test_every_dollar_display_in_source_carries_a_period():
    """Enumerated: each line that formats page dollars also names a period
    (or the quarter) within the same statement."""
    for path in (ROOT / "app").rglob("*.py"):
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src)
        parents = {c: p for p in ast.walk(tree) for c in ast.iter_child_nodes(p)}
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Call) and getattr(node.func, "id", "") == "fmt_dollars"):
                continue
            holder = node
            while not isinstance(holder, (ast.Dict, ast.JoinedStr, ast.stmt)):
                holder = parents[holder]
            text = ast.get_source_segment(src, holder)
            assert "period" in text or "_label" in text, f"{path.name}:{node.lineno} {text[:120]}"


# ── list membership ────────────────────────────────────────────────────────

def test_failed_trend_never_reads_as_a_clean_result():
    from app import lists
    with patch("app.views.at_risk.build_at_risk_data",
               return_value=(pd.DataFrame(), pd.DataFrame(), {"trend_missing": True})):
        assert lists.also_on({}, exclude="expansion") == ({}, lists.UNCHECKED)


def test_also_on_names_the_other_list():
    from app import lists
    risk = pd.DataFrame({"sku": ["A"], "tier_label": ["Fix or Rationalize"]})
    watch = pd.DataFrame({"sku": ["B"], "tier_label": ["Watchlist"]})
    with patch("app.views.at_risk.build_at_risk_data", return_value=(risk, watch, {})):
        marks, default = lists.also_on({}, exclude="expansion")
    assert marks == {"A": "At-Risk: Fix or Rationalize", "B": "Watchlist"} and default == ""
    with patch("app.views.expansion.build_expansion_data", return_value=(risk, {})):
        assert lists.also_on({}, exclude="at_risk") == ({"A": "Expansion"}, "")
