# Screener Known Issues Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the nine open `tw-equity-screener` known issues that have no deadline: M7, M9, M11, M14, M15, M18, M19, M20, and M21. The fixes that change output land together as methodology 1.4.

**Architecture:**
- **No output change** (Tasks 1-3):
  - an end-to-end board-transfer test (M18);
  - the BUY proxy inputs on the Tier A table (M11);
  - an `asof` that requires every daily table (M14).
- **Methodology 1.4** (Tasks 4-6):
  - `tw-equity-report` caps the growth its NTM and CY revenue apply at ±50% (M21);
  - the recent-listings table keeps only listings from the last 365 days (M7);
  - current-state pages and MOPS pages are kept by fetch date, so a past week reads only what was known then (M15).
- **Robustness** (Tasks 7-8), built on Task 6's page helpers:
  - a failed MOPS fetch backs off, then falls back to an older copy (M9, M20);
  - a live run prunes the raw cache (M19).
- **Verification** (Task 9): a scratch replay of week 2026-w48.

**Tech Stack:** Python 3.12 standard library; the existing `cache.Fetcher`; FinMind v4 Free through `tw-equity-report/scripts/finmind_client.py`.

**Spec:** [known-issues.md](../../../.agents/skills/tw-equity-screener/references/known-issues.md) entries M7, M9, M11, M14, M15, M18, M19, M20, and M21, with the decisions below. Each task deletes its entries, so this plan carries everything the tasks need.

## Decisions and findings

**Joel's choices (chat, 2026-11-30):**
- **M21:** cap the growth applied to NTM and CY revenue at ±50%. This matches the `yoy_gt_50pct` high-volatility threshold, so only flagged names change.
- **M7:** leave old stocks out of the recent-listings table. Add no new page section.
- **M23** stays deferred. None of the 35 bond endpoints in the TPEx OpenAPI gives a current conversion price (checked 2026-11-30), and FinMind's CB datasets need the Backer tier.

**Defaults this plan sets** (Joel reviews them with the plan):
- **M14.** `resolve_asof` steps back past a date that lacks any table a run reads on `asof`: TWSE quotes, TPEx quotes, TWSE T86, the TPEx institutional table, TWSE MI_QFIIS, and the TWSE and TPEx PER tables.
  - On a Friday afternoon a run then writes Thursday's week.
  - The weekend run replaces it, keeping `review.json` and the research files (fixed in `3074fa8`).
- **M15. Copy rules.**
  - The cutoff of a run is:
    - `today` for a live run;
    - for a past `asof`, the day before the next trading date after `asof`.
  - **Current-state sources** (the ISIN lists and every snapshot) are cached under their fetch date, not under `asof`:
    - a live run always fetches and overwrites today's copy;
    - a past `asof` reads the newest copy fetched in [`asof`, cutoff], else exits 4 (the CB snapshot gives a null dilution instead).
  - **MOPS pages** are cached as `{month or season}@{fetch date}`:
    - a live run fetches a new copy while `today` is inside the refresh window;
    - every run reads the newest copy fetched on or before its cutoff, else the oldest copy;
    - a run fetches only when no copy exists at all.
  - **Legacy entries keep working.** An unversioned MOPS page counts as the oldest copy, and an `asof`-keyed snapshot counts as fetched on that date.
- **M9 and M20.** Every MOPS page a run reads is already past its publication date (methodology section 0), so a failed validation means MOPS is throttling or blocking.
  - The page helper waits 60, 180, and 600 seconds between retries.
  - If it still fails, it falls back to the newest older copy and records the page in `funnel.json` `stale_pages`.
  - With no copy to fall back on, it raises `ThrottledError` (exit 3, with a message that names throttling).
  - A network error on a refresh also falls back to an older copy.
