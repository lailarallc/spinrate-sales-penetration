# Plan — Spinrate Sales Penetration

**Tier:** Heavy
**Status:** 2026-12-16 /improve pass on branch `claude/improve-2026-12-16` (local, not merged). Earlier: loading state + Performance Fix D deployed to production, prod outage (stale DB credential) fixed and verified live. `docs/AUDIT-2026-07-01.md` fully resolved across two concurrent sessions: Basic Auth added then reverted, Indexed SPPD benchmark fixed, quadrant median consistency, at-risk Level/Trend disclosure, ACV% clamp, quarter validation, test hardening, dependency pinning — plus (2026-07-02) the quadrant legend clipping bug root-caused and fixed (custom HTML/CSS legend replacing Plotly's native SVG legend), all chart legends standardized to bottom placement, and a shared `data_grid()` component rolled out to all three tables (no pagination, autosized columns, compact, full-width). 181 tests. Deployed and live. Compound pass pending.

## Goal (2026-06-15)

Interactive penetration × velocity quadrant dashboard for the Lailara portfolio. Plots Cinderhaven SKUs by distribution (x) vs SPPD (y), bubble-sized by total dollars. Four required views: quadrant chart, quadrant migration, ranked expansion cases, ranked at-risk list. Guided narrative walks 5 protagonist SKUs through their strategic story, then hands the user full interactive controls. Deployed to a lailarallc.com subdomain. Part of a 5-tool suite with a planned pillar content piece. Audience is C-suite prospective clients — must be legible in 90 seconds without analyst background.

## Focus

Loading state + audit remediation shipped. Run `/ce:compound`.

## Tasks

- [x] Scaffold repo (git init, .gitignore, README, state files)
- [x] Confirm tier → Heavy
- [x] `/clarify` — requirements nailed
- [x] `/ce:brainstorm` — full requirements doc with 24 requirements
- [x] `/ce:plan` — Deep plan with 8 implementation units, doc reviewed
- [x] `/ce:work` — U1: Scaffold + shared infrastructure
- [x] `/ce:work` — U2: Data layer (Postgres, SPPD, ACV%, calculations)
- [x] `/ce:work` — U3: Quadrant chart view
- [x] `/ce:work` — U4: Migration view
- [x] `/ce:work` — U5: Expansion case list
- [x] `/ce:work` — U6: At-risk list
- [x] `/ce:work` — U7: Narrative intro + protagonist data
- [x] `/ce:work` — U8: Deployment + subdomain
- [x] Deploy to Fly.io + DNS
- [x] `/ce:review` — 11-agent review, 22 findings fixed, 2 runtime bugs fixed
- [x] UX pass round 1 — filters, narrative, tooltips, summaries, table overflow (#1–#5)
- [x] UX pass round 2 — interactive summary, dead label, migration colors, hero cards (#1–#3, #6)
- [x] Deploy UX pass rounds 1+2 to production
- [x] Profile expansion + at-risk callbacks in production (#4, #5)
- [x] Fix cold-cache performance — Fix D: SQL aggregation (465K rows → ~50)
- [x] Commit UX round 2 changes
- [x] Deploy performance fix to production (shipped with the loading-state deploy)
- [x] Branded pre-hydration loading state for cold-link first paint (deployed)
- [x] Speed fix, Expansion ranking, list notes, labels, corrected notes: live 2026-12-03 (`d3db1eb`)
- [ ] `/ce:compound`

### Un-pinned defect (FIXED 2026-07-28, see next section; kept for history)

Added 2026-07-28 by the FIX-LIST cross-repo test sweep. Strict-xfail tests
assert the corrected behaviour, so the suite fails loudly the moment the fix
lands and the marker has to come off. Do not remove a marker without doing the
fix.

- [x] **Migration's two periods get identical distribution.** (Fixed 2026-07-28; no xfail markers remain.) `app/db.py:316` —
      `get_distribution()` builds its WHERE clause from `retailers` and
      `region` only and hardcodes `fd.is_active = TRUE`. It selects
      `authorized_date` and `deauthorized_date` (`:332-333`) and never
      constrains on them, so every SKU carries the same ACV% in both periods
      and 8 of the 12 ordered quadrant transitions are unreachable.
      `is_active = TRUE` compounds it: a SKU deauthorized inside the window is
      dropped from both periods rather than shown as a delisting. Add a
      date-window clause. Tests: `tests/test_migration.py` —
      `test_query_constrains_on_the_authorization_window`,
      `test_query_does_not_hardcode_is_active`. The `two_period_metrics`
      fixture hands the same frame to both periods on purpose — it reproduces
      production; update it once the query is fixed.
      Consider hiding the Migration tab until this lands.
      Related, not fatal: `quadrant.py:693` and `expansion.py:110` also call
      `get_distribution(filters)`, so ACV% is inert to the date filter there
      too — defensible as a current-state reading on a snapshot tab.

## Migration distribution window (fixed and DB-verified 2026-07-28)

`get_distribution()` built its WHERE clause from `retailers` and `region` only
and hardcoded `fd.is_active = TRUE`, ignoring `start_quarter`/`end_quarter`.
Both of Migration's periods therefore received an identical frame: `acv_pct_p1`
equalled `acv_pct_p2` for every SKU, arrows were strictly vertical, the ACV term
in `magnitude` was permanently zero, and only Stars <-> Wide-but-Dead and Hidden
Gems <-> Question Marks were reachable -- 8 of 12 ordered transitions impossible.
The narrative printed the consequence in plain sight, rendering the same
distribution percentage twice in a sentence asserting movement.

Now filtered on the authorization window overlapping the period:
`authorized_date <= quarter_end AND (deauthorized_date IS NULL OR
deauthorized_date >= quarter_start)`. With no period supplied it falls back to
`is_active = TRUE`, so unfiltered callers are unchanged. `_cache_key` already
hashes every filter key, so the two periods get distinct cache entries.

Verified without a database by patching `_execute_query`: Q3 yields params
['2025-09-30','2025-07-01'] and Q4 ['2025-12-31','2025-10-01'], the no-period
path still emits `is_active = TRUE`, and the clause composes correctly with
retailer and region. `tests/test_db.py` passes 5/5 before and after. Seven
tests replace the two strict-xfails; the load-bearing one asserts that two
periods cannot produce the same parameters.

Verified against the live Postgres 2026-07-28 via `flyctl proxy`, read-only,
through the app's own `db.get_distribution()` rather than hand-written SQL:

| window | rows | SKUs with ACV% movement | exits | entries |
|---|---|---|---|---|
| Q3 2025 -> Q4 2025 (**shipped default**) | 9,164 -> 9,176 | **5 of 50** | 0 | 12 |
| Q3 2024 -> Q4 2024 | 9,223 -> 9,135 | — | 88 | 0 |
| Q2 2024 -> Q3 2024 | 9,404 -> 9,223 | **45 of 50** | 181 | 0 |

Q3 and Q4 2025 no longer return identical frames (`equals()` False). Delistings
surface correctly in any window that spans one.

**READ THIS BEFORE CONCLUDING THE FIX DIDN'T LAND.** The fix is verified in 2024
windows and *cannot be observed at the default period*, because the data has no
2025 deauthorizations. Do not read an unchanged Migration tab as evidence the
fix regressed or was reverted. At Q3->Q4 2025, ACV% moves at most 0.47pp,
crosses no median, and all six observed transitions are ones that were already
reachable under the bug (the within-ACV-side moves). The previously-impossible
class appears only in 2024 windows: `Wide but Dead -> Question Marks`, 3 SKUs,
a genuine ACV-median crossing.

Blast radius: nil at first load. With the shipped `DEFAULT_FILTER_STATE`
(Q1-Q4 2025), `get_distribution` returns a frame byte-identical to the old
`is_active = TRUE` snapshot -- 9,176 rows, `equals()` True. Quadrant and
Expansion are unchanged on open. They diverge only on a historical range
(Q1-Q4 2024: +464/-49 store-SKUs; 2023: +816/-49), which is correct behaviour.

### Open: the demo data has no 2025 deauthorizations (data gap, not code)

All 816 deauthorizations fall between 2023-04-18 and 2024-11-10;
`DEFAULT_FILTER_STATE` is Q1-Q4 2025. So the tab whose entire premise is "what
moved between these two periods" opens showing that essentially nothing moved:
45 of 50 arrows strictly vertical, zero exits, 0.47pp maximum ACV% move.

Before this fix the tab was confidently wrong. It is now correctly empty. Both
fail the same reader, and a prospect opening Spin Rate sees neither the
delisting story the tab was built to tell nor any reason to trust it. The
story exists only in a historical range nobody will select.

This is a data-generation gap and could not have been found from source review.
Two ways to close it:

- [ ] **Waiting on the data rebuild (owner, 2026-12-18):** U10 of the regen plan
      writes deauthorizations from the launch lifecycle, and its checklist now
      counts them by year (cinderhaven-data-realism DECISIONS#u10-deauth-2025).
      Today's seed is not patched. Re-check this tab when the rebuild ships.
- [x] Moving `DEFAULT_FILTER_STATE` to an older window: not done. It would make
      the shipped default a historical period.

Still open, unrelated to the above:

- [ ] `two_period_metrics` still hands one dist frame to both periods. A second
      frame would let migration mechanics be tested against real ACV% movement.
- [ ] The inner join at `app/views/migration.py:186` still drops entries and
      exits, so the 12 Q4-2025 entries above cannot appear as Sankey nodes yet.
      Separate [High]; the distribution window is a precondition for it, not a
      substitute.

## Improvement arc — 2026-12-16 (/improve batch, scheduled review)

**Goal:** Improvement pass: fix the Migration chart dropping movers, stop a stale DB pool from blanking the page, and get the full test suite into CI.

**Why this arc, why now:** Scheduled /improve (due 2026-12-22, run in the 2026-12-16 batch). No owner interview; owner concerns taken from HANDOFF 2026-12-03 "Next" and the 2026-09-23 audit. Audit found: arrow overlay dropped Period-2 dots for movers past the 10-arrow cap; a dropped DB connection returned an empty frame (the "blank load after a dropped DB connection" item); only 14 of 361 tests ran in CI; PLAN still listed the Migration window bug as unfixed.

**Tasks:**
- [x] Plot every mover's Period-2 dot; keep arrows capped (`aff6c87`, test `da1970c`)
- [x] Retry a query on a dead pooled connection, up to pool size + 1; catch getconn() connection errors (`023b947`, `01b0701`)
- [x] Add `.github/workflows/tests.yml` running the full suite (`e962c02`, `530658d`)
- [x] Mark the Migration distribution-window defect fixed in PLAN

**Out of scope (deferred):**
- Gate `fly-deploy.yml` on tests: changes the production deploy path; owner call (Needs you).
- Migration default window shows almost no movement (no 2025 deauthorizations): canon/data or default-window change; owner call (already open below).
- Inner join at `app/views/migration.py` `_build_migration_df` drops SKU-level entries/exits: Sankey redesign, bigger than this pass; demo data has all 50 SKUs in both periods so no demo impact.
- Ruff: 203 style findings (116 line-length, 32 unused imports); not in CI, pure churn.
- README "~$25M" brand wording: owner call (figure/story).
- `/ce:compound` still open.

**Definition of done:** `test_every_mover_keeps_its_period_two_dot_past_the_arrow_cap` passes and fails without the fix; `TestExecuteQueryRetry` (5 tests) passes and the first two fail without the fix; full suite 366 pass locally; tests.yml present.

## Improvement History

### 2026-09-23 — Audit (health check only)
- **Findings:** 0 critical, 4 important, 3 nice-to-have
- **Top concerns:** The Migration tab still fails its premise at the shipped default window (Q1-Q4 2025 has no deauthorizations, so almost nothing moves) and the inner join at `app/views/migration.py:186` still drops entries/exits. `fly-deploy.yml` deploys every push to main with no test gate, and the full 216-test suite never runs in CI (only golden + client-mode). PLAN.md and HANDOFF.md are stale: the "Un-pinned defect — fix is not written" block is still unchecked though the fix is on origin/main (`app/db.py:331`), and HANDOFF's last entry is 2026-07-02. Local: 216 tests pass; last 4 CI workflows green (2026-09-05). Manual security/code/data pass replaced the automated reviews.
- **Action taken:** Audit only — no fixes this session
- **Next review:** 2026-12-22

### 2026-12-16 — Improvement pass
- **Trigger:** scheduled review (/improve batch 2026-12-16)
- **What was reviewed:** code (db, migration, views), tests, CI workflows, workflow files, secrets history (gitleaks), ce-code-review (5 reviewers), manual security and data pass
- **What was fixed:** Migration movers past the arrow cap kept on the chart; dead pooled connections flushed and retried instead of blanking the page; full test suite in CI (read-only token, 15-min timeout); stale PLAN defect block closed
- **Deferred:** deploy gate on tests (owner), Migration default window (owner, canon), entries/exits join (bigger redesign), ruff style debt, README brand wording (owner)
- **Next review:** 2027-03-16
