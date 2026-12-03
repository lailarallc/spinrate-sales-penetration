"""Client-mode CLI for Spin Rate.

Ranks a client's items by the gap between how fast they sell and how many
stores they reach, on the client's own POS data via the shared
``lailara_engagement`` POS-intake layer plus a small products file.

It projects no dollars. Scan data cannot show whether an item keeps its speed in
stores it is not in, so the report ranks only what the data already shows and
prints past sales beside each item with the period they cover.

Required inputs: weekly **scans** (units + dollars), the **authorization** log
(active distribution), the **store** dimension, and a **products** file (sku,
product_line). A missing required column blocks with a branded Data Readiness
Report; a clean run writes a draft-watermarked, provenance-footed **Speed vs
Reach** deliverable (HTML) + the ranked table (CSV) to ``client-output/`` only.

Usage:
    python client_mode.py --config engagement.yml [--out client-output] [--final]
"""

from __future__ import annotations

import argparse
import html
from pathlib import Path

import pandas as pd

from app.calculations import (
    DAYS_PER_WEEK,
    calculate_acv_pct,
    calculate_speed_reach_gap,
    calculate_sppd,
    classify_quadrant,
)
from app.constants import QUADRANT_LABELS
from lailara_engagement import (
    ColumnSpec,
    PreflightSpec,
    build_provenance,
    load_config,
    pos,
    read_table,
    run_preflight,
    validation_status_label,
    write_report,
)
from lailara_engagement import palette as P
from lailara_engagement.provenance import Provenance

TOOL = "spinrate"
TOOL_VERSION = "1.0"


def _products_spec() -> PreflightSpec:
    return PreflightSpec(tool=TOOL, version=TOOL_VERSION, columns=[
        ColumnSpec(name="sku", dtype="identifier", required=True, spec_ref="INPUT-SPEC §Products"),
        ColumnSpec(name="product_line", dtype="string", required=True, spec_ref="INPUT-SPEC §Products"),
    ])


def _resolve_inputs(config, args):
    ci = config.raw.get("inputs") or {}
    return {
        "scans": args.scans or ci.get("scans"),
        "authorizations": args.auth or ci.get("authorizations") or ci.get("auth"),
        "stores": args.stores or ci.get("stores"),
        "products": args.products or ci.get("products"),
    }


def _fmt_dollars(v):
    return "n/a" if v is None else f"${v:,.0f}"


def _deliverable_html(config, table, window_label, sales_label,
                      limitations, provenance: Provenance, *, draft: bool) -> str:
    esc = html.escape
    draft_class = " ll-draft" if draft else ""
    rows = "".join(
        f"<tr><td>{esc(str(r['sku']))}</td><td>{esc(str(r['product_line']))}</td>"
        f"<td class=num>{r['gap_points']:+.0f}</td>"
        f"<td class=num>{r['speed_pct']:.0f}%</td>"
        f"<td class=num>{r['reach_pct']:.0f}%</td>"
        f"<td class=num>{r['speed_per_week']:.1f}</td>"
        f"<td class=num>{int(r['stores_selling'])}</td>"
        f"<td class=num>{_fmt_dollars(r['current_dollars'])}</td>"
        f"<td>{esc(str(r['group']))}</td></tr>"
        for _, r in table.iterrows()
    )
    gems = int((table["group"] == QUADRANT_LABELS["hidden_gem"]).sum())
    lim_html = "".join(f"<li>{esc(x)}</li>" for x in limitations)
    return f"""<!doctype html><html lang=en><head><meta charset=utf-8>
<meta name=viewport content="width=device-width, initial-scale=1">
<title>Speed vs Reach: {esc(config.client_name)}</title>
<style>{_css(draft)}</style></head>
<body class="{draft_class.strip()}"><main class=ll-page>
<header class=ll-header>
  <div class=ll-eyebrow>Lailara LLC · Spin Rate</div>
  <h1 class=ll-title>Speed vs Reach</h1>
  <div class=ll-client>
    <div><span class=ll-k>Client</span> {esc(config.client_name)}</div>
    <div><span class=ll-k>Engagement</span> {esc(config.engagement_id)}</div>
    <div><span class=ll-k>As of</span> {esc(config.as_of_date.isoformat())}</div>
    <div><span class=ll-k>Prepared by</span> {esc(config.prepared_by)}</div>
  </div>
</header>
<section class=ll-banner>
  <div class=ll-score>{gems} of {len(table)} items are Hidden Gems: at or above the middle item on speed, below it on reach</div>
  <div class=ll-basis>No dollar forecast is shown. This data cannot show whether an item
       keeps its speed in new stores.<br>Window: {esc(window_label)}</div>
</section>
<section class=ll-section>
  <h2 class=ll-h2>Items ranked by the gap between speed and reach</h2>
  <div class=ll-scroll><table class=ll-table><thead><tr><th>SKU</th><th>Product line</th>
  <th>Gap (points)</th><th>Faster than</th><th>Reaches more than</th>
  <th>Units / store / week</th><th>Stores selling</th><th>{esc(sales_label)}</th>
  <th>Group</th></tr></thead><tbody>{rows}</tbody></table></div>
  <p class=ll-note>Gap = share of other items this one outsells per store, minus the share
  it out-reaches (ACV%). The groups rank items against each other, not against a healthy line.
  Full ranked table exported to the accompanying CSV.</p>
</section>
<section class=ll-section>
  <h2 class=ll-h2>Data limitations</h2>
  <ul class=ll-limitations>{lim_html}</ul>
</section>
{provenance.to_html()}
</main></body></html>"""


