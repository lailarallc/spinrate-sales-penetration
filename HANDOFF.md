# Handoff — Spinrate Sales Penetration

## 2026-12-18 11:48

**What changed:** The thin Migration tab waits for U10 of the data rebuild; the README says the ~$25M is wholesale, a year.

**Why:** Owner rulings, 2026-12-18. Patching 2025 store drops into today's seed would move signed figures twice.

**State:** Docs only. Needs-you items 2 and 3 of 2026-12-16 are closed. Item 1 (gate the deploy on tests) is still open.

**Next:** Re-check the Migration tab when the rebuild ships.

---
## 2026-12-16 (/improve batch)

**Branch:** `claude/improve-2026-12-16`, worktree `C:\Users\mssha\projects\published\spinrate-sales-penetration-improve-2026-12-16`. Local commits only; not pushed, not merged, not deployed. Merging to main deploys to Fly, so it needs Shawn's "merge it".

**Did:** Migration arrow overlay keeps every mover's Period-2 dot past the 10-arrow cap. `_execute_query` flushes dead pooled connections and retries (fixes the blank load after a dropped DB connection). New `tests.yml` runs the full suite in CI. PLAN's stale "fix is not written" block closed.

**State:** 366 tests pass locally (361 baseline + 5 new). Golden 6, client-mode 8, drift gate clean.

**Needs you:**
1. Gate `fly-deploy.yml` on the test suite (recommend: yes, add `needs:` on a test job).
2. Migration default window shows almost no movement (no 2025 deauthorizations). Recommend extending deauths into 2025 in the seed (canon change protocol).
3. README "~$25M" brand wording (still open from 2026-12-03).
4. Shared checkout `published/spinrate-sales-penetration` is on `main`, 10 commits behind origin; local branches `client-mode-2026-08`, `u19-bootstrap` left alone.

**Next:** Owner review of the branch; then `/ce:compound`; next /improve 2027-03-16.

## 2026-12-03 13:26

**Started from:** A brief listing wrong speeds, unbelievable Expansion dollars, lists that seemed to contradict each other, and missing notices.

**Did:** Fixed speed (three years of units had been divided by one year of days). Replaced Expansion dollars with a speed versus reach ranking, on the page and in client mode. Explained the lists and the quadrant lines on the page. Swapped in standard retailer labels, a synthetic notice and period labels. Removed long dashes from the page and README. Corrected two false notes about store changes (Expansion, Migration). Commits: `b648a53`, `083b964`, `49248c9`, `d3db1eb`.

**State:** Live at `d3db1eb`. 359 tests pass. The live headline numbers and list rows matched the report. All four tabs were checked at 1440 and 375 wide. No canon or database change.

**Next:**
1. SKU tool, its own repo: read how it computes speed. Its olive oil 17.5 against our 17.1 looks like skipped weeks with no sales record. That was worked backward from its number; its code has not been read.
2. Decide on the README "~$25M" brand wording (left alone).
3. Older problems left alone: blank load after a dropped DB connection, cold start, phone filter bar alignment and stacked tabs.
4. PLAN.md still lists the Migration distribution window as unfixed. It was fixed 2026-07-28 and no xfail markers remain.
5. `/improve` review is due 2026-12-22. `/ce:compound` is still open.

## 2026-07-02 23:00 (session 13 cont'd — design-system compliance, item 1 of 5)

**Started from:** Prior wrap point (`faba6db`) — deployed and healthy, only `/ce:compound` outstanding. New 5-part design-system compliance task opened (categorical palette, London-70 corner labels, governance import + drift guard, definitions UI, hero-card spec check).

**Did:** Worked item 1 (categorical palette: stop using `TEAL_SEQUENTIAL` for 5 non-ranked product-line categories). Verified vendored `packages/lailara-palette/` is byte-identical (formatting aside) to the source-of-truth package. Hit a concurrent-session git race on `app/constants.py` (matches the documented lesson below) — flagged it and paused rather than keep committing into a shared index. The other session made a deliberate final call: hand-picked 5 hues (Chicago-20/70, HK-20/70, SG-20) excluding Tokyo/Red entirely, rather than the spec's literal `LL_CAT_10[:5]` slot order (`e659a5c`).

**State:** `app/constants.py`/`app/views/quadrant.py` reflect the hand-picked no-Red/no-Tokyo palette as final. 181 tests passing, working tree clean. `main` pushed to `origin/main` (`e659a5c`). Deployed and healthy. Items 2–5 of the design-system task not started.