- **M11.** The Tier A table gains seven columns after the BUY proxy: the binding leg (`proxy_basis`), NTM EPS, PER P50, the close, the current PBR, PBR P90, and the CB dilution.
- **M19.** `KEEP_WEEKS = 13`. The first live backfill left 122 MB in the cache. Of that, `tpex_quotes` took 93 MB, about 340 KB a date, and `twse_quotes` took 19 MB. After each live run, the prune keeps:
  - the newest 270 + 5 × 13 = 335 daily dates, plus every week's `asof` date in `forward.csv`, which I4 needs;
  - current-state copies and `finmind/{asof}/` folders from the last 91 days;
  - for each MOPS page, every copy since that boundary plus the newest one before it;
  - the corporate-action months that the oldest kept date still reaches.

**Expected 2026-w48 outcome** (Task 9). The baseline is the methodology 1.3 scratch replay of 2026-11-30: funnel L3/L4/L5/L6 487/295/30/5 and Tier A 6782, 8415, 2610, 2618, 3293.
- The funnel counts and the ranks do not change.
- A BUY proxy changes only for a name whose `yoy6_median_pct` is above 50% in absolute value.
- `watch.json` `recent` loses exactly 1780, 6236, 3718, and 4804.
- `stale_pages` is empty, and the prune does not run on a past `asof`.

## Global Constraints

- **Dependencies and data:**
  - Python standard library only.
  - `encoding="utf-8"` on every text read and write, and on every text-mode `subprocess.run`.
  - Free data only. Exchange and MOPS requests go through `cache.Fetcher`. FinMind goes through the injected `finmind` callable.
- **Version:** `METHODOLOGY_VERSION` becomes `"1.4"` once, in Task 4. Tasks 4, 5, and 6 each add a 1.4 changelog row to `methodology.md`.
- **Missing is null:** a capped growth and a stale page are recorded in the output, never hidden.
- **Exit codes** keep their meanings. A throttled MOPS page exits 3, with its own message.
- **Language:**
  - Code, comments, docs, and commit messages are in English (`english-doc-guard`).
  - Page labels are in Traditional Chinese, as the page already is.
  - `examples/usage-guide.md` stays in Traditional Chinese.
- **Tests** run offline from the repo root:
  - `SCREENER_TESTS` is `python -X utf8 -m unittest discover -s .agents/skills/tw-equity-screener/scripts/tests`. It has 270 tests before this plan.
  - `REPORT_TESTS` is `python -X utf8 -m unittest discover -s .agents/skills/tw-equity-report/scripts/tests`. It has 82 tests.
  - For one file or one test, add `-p test_<module>.py` and `-k <name>`.
- **w48 stays untouched:** never rerun or re-render the committed `scripts/screens/2026-w48`. Task 9 runs only on scratch copies.
- **Commits:** one per task, through `conventional-commit`, only when Joel has authorized commits for the run. No staged file may contain an absolute path. Never push.

## Review Focus

1. **Two live runs on one day.**
   - The case: a weekday-morning run (asof Thursday) and an evening run (asof Friday).
   - Both write today's current-state copy, and the evening copy wins.
   - A later rerun of Thursday reads only a copy fetched by Thursday's cutoff, else it exits 4. It never reads Friday's copy.
   - Test: Task 6 `test_rerun_ignores_copies_fetched_after_next_session`.
2. **Legacy cache entries.** A rerun of w48 must read the unversioned MOPS pages and the `2026-11-27`-keyed snapshots that the first live run left. Tests: Task 6 `test_legacy_unversioned_page_is_read` and `test_legacy_asof_keyed_copy_is_read`.
3. **A MOPS throttle on a cold backfill.**
   - With no copy: back off, then exit 3 with "MOPS throttled".
   - With a copy: fall back to it and name the page in `stale_pages`.
   - Tests: Task 7 `test_throttled_page_backs_off_then_raises`, `test_failed_refresh_falls_back_to_older_copy`, and `test_mops_throttle_exits_3_with_throttle_message`.
4. **The prune never deletes what a kept week needs.** That covers:
   - the 335-date window, and the `forward.csv` dates;
   - the current-state copies from the last 91 days, and the MOPS copy in force at the boundary.

   It never runs on a past `asof` or a failed run. Tests: Task 8 `test_prune_keeps_every_kept_weeks_inputs` and `test_prune_runs_only_after_a_live_run`.
