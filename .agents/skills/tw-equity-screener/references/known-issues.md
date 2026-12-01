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
1. Three or four weekly runs on methodology 1.5, so its copy rules (M15), cache prune (M19), and conversion prices after resets (M23) meet live data before the next change. The same runs gather evidence for M25.
2. I4 and D1 together, before the Lunar New Year break.
   - By then the w48 to w51 cohorts have matured 4-week outcomes, so D1's rank IC can be checked on real data.
   - Both read the forward outcomes, so their format is designed once.
   - Waiting loses nothing: every week's `scores.csv` is committed, and `forward.csv` keeps every entry close.
   - Finish D1 by about 2027-04, which leaves a month before the week-26 review. That review can judge only the 4-week (about 22 cohorts) and 13-week horizons.

## Index

| ID | Area | Summary | Priority | Changes output |
| --- | --- | --- | --- | --- |
| I4 | forward stats | Only cohorts inside the 270-date panel are priced. | deadline | yes |
| D1 | validation | There is no measure of each group's forward contribution. | deadline | no (new tool) |
| M25 | BUY proxy | The PER leg's 5-year P50 can overstate upside after an earnings step-up. | watch | yes |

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

## Watching

These have one example so far. Gather evidence before deciding on a fix.

### M25. The PER leg's 5-year P50 can overstate upside after an earnings step-up

- **Where:** `scripts/shortlist.py`, the PER leg of the BUY proxy (methodology section 7): NTM EPS ÷ (1 + CB dilution) × own 5-year PER P50 ÷ close.
- **Seen:** 6782 in week 2026-w48, on methodology 1.0.
  - Its 5-year PER P50 was 20.37x. The yearly medians of weekly samples were 30.34x (2022), 28.67x (2023), and 37.63x (2024), from the listing years and lower earnings, then 17.13x (2025) and 14.06x (2026).
  - The proxy read +78%. The 2026-11-30 `tw-equity-report` anchored its Base at 17.0x and gave +27.4% (買進).
  - The 1.3 PBR P90 cap alone would bring the proxy to roughly +46% to +48% (PBR P90 5.89x ÷ current PBR about 4.0x).
- **Effect:** for a stock whose earnings rose recently, the PER leg overstates upside. Tier A needs only a proxy above 15.0, so the tier did not change here. The error matters for names near that threshold.
- **Watch:** during the 1.5 runs (w49 to about w52), look for Tier A names whose `proxy_basis` is `per_p50` and whose report upside is far below the proxy, or whose report rates below 買進. BUY conversion in the forward stats covers the second case.
- **Fix if it recurs:** in the PER leg, use the lower of the 5-year P50 and a recent 2-year P50, or a median weighted to recent years.