**Next:** Item 2 — swap `DISABLED`/London-70 to a non-disabled muted token for ~8 always-visible quadrant-corner-label call sites (`quadrant.py`/`migration.py`). Item 3 — drift-guard test + CSS import still needed. Item 4 — **blocked**: task referenced "the Metrics + Quadrants text exactly as written above" but that text was never actually included in the message; get it before building the definitions UI. Item 5 — hero-card vs. spec check not started.


**Started from:** Prior wrap point (`faba6db`) — all audit findings resolved, 181 tests passing, deployed and healthy.

**Did:** Fixed a real bug in the shared `data_grid()` component: `columnSize="autoSize"` measured against the empty initial `rowData` and collapsed every column to one character — switched to `responsiveSizeToFit`, which re-fits on actual data load (`4f1535a`). Simplified `.grid-wide` CSS back to normal content-column width. Added deliberate legend entry spacing to the Migration Arrow Overlay (`07cde85`). Removed a column-level default sort on At-Risk's `velocity_gap` that was silently overriding the intentional tier-priority row order, burying the most urgent rows (`50c13b7`). Updated tests to match each fix rather than reverting. Ran lock-check → pytest → commit → deploy → verify-health each round; pushed after each.

**State:** `main` pushed, matches `origin/main` (`50c13b7`). 181 tests passing. spinrate.lailarallc.com live and healthy.

**Next:** Only remaining PLAN.md task is `/ce:compound` — no open bugs or pending work.

## 2026-07-02 21:00 (session 13 — audit remediation cont'd, legend clipping root-caused, shared data_grid)

**Started from:** Mid-way through `docs/AUDIT-2026-07-01.md` — auth just added (item 2), Indexed SPPD fix (item 4) pending.

**Did:** Added HTTP Basic Auth then reverted it per your explicit confirmation (`98bcf79`, `2d3cc6d`). Fixed Indexed SPPD to benchmark against the full dataset instead of the current filter (`4da5b60`). Root-caused the quadrant legend clipping bug to a Plotly.js web-font-load race (not CSS) — fixed by replacing Plotly's native SVG legend with a custom HTML/CSS grid legend, which also delivered the follow-up 3+2 layout ask (`ec6098a`). Standardized all Migration chart legends to bottom placement (`3c209d7`). Verified and committed the shared `data_grid()` component (no pagination, autosized columns, compact, full-width) already on disk from other work, plus lint cleanup and test updates (`6fc75ae`). Deployed 3x, verified `/health` each time. A concurrent session independently resolved the rest of the audit (items 5–6) in parallel, no conflicts.

**State:** `main` pushed, matches `origin/main`. 181 tests passing. spinrate.lailarallc.com live and healthy. All `docs/AUDIT-2026-07-01.md` findings resolved. Local `.env`/`.claude/launch.json` clean.

**Next:** Only remaining PLAN.md task is `/ce:compound` — no open bugs or pending work.

## 2026-07-02 (session 12 follow-up — audit collision resolved)

**Resolution of the "concurrent session" flag below:** the other session that was live-editing this repo during session 12 finished cleanly on its own. Full outcome, confirmed by `git log` and a green test run (181 tests, up from 145):