5. **A negative growth cap.** A 6-month YoY median of −60% projects at −50%, and still flags high volatility. Test: Task 4 `test_growth_applied_is_capped_at_50pct`.

---

## File Structure

Paths are under `.agents/skills/tw-equity-screener/` unless they start with `tw-equity-report/`.

| Path | Change |
|---|---|
| `scripts/tests/test_run.py` | `World(transfers=...)`; new end-to-end tests for Tasks 1, 3, 6, 7, and 8 |
| `scripts/render.py` | `sec_tier_a` proxy inputs (Task 2); stale pages in the method section (Task 7) |
| `scripts/exchange.py` | `resolve_asof` requires every daily table (Task 3) |
| `tw-equity-report/scripts/metrics.py` | `GROWTH_CAP_PCT`; `core_baseline` field `growth_applied_pct` (Task 4) |
| `scripts/history.py` | `METHODOLOGY_VERSION = "1.4"` (Task 4) |
| `scripts/watch.py` | `RECENT_LISTING_DAYS`, `is_recent_listing` (Task 5) |
| `scripts/cache.py` | `Fetcher.keys` (Task 6) |
| `scripts/snapshots.py`, `scripts/universe.py` | copies by fetch date: `copy_key`; `snapshot` and `load_master` take a key (Task 6) |
| `scripts/mops.py` | versioned `page`; the refresh rule keys on `today` (Task 6); backoff, `ThrottledError`, and stale fallback (Task 7) |
| `scripts/run.py` | the cutoff, the new call signatures, `stale_pages`, and the prune call |
| `scripts/prune.py` (new) | cache retention (Task 8) |
| `references/*.md`, `SKILL.md`, `examples/usage-guide.md` | per task, as listed |
| `references/known-issues.md` | each task deletes its entries and index rows |

---

### Task 1: End-to-end board transfer (M18)

**Files:** Test: `scripts/tests/test_run.py`. Modify: `references/known-issues.md`.

**Interfaces:**
- Produces: `World(transfers={code: (ISO date, new ISIN market)})`.
  - From that date, `World.isin` lists the code under the new market, with that date as its listing date.
  - The quote tables put the code on the new board: one helper `World.market(s, d)` replaces the direct `s["market"]` reads in `isin` and the board quote tables.
  - MOPS revenue and income stay on the original board, since the run merges boards.

- [ ] **Step 1: Write the test** `Transfers.test_transfer_and_listing_between_two_weeks`.
  - It runs its own temp root, like `Pipeline.setUpClass`:
    - with `World(transfers={"6488": ("2026-11-17", "上市"), "7777": ("2026-11-18", "上櫃")})`;
    - the first run is `--backfill` with today `2026-11-14`, and the second has today `2026-11-21`.
  - Assert:
    - both exit 0, so the invariants passed;
    - `events.json` `transfers == [{"code": "6488", "from": "tpex", "to": "twse"}]`;
    - `listings == [{"code": "7777", "name": "辰興", "from": "emerging", "to": "tpex"}]`;
    - `new == ["6998@2026-11-17"]` and `exits == []`;
    - 6488 keeps a `ranked` or `shortlist_*` status in w47, so its history was joined across boards.
- [ ] **Step 2: Run it.** `SCREENER_TESTS -p test_run.py -k test_transfer_and_listing_between_two_weeks`.
  - Expected: PASS. M18 is a missing test, not a known bug.
  - If it fails, treat it as a finding. Use systematic-debugging, fix the cause in `universe.py` or `run.py`, and ledger it.
- [ ] **Step 3: Docs.** Delete M18 from `known-issues.md`. Run `SCREENER_TESTS`. Expected: 271 OK.
- [ ] **Step 4: Commit.** `test(screener): cover a board transfer end to end`.

### Task 2: Show the BUY proxy inputs on Tier A (M11)