def _css(draft: bool) -> str:
    draft_css = (
        ".ll-draft::before{content:'DRAFT';position:fixed;top:50%;left:50%;"
        "transform:translate(-50%,-50%) rotate(-32deg);font-family:var(--s);"
        "font-size:22vw;font-weight:700;color:rgba(204,16,10,.06);z-index:0;"
        "pointer-events:none;white-space:nowrap}" if draft else ""
    )
    return f"""
:root{{--s:{P.LL_SERIF};--f:{P.LL_SANS}}}
*{{box-sizing:border-box}}
body{{margin:0;background:{P.LL_CANVAS};color:{P.LL_TEXT};font-family:var(--f);line-height:1.6}}
.ll-page{{position:relative;z-index:1;max-width:{P.LL_MAX_WIDTH};margin:0 auto;padding:48px 24px}}
.ll-header{{border-bottom:1px solid {P.LL_GRIDLINE};padding-bottom:24px;margin-bottom:24px}}
.ll-eyebrow{{font-size:12px;letter-spacing:.04em;text-transform:uppercase;color:{P.LL_RED};font-weight:600}}
.ll-title{{font-family:var(--s);font-weight:700;color:{P.LL_INK};font-size:34px;margin:8px 0 16px}}
.ll-client{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px 24px;font-size:14px}}
.ll-k{{display:block;color:{P.LL_TEXT_SEC};font-size:11px;text-transform:uppercase;letter-spacing:.04em}}
.ll-banner{{border-radius:2px;padding:16px 20px;margin-bottom:32px;background:{P.LL_HK_SURFACE};color:{P.LL_HK_DARK}}}
.ll-score{{font-family:var(--s);font-weight:700;font-size:22px}}
.ll-basis{{font-size:12px;color:{P.LL_TEXT_SEC};margin-top:8px}}
.ll-section{{margin:0 0 32px}}
.ll-h2{{font-family:var(--s);font-weight:700;color:{P.LL_INK};font-size:22px;
margin:0 0 12px;padding-bottom:6px;border-bottom:1px solid {P.LL_GRIDLINE}}}
.ll-note{{font-size:13px;color:{P.LL_TEXT_SEC};margin-top:8px}}
.ll-scroll{{overflow-x:auto}}
.ll-table{{width:100%;border-collapse:collapse;font-size:14px}}
.ll-table th{{text-align:left;background:{P.LL_CHICAGO};color:#fff;padding:8px 12px}}
.ll-table td{{padding:8px 12px;border-bottom:1px solid {P.LL_GRIDLINE}}}
.ll-limitations{{margin:0;padding-left:20px}}.ll-limitations li{{margin-bottom:6px}}
.num{{text-align:right;font-variant-numeric:tabular-nums}}
.ll-provenance{{margin-top:40px;background:{P.LL_CARD_BG};color:{P.LL_CARD_TEXT};
padding:20px 24px;border-radius:2px;font-size:13px}}
.ll-prov-title{{font-family:var(--s);font-weight:700;font-size:16px;margin-bottom:8px}}
.ll-provenance div{{margin-bottom:4px;color:{P.LL_CARD_SUBTITLE}}}
.ll-provenance strong{{color:{P.LL_CARD_TEXT}}}
.ll-prov-inputs{{width:100%;border-collapse:collapse;margin-top:8px}}
.ll-prov-inputs th{{text-align:left;border-bottom:1px solid rgba(255,255,255,.12);padding:4px 8px;color:{P.LL_CARD_MUTED}}}
.ll-prov-inputs td{{padding:4px 8px;border-bottom:1px solid rgba(255,255,255,.08);color:{P.LL_CARD_SUBTITLE}}}
.ll-prov-brand{{margin-top:12px;font-family:var(--s);color:{P.LL_CARD_MUTED}}}
{draft_css}
@media print{{body{{background:#fff}}}}
"""