- `98bcf79`/`2d3cc6d` — HTTP Basic Auth was added then explicitly reverted (with that session's own user confirmation) and cleaned up (`.env.example`, `README.md`, `tests/conftest.py`).
- `4da5b60` — Indexed SPPD now benchmarks against the full dataset, not the current filter (was silently mislabeled).
- `2c7b6c6` — fixed dividing-line medians for quadrant classification (consistency across views).
- `3249f22` — disclosed the at-risk Level/Trend window mismatch in the UI instead of leaving it implicit.
- `7c58bda` — clamped ACV% at 100%, reconciled store universe.
- `1718c9f` — fixed quarter-range validation (`days_in_quarter_range`).
- `82122a0` — tightened vacuous test guards and weak monotonicity checks.
- `b566f23` — pinned dependencies to exact versions.
- `eebf50d` — added a changelog; `docs/AUDIT-*.md` added to `.gitignore` (resolves the "don't commit dev artifacts" question).
- `a6015f7`, `68cb4db`, `9b07f0a`, `a9baaea`, `ec6098a`, `3c209d7`, `6fc75ae` — a UI polish pass (legend swatches, shared hero card, Indexed SPPD explainer, grid header truncation, custom HTML legend, legends moved to bottom, shared data_grid component).

My session-12 state-file edits (below) got folded into that session's `2d3cc6d` commit by an unavoidable git-index race (two sessions, one working directory, one index) — content preserved, just under a commit message that doesn't mention it. Left as-is: rewriting a commit 15+ commits back on an already-pushed, actively-progressed branch isn't worth the disruption. Tree is clean, `main` is up to date with `origin/main`. Nothing pending.

**Lesson for future sessions:** if another Claude Code session is confirmed live on the same working directory, avoid `git add`/`git commit` entirely until it's done — even a scoped `git add <specific files>` can still get swept into the other session's next commit, since there's only one shared git index per working directory.

## 2026-07-01 16:38 (session 12 — pending code review, prod outage fix)

**Started from:** Two pending uncommitted changes flagged from session 11 (db.py mart-read perf, CSS overflow fix) plus dev artifacts to gitignore.

**Did:** Reviewed and committed the two pending code changes (`7c7125e`, `8e34498`), gitignored dev artifacts (`6c3866a`), pushed. Redeployed to ship them — deploy surfaced that **prod was already down**: `/health` 503 because spinrate's `DATABASE_URL` Fly secret held a stale `postgres`-role password (unrelated to any code in this repo). Investigated with permission (did not touch the DB), found the currently-working password already existed in `cinderhaven-data-platform/.env` from a 2026-06-30 session, and — with explicit go-ahead — used it to fix `DATABASE_URL` on spinrate plus two other affected apps (ask-cinderhaven, edi-reconciliation-tool). Three other Cinderhaven-consumer apps were already fine and untouched. Verified each with a real query, not just a passing health check. Full detail in memory (`project_prod-db-desync-blocker.md` and recall-blast-radius's `recall_infra_topology.md`).

**State:** spinrate.lailarallc.com live, `/health` → `{"database":true,"status":"ok"}`, quadrant renders real data (50 SKUs, $99.2M). **Also discovered mid-wrap:** a separate, concurrent session ran a full audit of this repo while this session was working, producing `docs/AUDIT-2026-07-01.md` and two commits I did not make (`e3b1b3f` HTTP Basic Auth, `de842a6` remove `conn.commit()`) — plus an in-progress, uncommitted partial revert of that same Basic Auth change in the working tree (`app/app.py`, `pyproject.toml`), and an uncommitted quadrant legend fix (`app/views/quadrant.py`). **Not resolved this session** — flagged to the user, left untouched pending their review. Confirmed `DASH_AUTH_USERNAME`/`DASH_AUTH_PASSWORD` are NOT set as Fly secrets, so deploying current HEAD (`de842a6`) as-is would crash the app on boot.

**Next:** Resolve the concurrent-session collision before any further commit/deploy on this repo: decide whether to keep, finish, or discard the Basic Auth change and the quadrant legend fix; review `docs/AUDIT-2026-07-01.md`'s other findings (indexed-SPPD benchmark mismatch, at-risk Level/Trend window mismatch, ACV%>1, others). Do not deploy `de842a6` without setting `DASH_AUTH_USERNAME`/`DASH_AUTH_PASSWORD` first if Basic Auth is kept.

## 2026-06-18 16:54 (session 11 — branded loading state)

**Started from:** Spin Rate is sent to prospects as a cold link; the ~5.6s first hydration showed a blank white screen that reads as broken. Two asks: branded loading state (must-have), AG Grid defer (only if clean).

**Did:** Added a pre-hydration loading overlay via `app.index_string` in app/app.py — static HTML/CSS injected into the page body before `{%app_entry%}`, so it paints on the first frame before any Dash JS runs. Inline `MutationObserver` clears it when `#quadrant-chart .js-plotly-plot` renders (i.e. default tab interactive), with a 20s safety timeout. Navy spinner + brand text on Canvas, literal Lailara tokens, respects `prefers-reduced-motion`. Measured in-browser: branded first paint ~0.33–0.63s vs blank-until-interactive before. Declined the AG Grid defer — can't be decoupled from the pre-rendered-panel hydration without reintroducing the At-Risk callback race (see DECISIONS). Deployed to production (`fly deploy`), verified live HTML serves the overlay before the app entry point. This deploy also shipped the previously-pending Performance Fix D (Fix D was on main, undeployed).