**Files:** Modify: `scripts/render.py` (`sec_tier_a`), `references/page-contract.md`, `references/known-issues.md`. Test: `scripts/tests/test_render.py`.

**Interfaces:**
- Consumes: the shortlist row fields `buy_proxy`, `proxy_basis`, and `cb_dilution_pct`, plus `deep.ntm_eps`, `per_p50`, `close`, `pbr_now`, and `pbr_p90`.
- Produces: the Tier A head, in this order:
  - `股票`, `下一步`, `BUY 代理值`;
  - then the seven new columns: `代理值依據`, `NTM EPS`, `PER P50`, `收盤`, `PBR`, `PBR P90`, `CB 稀釋`;
  - then `排名`, `綜合分數`, `產業`, `標記`, `最新報告`, `備註`.
- The basis labels are `{"per_p50": "PER P50", "pbr_p90": "PBR P90"}`; anything else prints `—`.
- The figures use `fixed(v)`, and the CB dilution uses `fixed(v, 1, "%")`. A missing field renders as `fixed(None)` does, because weeks before 1.3 lack the PBR fields.

- [ ] **Step 1: Write the failing tests.**
  - `test_tier_a_shows_proxy_inputs`:
    - Input: a Tier A row with `proxy_basis` `"pbr_p90"` and `cb_dilution_pct` `12.04`, and deep values `ntm_eps` 12.3, `per_p50` 18.5, `close` 200.0, `pbr_now` 3.1, and `pbr_p90` 2.4.
    - Assert that the `tier-a` section holds `PBR P90`, `12.30`, `18.50`, `200.00`, `3.10`, `2.40`, and `12.0%`, in head order.
  - `test_tier_a_row_without_pbr_fields_renders`: a 1.0-style row without the new fields renders without error and shows `無資料`.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement** the head and cells in `sec_tier_a`.
- [ ] **Step 4: Run** `SCREENER_TESTS`. Expected: OK, 273 tests.
  - `check_screen` already passes, because it checks the Tier A rows by `data-code` and the report command.
- [ ] **Step 5: Docs.**
  - In `page-contract.md`, under the `data-code` hook row, add one sentence: the Tier A table shows the binding leg and the six inputs after the BUY proxy.
  - Delete M11 from `known-issues.md`.
- [ ] **Step 6: Commit.** `feat(screener): show BUY proxy inputs on Tier A`.

### Task 3: Resolve `asof` only on a complete date (M14)

**Files:** Modify: `scripts/exchange.py` (`resolve_asof`), `SKILL.md` (exit 3 row), `examples/usage-guide.md` (the Friday-afternoon row), `references/known-issues.md`. Test: `scripts/tests/test_exchange.py`, `scripts/tests/test_run.py`.

**Interfaces:**
- Produces: `resolve_asof(fetcher, today, trading_dates) -> str`, with the same signature.
  - A candidate counts only when `fetch_day(fetcher, day, True)` and `fetch_valuation(fetcher, day)` both succeed.
  - Before stepping back, it prints `asof: {day} is incomplete ({error}); trying {previous}`.
  - After the 3 step-backs it raises the last `NoDataError`, as it does now.

- [ ] **Step 1: Write the failing tests.**
  - In `test_exchange.py`, `test_resolve_asof_requires_every_daily_table`. Extend `AsofFetcher` so that any source can be missing for a date. With quotes for `2026-11-20` but no `twse_t86`, assert the result is `2026-11-19`.
  - In `test_run.py`, replace `test_unpublished_valuation_exits_3` with `test_unpublished_valuation_steps_asof_back`. With `World(tpex_per_lag=True)`, assert:
    - exit 0, and `asof 2026-11-19, week 2026-w47` in the output;
    - `tpex_per/2026-11-20` named in the step-back line.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `SCREENER_TESTS`. Expected: OK.
  - The existing step-back tests still pass. `test_past_date_missing_on_twse_only_exits_3` still exits 3, because that date is not `asof`.