def run(config_path: str, out_dir: str, args, *, final: bool = False) -> dict:
    config = load_config(config_path)
    inputs = _resolve_inputs(config, args)
    week_conv_name, _wd = pos.resolve_week_convention(config)
    scan_basis = pos.resolve_scan_basis(config)          # what dollars_sold is measured in
    basis_word = pos.scan_basis_label(scan_basis)

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    required = {
        "scans": pos.scan_spec(tool=TOOL, version=TOOL_VERSION, week_convention=week_conv_name),
        "authorizations": pos.authorization_spec(tool=TOOL, version=TOOL_VERSION),
        "stores": pos.store_spec(tool=TOOL, version=TOOL_VERSION),
        "products": _products_spec(),
    }
    missing = [k for k, v in inputs.items() if k in required and not v]
    if missing:
        raise SystemExit(f"missing required input(s): {', '.join(missing)}.")

    reads, reports, frames = {}, {}, {}
    for key, spec in required.items():
        read = read_table(inputs[key])
        report, frame = pos.intake(read, spec, config) if key != "products" else \
            (run_preflight(read, spec, config), None)
        reads[key], reports[key] = read, report
        frames[key] = frame if frame is not None else (
            pos.to_frame(read, report, spec) if report.passed else None)

    reports["scans"].disclosures.extend(pos.declared_disclosures(week_conv_name, scan_basis))

    blocked = {k: r for k, r in reports.items() if not r.passed}
    provenance = build_provenance(
        tool=TOOL, tool_version=TOOL_VERSION, inputs=[reads[k] for k in required], config=config,
        validation_status=validation_status_label("failed" if blocked else "clean",
                                                   sum(r.n_warnings for r in reports.values())),
        extra={"Week convention": week_conv_name,
               "Sales basis": f"{basis_word} dollars",
               "Dollar forecast": "none"},
    )
    if blocked:
        written = {}
        for key, report in blocked.items():
            paths = write_report(report, config, str(out), provenance=provenance, draft=not final,
                                 basename=f"data-readiness-{key}",
                                 title=f"Spin Rate Data Readiness Report: {key}")
            written[key] = paths["html"]
        return {"status": "blocked", "blocked_files": list(blocked), "readiness_reports": written}

    scans, auth, stores, products = (frames["scans"], frames["authorizations"],
                                     frames["stores"], frames["products"])
    as_of = pd.Timestamp(config.as_of_date)
    win = scans[scans["week_ending"] <= as_of]
    if win.empty:
        raise SystemExit(f"as_of_date {config.as_of_date} precedes every scan week.")
    n_weeks = win["week_ending"].nunique()
    days = n_weeks * 7.0

    sppd = calculate_sppd(win[win["units_sold"] > 0], days)
    # Reach counts only authorizations live on the as-of date.
    starts = pd.to_datetime(auth["authorized_date"])
    ends = (pd.to_datetime(auth["deauthorized_date"]) if "deauthorized_date" in auth
            else pd.Series(pd.NaT, index=auth.index))
    live = auth[(starts <= as_of) & (ends.isna() | (ends > as_of))]
    acv = calculate_acv_pct(live[["sku", "store_id"]].drop_duplicates(), stores)

    # Inner join: with no live authorization, reach is unknown, not zero.
    ranked = sppd.merge(acv[["sku", "acv_pct"]], on="sku")
    unranked = sorted(set(sppd["sku"]) - set(ranked["sku"]))
    if ranked.empty:
        raise SystemExit("no item has both sales and a live authorization; nothing to rank.")
    table = calculate_speed_reach_gap(ranked)
    med_speed, med_reach = table["sppd"].median(), table["acv_pct"].median()
    table["group"] = [classify_quadrant(s, a, med_speed, med_reach)
                      for s, a in zip(table["sppd"], table["acv_pct"])]
    table["speed_per_week"] = table["sppd"] * DAYS_PER_WEEK
    cur = win.groupby("sku", as_index=False)["dollars_sold"].sum().rename(
        columns={"dollars_sold": "current_dollars"})
    table = table.merge(cur, on="sku", how="left").merge(
        products[["sku", "product_line"]].drop_duplicates("sku"), on="sku", how="left")
    table["product_line"] = table["product_line"].fillna("not in products file")
    table = table.rename(columns={"door_count": "stores_selling"}).sort_values(
        ["gap_points", "current_dollars"], ascending=False).reset_index(drop=True)
    first, last = win["week_ending"].min(), win["week_ending"].max()
    window_label = (f"scan weeks {first.strftime('%b %d, %Y')} to {last.strftime('%b %d, %Y')} "
                    f"({n_weeks} weeks) · as of {as_of.strftime('%b %d, %Y')}")

    period = f"{first.strftime('%b %d, %Y')} to {last.strftime('%b %d, %Y')}"
    sales_label = f"Sales $ ({basis_word}), {period}"
    table["period"] = period

    limitations = []
    if unranked:
        limitations.append(
            f"Not ranked: {', '.join(unranked)}. These sold in the window but have no live "
            "authorization on the as-of date, so their reach is unknown.")
    for key, report in reports.items():
        for f in report.findings:
            if f.severity == "warning":
                limitations.append(f"[{key}] {f.message}")
    if not limitations:
        limitations.append("No warnings: all inputs passed preflight cleanly.")

    csv_path = out / "speed-vs-reach.csv"
    table[["sku", "product_line", "gap_points", "speed_pct", "reach_pct", "speed_per_week",
           "stores_selling", "acv_pct", "current_dollars", "period", "group"]].to_csv(csv_path, index=False)
    html_path = out / "speed-vs-reach.html"
    html_path.write_text(_deliverable_html(config, table, window_label, sales_label,
                                            limitations, provenance, draft=not final), encoding="utf-8")
    return {"status": "ok", "items_ranked": len(table), "not_ranked": unranked,
            "report": str(html_path), "exceptions_csv": str(csv_path),
            "n_warnings": sum(r.n_warnings for r in reports.values())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="spinrate client mode")
    ap.add_argument("--config", required=True)
    ap.add_argument("--scans"); ap.add_argument("--auth"); ap.add_argument("--stores")
    ap.add_argument("--products"); ap.add_argument("--out", default="client-output")
    ap.add_argument("--final", action="store_true")
    args = ap.parse_args(argv)
    result = run(args.config, args.out, args, final=args.final)
    if result["status"] == "blocked":
        print("BLOCKED: data not ready. Readiness report(s):")
        for key, path in result["readiness_reports"].items():
            print(f"  {key}: {path}")
        return 3
    print(f"{result['items_ranked']} items ranked by speed vs reach"
          + (f" · {len(result['not_ranked'])} not ranked" if result["not_ranked"] else "")
          + (f" · {result['n_warnings']} warning(s)" if result["n_warnings"] else ""))
    print(f"report -> {result['report']}\ncsv    -> {result['exceptions_csv']}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