**State:** #1 live at spinrate.lailarallc.com, both `iad` machines healthy, 145 tests green. Loading state committed (`7caed46`). Pre-existing uncommitted changes (app/db.py, two CSS files, review.yaml, screenshots/) left untouched.

**Next:** Run `/ce:compound`. If real cold-link first-paint still feels slow, the next lever is the server-side quadrant callback (DB), not the overlay. AG Grid defer would need a deliberate test-guarded refactor (grid mount + data callbacks behind a shared tab-activation gate).

## 2026-06-17 (session 10 — Performance Fix D)

**Started from:** Profiling showed `get_scan_data` pulling 465K rows from fct_scan_data (4.6s cold). User picked Fix D: SQL aggregation.

**Did:** Audited all 7 callers of `get_scan_data`. Added `get_scan_data_agg()` to db.py — pushes `GROUP BY sku` into Postgres, returns ~50 rows. Switched all callers: at_risk, expansion, quadrant (×2), migration (×2), layout narrative. Two secondary needs solved without raw scan data: velocity trend uses `get_quarterly_sppd` (~600 rows), migration protagonist takes per-quarter agg params instead of calling DB directly. Added `calculate_sppd_from_agg()` to calculations.py. Updated all 6 test files. Original `get_scan_data()` preserved.

**State:** Committed (`42cef4b`). 145 tests passing. Not yet deployed to production.

**Next:**
1. Deploy to production (`fly deploy`)
2. Run `/ce:compound`

## 2026-06-17 (session 9 — UX pass round 2 + performance profiling)

**Started from:** 6 new UX issues from production review.

**Did:** Fixed #1–#3, #6. Profiled #4/#5 in production — bottleneck is SQL I/O (465K rows). Identified 4 fix options. UX changes committed (`61674ce`), performance fix deferred to session 10.

## 2026-06-17 (session 8 — UX pass: filters, narrative, tooltips, tables)

**Started from:** 7 UX issues prioritized by user. #1 dead filter dropdowns, #2 narrative above fold, #3 chart tooltips, #4 summary callouts, #5 table overflow, #6 at-risk profiling, #7 migration gray dots (upstream).

**Did:** Fixed #1–#5 in one commit (`a76243a`). Wired Retailer/Region dropdowns to dim_stores. Collapsed narrative into `<details>` below tabs. Added pre-formatted hover tooltips to all quadrant (2) and migration (8) traces — used `hovertext`+`hoverinfo="text"` instead of `hovertemplate` because `np.stack` coerces mixed-type customdata to strings. Added quadrant count summary with top item per quadrant. Removed Guidance column from expansion grid, Product Line from at-risk grid; tightened widths to eliminate horizontal scroll. 146 tests passing.

**State:** Committed on main. Not yet deployed. Local Postgres was not running so no browser verification this session.

**Not done:**
- **#6 At-risk profiling** — user explicitly said to profile in production before fixing. Needs running Postgres to time the actual callback (query, scoring, rendering).
- **#7 Migration gray dots** — upstream blocker in cinderhaven-data-platform, no spinrate action.
- `/ce:compound` still pending.

**Next:**
1. Deploy `a76243a` to production (`fly deploy`)
2. Profile at-risk callback in production — time query, scoring, rendering separately
3. Run `/ce:compound`

## 2026-06-17 (session 7 — production bug fixes: OOM, legend, headers)

**Started from:** Four production issues: legend/title collision, migration zero movers, expansion headers truncated, at-risk OOM crash.

**Did:** Diagnosed all 4. Fixed #1 (legend below chart), #3 (wider columns), #4 (SQL-aggregated quarterly SPPD: 600 rows vs 1.2M). #2 confirmed as seed data problem (uniform seasonal scaling = zero quadrant movers). Added 7 tests for new calculation function. 146 tests passing. Deployed to production.

**State:** All views working in production. 146 tests. Issue #2 requires differential seasonal patterns in cinderhaven-data-platform seed_config.py.