- [ ] **Step 5: Docs.**
  - SKILL exit 3 row: a run steps `asof` back past a date with an unpublished table, so exit 3 now means four dates in a row were incomplete, or a past date's table is missing.
  - In the usage-guide row `週五下午或晚上就跑`, change the result to `asof 退回週四，寫出週四的週報`, and the action to `週六以後再跑一次，會換成週五`.
  - Delete M14.
- [ ] **Step 6: Commit.** `fix(screener): resolve asof on a complete date`.

### Task 4: Cap the growth in the NTM and CY baseline (M21)

**Files:** Modify:
- `tw-equity-report/scripts/metrics.py` (`core_baseline`, `_na`) and `tw-equity-report/references/methodology.md` (the core baseline bullet);
- `scripts/history.py`, `references/methodology.md` (the header, section 7, the changelog), and `references/known-issues.md`.

Test: `tw-equity-report/scripts/tests/test_metrics.py`.

**Interfaces:**
- Produces: `metrics.GROWTH_CAP_PCT = 50.0`.
  - `core_baseline` computes `growth = max(-GROWTH_CAP_PCT, min(GROWTH_CAP_PCT, med_yoy))`, and uses it in place of `med_yoy` in both `cy_rev` and `ntm_rev`.
  - It returns the new field `growth_applied_pct` (`r1(growth)`), which is `None` in `_na`.
  - `yoy6_median_pct` and the `yoy_gt_50pct` volatility reason still read the raw median.
- Produces: `METHODOLOGY_VERSION = "1.4"`.

- [ ] **Step 1: Write the failing tests.**
  - `test_growth_applied_is_capped_at_50pct`:
    - `yoy=60.0, rev=10000.0` with the default `_fin()`: `yoy6_median_pct` 60.0, `growth_applied_pct` 50.0, `ntm_revenue == round(180000 * 1.5)`, `cy_revenue == round(160000 + 20000 * 1.5)`, and `yoy_gt_50pct` in `volatility_reasons`.
    - `yoy=-60.0`: `growth_applied_pct` −50.0 and `ntm_revenue == round(60000 * 0.5)`.
  - In `test_minority_custom_tax_and_par5_shares`, add `growth_applied_pct == 20.0`.
- [ ] **Step 2: Run them.** `REPORT_TESTS -p test_metrics.py`. Expected: FAIL.
- [ ] **Step 3: Implement**, then bump `METHODOLOGY_VERSION`.
- [ ] **Step 4: Run** `REPORT_TESTS` and `SCREENER_TESTS`. Expected: both OK. Update any screener assertion that reads the version string.
- [ ] **Step 5: Docs.**
  - `tw-equity-report` methodology: CY and NTM apply g, which is the 6M YoY median capped to ±50%.
  - The screener's `methodology.md`:
    - set the header to 1.4;
    - in section 7, write "NTM core baseline EPS (its growth capped at ±50%, tw-equity-report section 4)";
    - add a 1.4 changelog row. It names M21, the cap, and the w48 names it touches. It also says that the deep metrics cached under `finmind/{asof}/` keep their old NTM EPS until that folder is fetched again.
  - In `known-issues.md`, delete M21.
- [ ] **Step 6: Commit.** `feat(screener): cap baseline growth at 50 percent`.

### Task 5: Keep only real listings in the recent table (M7)

**Files:** Modify: `scripts/watch.py`, `scripts/run.py`, `references/methodology.md` (section 8, changelog), `references/known-issues.md`. Test: `scripts/tests/test_watch.py`.

**Interfaces:**
- Produces: `watch.RECENT_LISTING_DAYS = 365` and `watch.is_recent_listing(s, asof) -> bool`.
  - The test is `s.listing_date` ≥ `asof` − 365 days.
  - `watch_tables` puts a watch-track TWSE or TPEx stock in `recent` only when that test holds.
  - `run.py` prints `watch: {n} older stock(s) without full history left out of recent listings: {codes}` when n > 0.

