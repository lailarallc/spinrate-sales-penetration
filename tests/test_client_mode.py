"""Client-mode + POS-intake tests for Spin Rate (checklist §6).

Skipped unless the shared ``lailara_engagement`` lib is installed. Fixtures are
generated on the fly — no client identifiers, no committed data. The fixture is
13 weeks (days=91); the item in the fewest stores sells fastest, so the gap
ranking has one known order.
"""
from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest

pytest.importorskip("lailara_engagement")

import client_mode  # noqa: E402

AS_OF = pd.Timestamp("2025-12-27")                 # Saturday
WEEKS = [AS_OF - timedelta(weeks=(12 - i)) for i in range(13)]   # 13 weeks -> days=91
EARLY = WEEKS[0] - timedelta(weeks=4)
DOORS = {"CHP-AS-001": 3, "CHP-AS-002": 6, "CHP-AS-003": 9}
UNITS = {"CHP-AS-001": 21, "CHP-AS-002": 14, "CHP-AS-003": 7}   # per store per week


def _world():
    stores, auth, scans, seen = [], [], [], set()
    for sku, n in DOORS.items():
        for s in range(n):
            sid = f"S{s}"
            if sid not in seen:
                stores.append((sid, "RET-KRG", "Kroger", "Midwest", "OH", "B"))
                seen.add(sid)
            auth.append((sku, sid, EARLY.strftime("%Y-%m-%d"), ""))
            for w in WEEKS:
                scans.append((sid, sku, w.strftime("%Y-%m-%d"), UNITS[sku], UNITS[sku] * 5.0))
    products = pd.DataFrame([(s, "AS") for s in DOORS],
                            columns=["sku", "product_line"])
    return (pd.DataFrame(stores, columns=["store_id", "retailer_id", "chain_name", "region", "state", "volume_tier"]),
            pd.DataFrame(auth, columns=["sku", "store_id", "authorized_date", "deauthorized_date"]),
            pd.DataFrame(scans, columns=["store_id", "sku", "week_ending", "units_sold", "dollars_sold"]),
            products)


def _write_all(d: Path):
    stores, auth, scans, products = _world()
    sp, ap, stp, pp = d / "scans.csv", d / "auth.csv", d / "stores.csv", d / "products.csv"
    scans.to_csv(sp, index=False); auth.to_csv(ap, index=False)
    stores.to_csv(stp, index=False); products.to_csv(pp, index=False)
    return sp, ap, stp, pp


def _cfg(d: Path, *, columns=None):
    import yaml
    p = d / "engagement.demo.yml"
    p.write_text(yaml.safe_dump({
        "client": {"name": "Cinderhaven Provisions (demo)"}, "engagement": {"id": "T-1"},
        "as_of_date": "2025-12-27", "demo": True,
        "basis": {"week_convention": "week_ending_saturday", "scan_basis": "retail_scan"},
        "columns": columns or {}}), encoding="utf-8")
    return p


def _args(scans=None, auth=None, stores=None, products=None):
    return SimpleNamespace(scans=scans, auth=auth, stores=stores, products=products)


def _run(tmp_path):
    paths = [str(p) for p in (tmp_path / "scans.csv", tmp_path / "auth.csv",
                              tmp_path / "stores.csv", tmp_path / "products.csv")]
    return client_mode.run(str(_cfg(tmp_path)), str(tmp_path / "out"), _args(*paths))


def test_clean_run_ranks_by_speed_reach_gap(tmp_path):
    _write_all(tmp_path)
    res = _run(tmp_path)
    assert res["status"] == "ok" and res["items_ranked"] == 3 and res["not_ranked"] == []
    table = pd.read_csv(res["exceptions_csv"])
    assert table["sku"].tolist() == ["CHP-AS-001", "CHP-AS-002", "CHP-AS-003"]
    assert table["gap_points"].tolist() == [100.0, 0.0, -100.0]
    assert table["speed_per_week"].tolist() == pytest.approx([21.0, 14.0, 7.0])
    assert table["group"].iloc[0] == "Hidden Gems"
    assert table["current_dollars"].iloc[0] == 3 * 13 * 21 * 5.0


def test_deliverable_forecasts_no_dollars_and_dates_its_sales(tmp_path):
    _write_all(tmp_path)
    res = _run(tmp_path)
    page = Path(res["report"]).read_text(encoding="utf-8")
    csv = Path(res["exceptions_csv"]).read_text(encoding="utf-8")
    for text in (page, csv):
        assert "upside" not in text.lower() and "wholesale" not in text.lower()
        assert "—" not in text and "–" not in text
    period = f"{WEEKS[0].strftime('%b %d, %Y')} to {AS_OF.strftime('%b %d, %Y')}"
    assert f"Sales $ (retail scan), {period}" in page and period in csv
    assert "No dollar forecast is shown" in page and "DRAFT" in page


