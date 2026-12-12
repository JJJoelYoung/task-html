# Known Issues

Open defects and gaps in `tw-equity-screener`, kept here so they can be scheduled and fixed. They come from the final code review of 2026-11-25 (commits `ab378ab..fbca79a`) and later work. Everything below is still open.

**Using this file:**
- Each entry names the function, not a line number, because line numbers drift.
- "Changes output: yes" means the fix changes scores, lists, or statistics. Such a fix needs the user's approval, a `METHODOLOGY_VERSION` bump in `scripts/history.py`, and a changelog line in [methodology.md](methodology.md) (SKILL.md, Rules).
- When an issue is fixed, delete its entry and give the commit in the changelog or the commit message. When a new one is found, add it with the next free number.

## Deadlines and plan

| ID | Planned | Due | Why |
| --- | --- | --- | --- |
| I4 | mid to late 2027-01, with D1 | before about 2027-11 (week 52) | Forward stats turn into a rolling window of about 56 weeks. |
| D1 | mid to late 2027-01, with I4 | before about 2027-05 (week 26) | The persistence-group review in methodology section 10 needs a way to measure it. |

Planned order (set 2026-11-30):
1. Three or four weekly runs on methodology 1.5, so its copy rules (M15), cache prune (M19), and conversion prices after resets (M23) meet live data before the next change. The same runs gather evidence for M25 and M26.
2. I4 and D1 together, before the Lunar New Year break. Decide M25 and M26 at the same time (added 2026-12-08).
   - By then the w48 to w51 cohorts have matured 4-week outcomes, so D1's rank IC can be checked on real data.
   - Both read the forward outcomes, so their format is designed once.
   - Waiting loses nothing: every week's `scores.csv` is committed, and `forward.csv` keeps every entry close.
   - Finish D1 by about 2027-04, which leaves a month before the week-26 review. That review can judge only the 4-week (about 22 cohorts) and 13-week horizons.

## Index

| ID | Area | Summary | Priority | Changes output |
| --- | --- | --- | --- | --- |
| I4 | forward stats | Only cohorts inside the 270-date panel are priced. | deadline | yes |
| D1 | validation | There is no measure of each group's forward contribution. | deadline | no (new tool) |
| M25 | BUY proxy | The PER leg's 5-year P50 can overstate upside after an earnings step-up. | watch, decide 2027-01 | yes |
| M26 | BUY proxy | The PBR P90 leg reads about twice the report's Base upside, except after an ROE step-up. | watch, decide 2027-01 | yes |
| M27 | universe events | A listing-date change in the ISIN list shows as an exit plus a new key. | normal | no (event counts only) |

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

### M27. A listing-date change shows as an exit plus a new key

- **Where:** `scripts/universe.py` `events()`. Securities are keyed `{code}@{listing_date}`, and only a code that changed market folds into one event (a listing or a transfer). `code_reuse` needs a delisting date before the new listing date.
- **Seen:** 5321 美而快 in week 2026-w50. The TPEx ISIN list kept its ISIN (TW0005321004), name, market, and industry, but its 上市日 went from 1996/12/30 in the copy fetched on 2026-12-06 to 2026/12/11 in the copy fetched on 2026-12-13. `events.json` listed `5321@1996-12-30` as an exit and `5321@2026-12-11` as a new key, and `code_reuse` stayed empty. Why the date changed is unknown.
- **Effect:** the page's 上市櫃異動 section counts one 新增掛牌 and one 下市櫃 too many, and lists the stock under both. Scores, lists, and forward stats do not change: the stock kept its 270-date history on the full track and was already `excluded_liquidity`. The w50 `review.json` `events_zh` explains it by hand.
- **Fix:** in `events()`, fold a code that is on the same market both weeks, whose key changed with no delisting date between the two listing dates, into one new event kind (for example `relisted`, shown as 上市日變更) instead of an exit plus a new key. The previous week's `universe.csv` holds no ISIN, so match on code and market. The event adds and removes nothing, so the master-count invariant still holds. Add a test beside `test_rename_and_code_reuse` in `scripts/tests/test_universe.py`, and give the new kind a count and a row in `render.py` `sec_changes`.

## Watching

These have too few examples so far. Gather evidence before deciding on a fix.

### M25. The PER leg's 5-year P50 can overstate upside after an earnings step-up

- **Where:** `scripts/shortlist.py`, the PER leg of the BUY proxy (methodology section 7): NTM EPS ÷ (1 + CB dilution) × own 5-year PER P50 ÷ close.
- **Seen:** 6782 in week 2026-w48, on methodology 1.0.
  - Its 5-year PER P50 was 20.37x. The yearly medians of weekly samples were 30.34x (2022), 28.67x (2023), and 37.63x (2024), from the listing years and lower earnings, then 17.13x (2025) and 14.06x (2026).
  - The proxy read +78%. The 2026-11-30 `tw-equity-report` anchored its Base at 17.0x and gave +27.4% (買進).
  - The 1.3 PBR P90 cap alone would bring the proxy to roughly +46% to +48% (PBR P90 5.89x ÷ current PBR about 4.0x).
- **Seen again:** 3617 in week 2026-w49, on methodology 1.5, with `proxy_basis` `per_p50`.
  - Its 5-year PER P50 was 13.50x. Every week above the P90 (21.37x) fell between 2021-12 and 2022-11. The yearly medians of weekly samples were then 13.52x (2023), 14.48x (2024), 11.88x (2025), and 11.98x (2026).
  - The proxy read +39.0 at the w49 close (247) and +48.9 at the report close (231 on 2026-12-07). The 2026-12-08 `tw-equity-report` anchored its Base at 12.0x on the 2025 to 2026 median of 11.94x and gave +25.5% (買進).
  - The report's Base EPS was 0.95 × `ntm_eps`, so almost the whole gap comes from the multiple.
  - The fix below, with a trailing 2-year P50 of 12.09x, gives +33.3.