- [ ] **Step 1: Write the failing test.** `test_recent_leaves_out_old_listings`, using `sec("1780", "2010-04-29", "tpex")` on the watch track with history 111. Assert `recent` lists only 6999. Keep `test_recent_days_to_full` passing.
- [ ] **Step 2: Run it.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `SCREENER_TESTS`. Expected: OK.
  - `test_week_over_week` still lists 6999 and 6998, which were listed in 2026.
- [ ] **Step 5: Docs.**
  - In methodology section 8, "Recent listings" now covers only listings from the last 365 days. Older watch-track stocks are left out: long suspensions, and holding companies formed by share swap.
  - Add a 1.4 changelog row that names the four w48 codes.
  - Delete M7.
- [ ] **Step 6: Commit.** `fix(screener): list only recent listings on watch`.

### Task 6: Keep copies by fetch date (M15)

**Files:**
- Modify: `scripts/cache.py`, `scripts/snapshots.py`, `scripts/universe.py` (`load_master`), `scripts/mops.py`, and `scripts/run.py`.
- Docs: `references/methodology.md` (section 0, changelog), `references/data-sources.md` (fetch rules), `SKILL.md` (the `--asof` row), and `references/known-issues.md`.
- Test: `test_cache.py`, `test_snapshots.py`, `test_mops.py`, and `test_run.py`. `MemoryFetcher` and `MopsFetcher` gain `keys`.

**Interfaces:**
- `Fetcher.keys(source) -> list[str]`: the sorted stems of `raw/{source}/*.gz`.
- `snapshots.copy_key(fetcher, source, asof, cutoff, live, today) -> str`:
  - a live run gets `today`;
  - a past run gets the newest key whose first 10 characters lie in [`asof`, `cutoff`];
  - with no such key it raises `SnapshotMissing(f"no {source} copy fetched between {asof} and {cutoff}")`.
- `snapshots.snapshot(fetcher, name, key, refresh) -> list` and `universe.load_master(fetcher, keys, refresh)`, where `keys` maps ISIN mode to key. A live run passes `refresh=True`.
- `run.read_cutoff(asof, dates, today) -> str`: the day before the first trading date after `asof` in `dates`, or `today` when there is none.
- `mops.page(fetcher, source, key, url, *, encoding, form=None, refresh, cutoff, today) -> str`:
  - copies are stored as `{key}@{fetch date}`, and a legacy `{key}` counts as the oldest copy;
  - with `refresh` it fetches `{key}@{today}`;
  - otherwise it reads the newest copy on or before `cutoff`, else the oldest copy;
  - with no copy at all, it fetches `{key}@{today}`.
- `mops.fetch_revenue(fetcher, year, month, cutoff, today, live)` and `mops.fetch_income(fetcher, year, season, cutoff, today, live, boards=INCOME_BOARDS)`:
  - `refresh = live and today <= ` the existing window end (the 25th of the next month, or 30 days after the deadline).
- `mops.cached(fetcher, source, key) -> bool`, which `run.uncached` uses.

- [ ] **Step 1: Write the failing tests.**
  - `test_keys_lists_cached_keys_sorted`.
  - `test_copy_key_reads_newest_copy_before_next_session`:
    - with keys `2026-11-20`, `2026-11-21`, and `2026-11-23`, asof `2026-11-20`, and cutoff `2026-11-22`, the result is `2026-11-21`;
    - a live run gets today;
    - with only `2026-11-23`, it raises `SnapshotMissing`.
  - `test_legacy_asof_keyed_copy_is_read`.
  - `test_refresh_keys_on_fetch_date`:
    - a past run with a cached copy never fetches;
    - a live run with today `2026-11-23` fetches `2026-10@2026-11-23`;
    - a live run with today `2026-11-26` fetches nothing for month 2026-10.
  - `test_reads_newest_copy_on_or_before_cutoff`.
  - `test_legacy_unversioned_page_is_read`.
  - In `test_run.py`, `test_rerun_ignores_copies_fetched_after_next_session`:
    - a live run with today `2026-11-24` caches copies keyed `2026-11-24`;
    - `--asof 2026-11-20` then exits 4 with `no isin2 copy fetched between 2026-11-20 and 2026-11-22`.
  - Update `test_past_asof_without_archived_lists_exits_4` for the new message.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement** in the order listed under Interfaces. Thread `cutoff`, `today`, and `live` through `run.run`, and compute the cutoff right after `live`.
