# Known Issues

Open defects and gaps in `tw-equity-screener`, kept here so they can be scheduled and fixed. Most come from the final code review of 2026-11-25 (commits `ab378ab..fbca79a`), whose blocking findings I1, I2, I3, and I5 were fixed in `2b1fbb5`. M20 comes from the first live backfill (2026-11-28), M21 from week 2026-w48, and M23 from methodology 1.3. Everything below is still open.

**Using this file:**
- Each entry names the function, not a line number, because line numbers drift.
- "Changes output: yes" means the fix changes scores, lists, or statistics. Such a fix needs the user's approval, a `METHODOLOGY_VERSION` bump in `scripts/history.py`, and a changelog line in [methodology.md](methodology.md) (SKILL.md, Rules).
- When an issue is fixed, delete its entry and give the commit in the changelog or the commit message. When a new one is found, add it with the next free number.

## Deadlines

| ID | Due | Why |
| --- | --- | --- |
| I4 | before about 2027-11 (week 52) | Forward stats turn into a rolling window of about 56 weeks. |
| D1 | before about 2027-05 (week 26) | The persistence-group review in methodology section 10 needs a way to measure it. |

## Index

| ID | Area | Summary | Priority | Changes output |
| --- | --- | --- | --- | --- |
| I4 | forward stats | Only cohorts inside the 270-date panel are priced. | deadline | yes |
| D1 | validation | There is no measure of each group's forward contribution. | deadline | no (new tool) |
| M7 | watch track | Long-suspended old stocks show as new listings. | normal | yes |
| M9 | MOPS | A failed refresh exits 3 even when a cached copy exists. | normal | no |
| M11 | page | The Tier A row omits the BUY proxy inputs and its binding leg. | normal | no |
| M14 | run timing | A Friday-afternoon run keeps exiting 3. | normal | no |
| M15 | point in time | The MOPS refresh keys on asof, so later data leaks into past weeks. | normal | yes |
| M18 | tests | No end-to-end test covers a board transfer between two weeks. | normal | no |
| M19 | cache | Nothing ever prunes the raw cache, so it grows about 5-8 MB a week. | normal | no |
| M20 | MOPS | A throttle page during a cold backfill exits 3 as "not published". | normal | no |
| M21 | BUY proxy | NTM revenue extrapolates past YoY a second time, so hypergrowth names get an inflated NTM EPS. | normal | yes |
| M23 | BUY proxy | CB dilution uses the conversion price at issuance. | normal | yes |

## Deferred with a deadline

### I4. Forward stats only price cohorts inside the panel

- **Where:** `scripts/run.py` builds the forward prices through `PanelLookup`. `scripts/history.py` `forward_stats` uses them.
- **Effect:** a cohort whose TAIEX close at either end falls outside the 270-date panel is skipped. Every horizon becomes a rolling window of about 56 weeks, and the 52-week row holds only 2 or 3 cohorts. Nothing differs before about week 52 (2027-11). Methodology section 9 states the limit, and the page shows each row's cohort count.
- **Fix:** price closes outside the panel from the exchanges' past daily tables, through the cache. `forward.csv` already keeps every entry close, so no data is lost.
- **Also:** forward returns use unadjusted closes against the TAIEX price index, so a dividend, reduction, or par-value change inside a horizon distorts the excess return. With this fix, decide whether to divide by the `scripts/corporate.py` ratios and compare against MI_INDEX's total-return index (發行量加權股價報酬指數).

### D1. No per-group forward contribution measure

- **Where:** nothing exists yet. Methodology section 10 says to review the persistence group after 26 weeks.
- **Effect:** when that review falls due (about 2027-05), there will be no tool to run it.
- **Fix:** add a script that measures each group's contribution to forward excess return, for example by the rank IC of each `g_<group>` column in `scores.csv` against forward returns. Report it with the forward stats.

## Minor issues

### M7. Long-suspended old stocks show as new listings

- **Where:** `scripts/watch.py` `watch_tables` (the `recent` table), and `scripts/render.py` `sec_watch`.
- **Effect:** `recent` holds every TWSE or TPEx stock that is not on the full track. So an old stock with a long trading gap shows under 新上市櫃 with `days_to_full` 120.
- **Fix:** filter `recent` by listing date, and show suspended stocks separately or not at all.

### M9. A failed MOPS refresh exits 3 despite a cached copy

- **Where:** `scripts/mops.py` `fetch_revenue` and `fetch_income`.
- **Effect:** when a refresh fails validation, for example on a MOPS throttle page, the whole run exits 3 even though an older cached copy of the page exists.
- **Fix:** fall back to the cached copy and record a gap in the week's output.

### M11. The Tier A row omits the BUY proxy inputs

- **Where:** `scripts/render.py` `sec_tier_a`.
- **Effect:** the page shows the BUY proxy but not its inputs: NTM EPS, the 5-year PER P50, the close, the current PBR and PBR P90, and the CB dilution (`cb_dilution_pct`), nor which leg binds (`proxy_basis`). The reader cannot check the number before spending a `/tw-equity-report` run, and the spec 4.9 handoff asks for them.
- **Fix:** add these columns from the `shortlist.json` row: its deep metrics, `cb_dilution_pct`, and `proxy_basis`.

### M14. A Friday-afternoon run keeps exiting 3

- **Where:** `scripts/exchange.py` `resolve_asof`, which checks only MI_INDEX.
- **Effect:** a run on Friday afternoon resolves asof to that Friday, then exits 3 until T86, MI_QFIIS, and the PER tables are out.
- **Fix:** have `resolve_asof` require every daily table, or state a safe run time in SKILL.md (Saturday works today).