- **Effect:** for a stock whose earnings rose recently, the PER leg overstates upside. Tier A needs only a proxy above 15.0, so the tier did not change here. The error matters for names near that threshold.
- **Across six reports** (the M26 table plus 3617), the fix moves only 6782 (+46.2 to +32.0 against a Base of +27.4) and 3617 (+48.9 to +33.3 against +25.5). The mean absolute error against the report Base falls from 12.6 points to 7.6, and no name gets worse.
- **Fix (candidate for 2027-01):** in the PER leg, use the lower of the 5-year P50 and a trailing 2-year P50. A median weighted to recent years is the alternative.

### M26. The PBR P90 leg reads about twice the report's Base upside

- **Where:** `scripts/shortlist.py` `buy_proxy`, the PBR leg of the BUY proxy (methodology section 7): own 5-year PBR P90 ÷ current PBR.
- **Seen:** every Tier A name reported under the 1.5 rules binds on this leg. For the first three, each proxy runs 14 to 19 points above the report's Base upside; 6139 matches its Base. The proxies below are recomputed with the 1.5 rules from each report's own `data_{code}.json`, at its report close.

  | Code | Report date | Proxy | Report Base | Base implied PBR | PBR P75 | P75 leg |
  | --- | --- | --- | --- | --- | --- | --- |
  | 6782 | 2026-11-30 | +46.2 | +27.4 (買進) | 5.14x | 4.99x | +23.8 |
  | 6811 | 2026-12-04 | +35.3 | +18.8 (買進) | 5.55x | 5.72x | +22.5 |
  | 3570 | 2026-12-04 | +27.2 | +13.5 (中立) | 3.08x | 3.15x | +15.8 |
  | 9933 | 2026-11-27 | +10.6 | +12.6 (中立) | 2.24x | 2.02x | +1.5 |
  | 6139 | 2026-12-07 | +52.4 | +51.3 (買進) | 8.23x | 6.12x | +12.5 |

  - 9933 is not Tier A under the 1.5 rules: CB dilution put it at −2.7% in w49. Its Base sits above the PBR P90 (2.20x) on a written basis.
  - 6139 had a ROE step-up: from the 2022 earnings trough to about 53% TTM (EPS 54.42 ÷ BVPS 102.6). Its 5-year PBR runs from P10 0.87x to P90 8.29x, so the P75 of 6.12x still reflects the low-ROE years. Its Base implied PBR sits at the P90, not the P75.
- **Cause:** the P90 is the ceiling a report's Base may reach without a written basis (`tw-equity-report` methodology section 6), not where the Base lands. Three of the first four Base cases imply a PBR within 3% of the P75. After an ROE step-up, the P75 is stale and the Base lands near the P90.
- **Effect:** the tier still picks well: 3 of the 4 names reported under 1.5 rated 買進, and 3570 missed the 15% BUY line by 1.5 points, a gap the next session's close (171.5 on 2026-12-07) erased. The proxy value misleads, though: for names with a stable ROE, read as Base upside, it is about double, so it ranks names near the line too high.
- **Tried:** a PBR P75 leg, min(PER leg, PBR P75 ÷ current PBR).
  - Against the three 1.5 reports, the error falls from 13.7–18.8 points to 2.3–3.7. 9933 falls to +1.5, 11 points under its Base, still outside Tier A.
  - On w49, Tier A goes from 10 names to 8: 6139 (+39.8 to +3.2) and 8415 (+19.3 to +1.2) drop out, and 2345 falls from +52.5 to +27.5.
  - Version 1.3 compared P75 on w48, when only 9933 had a report, and kept P90 because it mirrors an existing report rule.
  - The 2026-12-08 6139 report refutes it. At P90 the error is +1.1 points; at P75 it is −38.8. The P75 leg's +12.5 falls under the 15.0 Tier A line, so it would drop a name rated 買進 at +51.3.
    - The P75 target is 9.7x the Base EPS, below the stock's own 5-year PER P10 of 10.79x.
    - The P90 match is partly by construction: the Base of 844 sits just under the P90 ceiling of 851 (8.29x × BVPS 102.6). The report chose 13.0x on PER grounds, though: just above the P25, below the peer median.
  - Across six reports (this table plus 3617 on the PER leg), the mean absolute error against the report Base is 12.6 points on the 1.5 rules, 13.8 with the P75 leg alone, 7.6 with the M25 fix alone, and 11.2 with both.
- **Also seen:** the NTM core-baseline EPS overstates lumpy project or license revenue. The reports' Base EPS was 0.69 × `ntm_eps` for 6811 (system integration) and 0.84 × for 3570 (software resale), against 0.90 for 6782 and 0.92 for 9933. The PBR leg bound for both names, so the gap did not reach the proxy; on a `per_p50` name it adds to M25. `ntm_eps` is a shared `tw-equity-report` metric, so a fix there changes every report.
- **Decide:** in mid to late 2027-01, with I4 and D1 (the user chose this on 2026-12-08). Until then, read a `pbr_p90` proxy at about half to 60% of its value, unless the name's ROE stepped up (6139). Add a row to the table for each new report on a `pbr_p90` name.
- **Fix:** do not adopt the P75 leg; 6139 refuted it on 2026-12-08. Keep the P90 leg. In 2027-01, consider the M25 fix alone. With six reports, add no further rule for this leg.