**Next:**
1. Run `/ce:compound` — extract learnings
2. Fix issue #2: add differential seasonal multipliers in cinderhaven-data-platform so SKUs actually change quadrants between quarters
3. EDI fixes (#9, #10, #11) — separate session

## 2026-06-17 (session 6 — production data fix + UI polish)

**Started from:** Production had stale data (ACV clustered 25-35%), Expansion/At-Risk tabs broken, legend truncation, missing migration protagonist, SPPD footer only on quadrant tab.

**Did:** Synced archetype-variance data to production Postgres (Python CSV dump → fly sftp → on-machine restore). Added real migration protagonist detection (compares consecutive quarters, finds quadrant movers). Fixed quadrant legend truncation (entrywidth). Added SPPD formula to all four tabs. 139 tests passing. Deployed v2.

**State:** Live at spinrate.lailarallc.com. All four views loading with correct data variance (ACV 5%-62%). All 5 narrative protagonists render with real data. Health check passing. 139 tests.

**Next:**
1. Run `/ce:compound` — extract learnings
2. Visually verify production in browser (computer-use timed out this session)
3. EDI fixes (#9, #10, #11) — separate session from edi-reconciliation-tool directory

## 2026-06-16 (session 5b — context continuation)

**Started from:** Context compaction mid-session. At-risk three-tier scoring verification in progress — fading archetype seeded but watchlist tier had 0 items.

**Did:** Diagnosed fading decline too shallow (1.15→0.70 masked by Q4 seasonal bump). Steepened to 1.3→0.4, re-seeded, rebuilt dbt. Confirmed 3 Act Now / 22 Fix or Rationalize / 3 Watchlist. Deployed to Fly.io. DNS via Cloudflare API, SSL cert issued.

**State:** Live at https://spinrate.lailarallc.com. All views working. 138 tests passing. All pushed.

**Next:**
1. Run `/ce:compound` — extract learnings
2. EDI fixes (#9, #10, #11) — separate session from edi-reconciliation-tool directory

## 2026-06-16 (session 5)

**Started from:** Context continuation — data variance fixed, quadrant `.tolist()` applied but unverified, migration/expansion/at-risk unchecked for Plotly 6.0 binary encoding, three UI issues queued.

**Did:** Applied `.tolist()` to 7 Plotly traces in migration.py. Fixed migration legend truncation (shortened labels). Widened expansion column headers + added tooltips. Changed toggle button to INFO_BG fill. Verified all four views render with proper data variance. 138 tests passing.

**State:** All views rendering correctly. Data variance confirmed (ACV 5%-62%, SPPD 0.29-7.01). All UI issues resolved. Ready for Fly.io deploy.

**Next:**
1. Deploy to Fly.io: `fly deploy`, `fly secrets set DATABASE_URL=<url>`, DNS CNAME `spinrate.lailarallc.com`, `fly certs create`
2. Run `/ce:compound` — extract learnings
3. Address remaining P2/P3 review findings in a follow-up session

## 2026-06-16 (session 4)

**Started from:** All 8 units implemented, 138 tests passing. Needed code review, then deploy.

**Did:** Ran `/ce:review` (11-agent, 22 findings fixed). Created private GitHub repo. Set up local dev with localhost Postgres. Diagnosed and fixed two runtime bugs: psycopg2 Decimal-to-float cast at db layer (all four views), Dash 4.x purple accent-color override. Verified all four tabs render with live SSOT data.

**State:** All views rendering with real data. 138 tests passing. Pushed to GitHub. Remaining review findings (#16, #19, #20, #24, #27-29) are P2/P3. Not yet deployed to Fly.io.

**Next:**
1. Deploy to Fly.io: `fly deploy`, `fly secrets set DATABASE_URL=<url>`, DNS CNAME `spinrate.lailarallc.com`, `fly certs create`
2. Run `/ce:compound` — extract learnings
3. Verify protagonist narrative with production SSOT data
4. Address remaining P2/P3 review findings in a follow-up session

## Issues encountered (session 4)

- **Flycast hostname not reachable locally:** cinderhaven-data-platform `.env` uses `cinderhaven-db.flycast` — only works inside Fly.io private network. Use the-question-engine's `.env` which points to `localhost:5432/cinderhaven` for local dev.
- **psycopg2 Decimal vs Plotly 6.0:** Postgres `numeric` columns come back as Python `Decimal`. Plotly 6.0 rejects `Decimal`-backed Series for marker.size (Plotly 5.x was lenient). Fixed by casting in `_execute_query()`.
- **Dash 4.x purple accent-color:** Dash injects `accent-color: rgb(127, 75, 196)` directly on `.dash-dropdown` elements. Override with `!important` on both `:root` and `.dash-dropdown`.
- **Port 8050 collision:** Doormath from a prior session can squat on 8050. Kill stale Python processes before starting Spinrate.

## 2026-06-15 (session 3)

**Started from:** Plan complete and reviewed, no code written.

**Did:** Ran `/ce:work` and implemented all 8 units (U1–U8). Full Dash 3.x + Plotly 6.0 dashboard with 4 interactive views, narrative intro, and deployment config. 138 tests passing across 7 test files.

**Commits this session:**
- `d8615c6` U1 — Dash scaffold, design system, filters, brand frame, Dockerfile, fly.toml
- `bd0e670` U2 — psycopg2 pool, SPPD/ACV%/indexed SPPD/velocity trend/at-risk scoring/expansion upside calculations (30 tests)
- `24a1784` U3 — Quadrant bubble scatter, click-to-pin, indexed SPPD toggle, low-door flagging (26 tests)
- `4f754ab` U4 — Migration view: arrow overlay, side-by-side, sankey; QoQ/custom/rolling (37 tests)
- `dced537` U5 — Expansion case list: AG Grid of hidden gems with 3 benchmark projections (16 tests)
- `7826f1c` U6 — At-risk list: act now/fix or rationalize/watchlist with signal transparency (20 tests)
- `82ea26a` U7 — Data-driven narrative intro, 5 protagonist SKUs discovered at runtime (9 tests)
- `c3e71b2` U8 — Health check with database connectivity status

**State:** All code complete and tested. Not yet deployed. Not yet code-reviewed.

**Next:**
1. Deploy to Fly.io: `fly deploy`, `fly secrets set DATABASE_URL=<url>`, DNS CNAME `spinrate.lailarallc.com`, `fly certs create`
2. Run `/ce:review` — code review pass
3. Run `/ce:compound` — extract learnings
4. Verify protagonist narrative renders with real SSOT data (may need to seed exemplar SKUs if archetypes aren't well-represented)

## Issues encountered

- **Mock path for lazy imports:** `patch("app.db")` fails when `app/__init__.py` is empty because the `db` submodule isn't loaded yet. Fix: `patch("app.db", create=True)`. Applies to expansion and at-risk test files.
- **U5 subagent socket crash:** Subagent created expansion.py and wired layout.py but died before writing tests or committing. Recovery: verified files manually, wrote tests inline.
- **numpy bool identity:** `np.True_ is True` is `False`. Use `==` not `is` for numpy boolean comparisons in assertions.

## Key context

- **Stack:** Dash 3.x + Plotly 6.0, psycopg2 direct (no ORM), Cinderhaven SSOT Postgres
- **Region:** Fly.io `iad` (co-located with SSOT)
- **138 tests** across: test_calculations (30), test_quadrant (26), test_migration (37), test_expansion (16), test_at_risk (20), test_narrative (9)
- **Design system:** Lailara tokens throughout — Canvas, London greyscale, Chicago accent, HK teal sequential, Tokyo rose for risk, Singapore orange for warnings
- **Interaction:** Click-to-pin via clientside JS (not hover), dark callout detail cards, AG Grid for tabular views
- **Narrative:** Runtime protagonist discovery — queries SSOT for best exemplar per quadrant archetype; falls back to generic intro if data insufficient

## Previous sessions

### 2026-06-15 (session 2)
Ran `/ce:plan` (Deep tier). Produced 640-line plan with 8 units. Ran doc review (5 reviewers). Applied 4 safe_auto fixes.

### 2026-06-15 (session 1)
Scaffolded repo. Confirmed Heavy tier. Ran `/clarify` and `/ce:brainstorm`. Requirements doc with 24 requirements.

## 2026-12-20 10:43

**What changed:** Fly deploys wait for the full test suite, and setup-flyctl is pinned to 1.6

**Why:** A failing test could still reach the live app, and the deploy tool was an unpinned master (NEEDS-YOU #144).

**State:** Workflow files only; no app code or figure changed. The suite runs on this PR and again before every deploy.

**Next:** Nothing open from this change.

---

## 2026-12-21 12:24

**What changed:** pytest 8.4.2 to 9.0.3; `permissions: contents: read` in every workflow that lacked it.

**Why:** OPEN-ITEMS #74 and #75. PYSEC-2026-1845; the workflows now say how little access their token needs.

**State:** No app code or figure changed.

**Next:** Nothing open from this change.

---