def test_ended_authorization_does_not_count_as_reach(tmp_path):
    _, ap, _, _ = _write_all(tmp_path)
    auth = pd.read_csv(ap, dtype=str)
    ended = (auth["sku"] == "CHP-AS-003") & (auth["store_id"] != "S0")
    auth.loc[ended, "deauthorized_date"] = "2025-12-01"
    auth.to_csv(ap, index=False)
    table = pd.read_csv(_run(tmp_path)["exceptions_csv"]).set_index("sku")
    assert table.loc["CHP-AS-003", "acv_pct"] == pytest.approx(1 / 9)


def test_item_with_no_live_authorization_is_named_not_ranked(tmp_path):
    _, ap, _, _ = _write_all(tmp_path)
    auth = pd.read_csv(ap, dtype=str)
    auth[auth["sku"] != "CHP-AS-001"].to_csv(ap, index=False)
    res = _run(tmp_path)
    assert res["not_ranked"] == ["CHP-AS-001"] and res["items_ranked"] == 2
    assert "Not ranked: CHP-AS-001" in Path(res["report"]).read_text(encoding="utf-8")


def test_window_label_tracks_scan_span_not_a_hardcode(tmp_path):
    """The rendered Window label must be the ACTUAL scan-week span (and week
    count) and move with the data. The suite asserted dollars and the
    basis words, never the window text — a hardcoded span matching the demo
    would pass, the failure mode behind trade-spend's 'trailing 52 weeks'.

    Both halves: assert each distinct span's full window substring is present,
    AND assert the other span's substring (a stand-in for a hardcode) is absent."""
    sp, ap, stp, pp = _write_all(tmp_path)
    cfg = _cfg(tmp_path)
    first_a = min(WEEKS)
    early_b = first_a - timedelta(weeks=20)          # still a Saturday, on-grid
    win_a = f"scan weeks {first_a.strftime('%b %d, %Y')} to {AS_OF.strftime('%b %d, %Y')} (13 weeks)"
    win_b = f"scan weeks {early_b.strftime('%b %d, %Y')} to {AS_OF.strftime('%b %d, %Y')} (14 weeks)"

    res_a = client_mode.run(str(cfg), str(tmp_path / "out_a"), _args(str(sp), str(ap), str(stp), str(pp)))
    html_a = Path(res_a["report"]).read_text(encoding="utf-8")
    assert win_a in html_a and win_b not in html_a

    # Span B: one earlier scan week for an existing pair -> span + count move.
    scans_b = pd.read_csv(sp)
    scans_b = pd.concat([scans_b, pd.DataFrame(
        [("S0", "CHP-AS-001", early_b.strftime("%Y-%m-%d"), 14, 70.0)], columns=scans_b.columns)],
        ignore_index=True)
    scans_b.to_csv(sp, index=False)
    res_b = client_mode.run(str(cfg), str(tmp_path / "out_b"), _args(str(sp), str(ap), str(stp), str(pp)))
    html_b = Path(res_b["report"]).read_text(encoding="utf-8")
    assert win_b in html_b and win_a not in html_b   # not fixed to span A

    for html in (html_a, html_b):
        low = html.lower()
        assert "trailing 52" not in low and "52-week" not in low and "52 weeks" not in low
        assert "365d" not in low


def test_missing_product_line_blocks(tmp_path):
    sp, ap, stp, pp = _write_all(tmp_path)
    pd.read_csv(pp).drop(columns=["product_line"]).to_csv(pp, index=False)
    cfg = _cfg(tmp_path)
    res = client_mode.run(str(cfg), str(tmp_path / "out"), _args(str(sp), str(ap), str(stp), str(pp)))
    assert res["status"] == "blocked" and res["blocked_files"] == ["products"]


def test_off_convention_week_blocks(tmp_path):
    sp, ap, stp, pp = _write_all(tmp_path)
    df = pd.read_csv(sp); df.loc[0, "week_ending"] = "2025-12-29"  # Monday
    df.to_csv(sp, index=False)
    cfg = _cfg(tmp_path)
    res = client_mode.run(str(cfg), str(tmp_path / "out"), _args(str(sp), str(ap), str(stp), str(pp)))
    assert res["status"] == "blocked"


def test_missing_scan_basis_declaration_errors(tmp_path):
    import yaml
    sp, ap, stp, pp = _write_all(tmp_path)
    cfg = tmp_path / "engagement.demo.yml"
    cfg.write_text(yaml.safe_dump({
        "client": {"name": "Cinderhaven Provisions (demo)"}, "engagement": {"id": "T-1"},
        "as_of_date": "2025-12-27", "demo": True,
        "basis": {"week_convention": "week_ending_saturday"}, "columns": {}}), encoding="utf-8")
    with pytest.raises(Exception):
        client_mode.run(str(cfg), str(tmp_path / "out"), _args(str(sp), str(ap), str(stp), str(pp)))