- [ ] **Step 4: Run** `SCREENER_TESTS`. Expected: OK.
  - `test_same_week_rerun_is_identical` still passes, because a same-day live rerun overwrites today's copy with the same World data.
- [ ] **Step 5: Docs.**
  - Methodology section 0, point in time: the cutoff, the current-state rule, and the MOPS copy rule.
  - `data-sources.md` fetch rules: the key layouts, with legacy entries named.
  - SKILL `--asof` row: a past date needs copies fetched between that date and the next session.
  - Add a 1.4 changelog row.
  - Delete M15.
- [ ] **Step 6: Commit.** `fix(screener): key copies by fetch date`.

### Task 7: Back off from MOPS throttling and fall back (M9, M20)

**Files:** Modify: `scripts/mops.py`, `scripts/run.py` (`main`, the funnel), `scripts/render.py` (method section), `references/page-contract.md`, `references/data-sources.md` (quirks), `SKILL.md` (exit 3 row), `references/known-issues.md`. Test: `test_mops.py`, `test_run.py`, `test_render.py`.

**Interfaces:**
- Consumes: Task 6 `mops.page`.
- Produces:
  - `mops.MOPS_BACKOFF_S = (60, 180, 600)` and `class ThrottledError(NoDataError)`.
  - `mops.page(..., stale)` gains a `stale` list, and `fetch_revenue` and `fetch_income` pass theirs through as a new last parameter. When it fetches and `fetcher.get` raises `NoDataError`, it calls `fetcher.sleep(wait)` for each wait and retries. If the page still fails:
    - with an older copy, it appends `{"page": f"{source}/{key}", "copy": <that copy's fetch date, or "legacy">}` to `stale` and returns that copy;
    - with no copy, it raises `ThrottledError`, whose message names the page, the attempts, and the waits.
  - A `urllib.error.URLError` on a refresh falls back the same way, without the waits, since `Fetcher` already retried. With no copy, it propagates.
  - `funnel.json` gains `stale_pages`, a list that is `[]` normally. `run.py` prints `MOPS: {n} page(s) kept an older copy: ...`.
  - `run.main` catches `ThrottledError` before `NoDataError`. It prints `MOPS throttled: {e}; rerun later, and the cache resumes`, and returns `EXIT_UNPUBLISHED`.
  - `render.py`: when `stale_pages` is non-empty, the method section adds `MOPS 更新失敗，沿用較早的副本：{page}（{copy}）` for each page.

- [ ] **Step 1: Write the failing tests.**
  - `test_throttled_page_backs_off_then_raises`: every attempt fails; the sleeps are `[60, 180, 600]`; the error is a `ThrottledError` and a `NoDataError`.
  - `test_throttle_recovers_on_retry`: the sleeps are `[60]`.
  - `test_failed_refresh_falls_back_to_older_copy`: `stale == [{"page": "rev_sii_0/2026-10", "copy": "2026-11-21"}]`.
  - `test_network_failure_on_refresh_falls_back`.
  - `test_mops_throttle_exits_3_with_throttle_message`: on a cold cache, a World that serves a page without a table for one past revenue month gives exit 3 and `MOPS throttled`. `MemoryFetcher.sleep` is a no-op.
  - `test_stale_pages_named_in_method`.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `SCREENER_TESTS`. Expected: OK.
- [ ] **Step 5: Docs.**
  - `page-contract.md`: the method-section line and `funnel.json` `stale_pages`.
  - SKILL exit 3 row: `MOPS throttled` means rerun later.
  - `data-sources.md`: the throttle quirk now names the backoff.
  - Delete M9 and M20.