### M15. Later data leaks into past weeks

- **Where:** the refresh rule in `scripts/mops.py` `fetch_revenue` and `fetch_income`, and the ISIN and snapshot caching in `scripts/run.py`.
- **Effect:** there are two leaks.
  - The refresh rule keys on asof, not today. Rerunning an old asof fetches today's MOPS pages, so companies that filed later leak into a past week.
  - A weekday-morning live run caches today's ISIN lists and snapshots under the previous trading day's key.
- **Fix:** key the refresh rule on the fetch date, and keep the fetch date with each cached page. Cache the ISIN lists and snapshots under the date they were fetched, and read the newest copy fetched on or before the run's cutoff.

### M18. No test covers a board transfer between two weeks

- **Where:** `scripts/tests/test_run.py`.
- **Effect:** the transfer path through `universe.events`, `status_changes`, and the invariants is tested only in unit tests. A regression in how `run.py` joins them would go unnoticed.
- **Fix:** add an end-to-end test where one code moves from TPEx to TWSE between two runs. Assert one transfer, no exit or listing, and passing invariants. Add an Emerging-to-listed case as well, which counts as one listing.

### M19. Nothing ever prunes the raw cache

- **Where:** `scripts/cache.py` `Fetcher`, and `scripts/shortlist.py` `deep_metrics`. Neither deletes old entries. The cache lives at `TW_SCREENER_CACHE`, or `~/.cache/tw-equity-screener` by default.
- **Effect:** the cache grows without limit. The estimates below come from the sizes of live sample files:
  - the first backfill writes about 100-150 MB of exchange daily tables;
  - each later week adds about 2-3 MB of daily tables, about 1 MB of ISIN lists and OpenAPI snapshots, and up to 4 MB of FinMind deep metrics (up to 40 names at about 100 KB each).
  - That is about 5-8 MB a week, or 300-400 MB a year.
  - Daily tables older than the 270-date panel are never read again. ISIN lists, snapshots, and deep metrics are read again only to rerun their week.
  - MOPS pages are keyed by month or quarter, and a refresh overwrites them, so they stay bounded.
- **Fix:** add a prune step that runs after a successful run.
  - Keep the daily tables inside the 270-date window, and keep the TAIEX close of every date, which the I4 fix needs.
  - Keep the ISIN lists, snapshots, and `finmind/{asof}/` folders for the latest N weeks. Deleting them makes a rerun of that week exit 4, so choose N, and print what was pruned.
  - Set N after the first live run shows real sizes.

### M20. A MOPS throttle page during a backfill exits 3 as "not published"

- **Where:** `scripts/cache.py` `Fetcher.get`, which raises `NoDataError` when a page fails validation, and `scripts/run.py` `main`, which reports every `NoDataError` as exit 3.
- **Effect:** the first live backfill (2026-11-28) exited 3 on `rev_sii_0/2026-09` after about 115 MOPS requests, although that month had been out since October. A manual fetch of the same URL moments later returned the full table. MOPS had served a throttle page, and nothing backs off and retries it. A rerun resumes from the cache.
- **Fix:** for MOPS months and seasons whose publication date has passed, treat a failed validation as a throttle: wait and retry with backoff, and if it still fails, exit with a message that names throttling, not "not published".

### M21. NTM revenue re-extrapolates past growth

- **Where:** `tw-equity-report/scripts/metrics.py` `core_baseline`, reached through `fetch.build`, whose `ntm_eps` `scripts/shortlist.py` copies into `deep.ntm_eps`. The BUY proxy's PER leg (methodology section 7) multiplies it by the 5-year PER P50.
- **Effect:** NTM revenue is TTM revenue × (1 + `yoy6_median_pct` ÷ 100). When the last 6 months grew several-fold year over year, the TTM already holds most of that ramp, so the formula counts the growth again. In week 2026-w48, during the memory upcycle, 5289 宜鼎 had a YoY median of 606%, an NTM EPS of 2,032 against a close of 784, and a BUY proxy of 4,775% under methodology 1.2. 8299, 3006, 3260, 5351, 4973, and 2344 ranged from 803% to 1,962%. Every one of them was trend-fail Tier B with `high_volatility` set, so Tier A was unaffected. Since methodology 1.3 the PBR P90 leg caps the proxy: recomputed for w48, all seven bind on `pbr_p90`, at +65% (4973) to +274% (5289). The double count still inflates the PER leg and `tw-equity-report`'s baseline, so a trend-pass name with the same profile and a high PBR leg would still enter Tier A on an inflated number.
- **Fix:** project from a run rate, for example the latest 3 months × 4, and cap the growth applied, or keep high-volatility baselines out of Tier A. Either one changes output, so it needs a `METHODOLOGY_VERSION` bump and must be checked against `tw-equity-report`'s BUY rule.

### M23. CB dilution uses the conversion price at issuance

- **Where:** `scripts/snapshots.py` `parse_convertibles`, which reads TPEx `bond_ISSBD5_data`, and `scripts/shortlist.py` `cb_dilution`.
- **Effect:** the snapshot carries only the conversion price at issuance, and a downward reset lowers the real price. So the dilution is understated, and a bond whose reset price is below the close but whose issuance price is above it counts as out of the money. At w48, 9933 中鼎二 (99332) showed 51.80 at issuance, against 43.6 in its `tw-equity-report` run of 2026-11-28. That gives about 12.0% dilution instead of about 14%.
- **Fix:** take the current price from a free source once one is found and checked, such as the TPEx bond pages or MOPS. FinMind's CB datasets need the Backer tier.