- [ ] **Step 6: Commit.** `fix(screener): back off and fall back on MOPS throttling`.

### Task 8: Prune the raw cache after a live run (M19)

**Files:** Create: `scripts/prune.py`, `scripts/tests/test_prune.py`. Modify: `scripts/run.py`, `references/data-sources.md` (the raw cache bullet), `references/known-issues.md`. Test: `test_run.py`.

**Interfaces:**
- Consumes: Task 6 key layouts.
- Produces: `prune.KEEP_WEEKS = 13` and `prune.prune(root, asof, forward_dates, panel_dates=270) -> tuple[int, int]` (files removed, bytes removed), under `root`.
  - **Daily sources** `twse_quotes`, `tpex_quotes`, `twse_t86`, `tpex_insti`, `twse_qfiis`, `twse_per`, `tpex_per`: keep the newest `panel_dates + 5 * KEEP_WEEKS` keys on or before `asof`, plus every key in `forward_dates`. Delete older keys.
  - **Current-state sources** (the ISIN modes, `snapshots.OPENAPI`, and `snapshots.OPTIONAL`) and the `finmind/{d}/` folders: delete dates before `asof − 7 × KEEP_WEEKS` days.
  - **MOPS pages:** for each page key, keep the copies fetched on or after that boundary, plus the newest copy before it.
  - **Corporate-action months:** delete a final month that ended before the oldest kept daily date. Never delete a `-partial` key.
  - `run.py` calls it only on a live run that wrote its week, with the `asof` dates of `forward.csv`. It prints `cache prune: {files} files, {mb:.1f} MB`, and skips the call when the fetcher has no `root`.

- [ ] **Step 1: Write the failing tests.**
  - `test_prune_keeps_every_kept_weeks_inputs`: a temp root holds files under each rule, at and just past each boundary. Assert the exact kept and deleted sets.
  - `test_prune_reports_files_and_bytes`.
  - In `test_run.py`, `test_prune_runs_only_after_a_live_run`: patch `prune.prune`. Assert one call on a live run, and none on an `--asof` rerun or a run that exits 3.
- [ ] **Step 2: Run them.** Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** `SCREENER_TESTS`. Expected: OK.
- [ ] **Step 5: Docs.** In `data-sources.md`, the raw cache bullet states the retention rules and the reason for each. Delete M19.
- [ ] **Step 6: Commit.** `feat(screener): prune the raw cache after live runs`.

### Task 9: Verify on scratch copies

**Files:** none in the repo.

- [ ] **Step 1: Set up the scratch copies.**
  - Copy the cache (`~/.cache/tw-equity-screener`, or `TW_SCREENER_CACHE`) to a scratch directory, then delete the copy's `finmind/2026-11-27/`, so the deep metrics rebuild under the cap. The rebuild costs about 30 codes of FinMind Free requests.
  - Copy the repo's `scripts/screens/` and the portal files to a scratch root.
- [ ] **Step 2: Run the replay.** `TW_SCREENER_CACHE=<scratch cache> python -X utf8 .agents/skills/tw-equity-screener/scripts/run.py --asof 2026-11-27 --root <scratch root>`. Expected: exit 0, with a `2026-w48` folder written in the scratch root only.
- [ ] **Step 3: Compare** against the expected w48 outcome in Decisions and findings:
  - the funnel and the ranks;
  - each changed proxy with its `yoy6_median_pct`;
  - the four codes left out of the recent table;
  - an empty `stale_pages`;
  - no prune line.
  
  Render the page, then run `check_screen.py`. Expected: PASS.
- [ ] **Step 4: Check the prune on a second scratch copy.** Run `prune.prune` with `asof` `2026-11-27` and the `forward.csv` dates. Expected: nothing removed, since the first live run's cache holds about 270 dates, all inside the 335-date window, and every copy is newer than 91 days.
- [ ] **Step 5: Stop on any unexplained deviation.** If a result deviates in a way this plan does not explain, stop and report it in Traditional Chinese instead of guessing. Otherwise report the comparison.
