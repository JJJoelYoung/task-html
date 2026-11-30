# Known Issues

Open defects and gaps in `tw-equity-screener`, kept here so they can be scheduled and fixed. They come from the final code review of 2026-11-25 (commits `ab378ab..fbca79a`) and later work; M23 comes from methodology 1.3, and M24 from the methodology 1.4 verification. Everything below is still open.

**Using this file:**
- Each entry names the function, not a line number, because line numbers drift.
- "Changes output: yes" means the fix changes scores, lists, or statistics. Such a fix needs the user's approval, a `METHODOLOGY_VERSION` bump in `scripts/history.py`, and a changelog line in [methodology.md](methodology.md) (SKILL.md, Rules).
- When an issue is fixed, delete its entry and give the commit in the changelog or the commit message. When a new one is found, add it with the next free number.

## Deadlines and plan

| ID | Planned | Due | Why |
| --- | --- | --- | --- |
| M24 | before the 2026-12-06 scheduled run, if possible | none | A scheduled run that meets an exchange block ends with a traceback. |
| I4 | mid to late 2027-01, with D1 | before about 2027-11 (week 52) | Forward stats turn into a rolling window of about 56 weeks. |
| D1 | mid to late 2027-01, with I4 | before about 2027-05 (week 26) | The persistence-group review in methodology section 10 needs a way to measure it. |

Planned order (set 2026-11-30):
1. M24, a small fix that changes no output.
2. Three or four weekly runs on methodology 1.4, so its copy rules (M15) and cache prune (M19) meet live data before the next change.
3. I4 and D1 together, before the Lunar New Year break.
   - By then the w48 to w51 cohorts have matured 4-week outcomes, so D1's rank IC can be checked on real data.
   - Both read the forward outcomes, so their format is designed once.
   - Waiting loses nothing: every week's `scores.csv` is committed, and `forward.csv` keeps every entry close.
   - Finish D1 by about 2027-04, which leaves a month before the week-26 review. That review can judge only the 4-week (about 22 cohorts) and 13-week horizons.
4. M23 waits for a free source of the current conversion price.

## Index

| ID | Area | Summary | Priority | Changes output |
| --- | --- | --- | --- | --- |
| I4 | forward stats | Only cohorts inside the 270-date panel are priced. | deadline | yes |
| D1 | validation | There is no measure of each group's forward contribution. | deadline | no (new tool) |
| M23 | BUY proxy | CB dilution uses the conversion price at issuance. | normal | yes |
| M24 | run | A network failure ends the run with a traceback. | normal | no |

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

### M23. CB dilution uses the conversion price at issuance

- **Where:** `scripts/snapshots.py` `parse_convertibles`, which reads TPEx `bond_ISSBD5_data`, and `scripts/shortlist.py` `cb_dilution`.
- **Effect:** the snapshot carries only the conversion price at issuance, and a downward reset lowers the real price. So the dilution is understated, and a bond whose reset price is below the close but whose issuance price is above it counts as out of the money. At w48, 9933 中鼎二 (99332) showed 51.80 at issuance, against 43.6 in its `tw-equity-report` run of 2026-11-28. That gives about 12.0% dilution instead of about 14%.
- **Fix:** take the current price from a free source once one is found and checked, such as the TPEx bond pages or MOPS. FinMind's CB datasets need the Backer tier.

### M24. A network failure ends the run with a traceback

- **Where:** `scripts/run.py` `main` catches `NoDataError`, `ThrottledError`, `QuotaError`, `NotPublishedError`, and `SnapshotMissing`, but no network error. `scripts/cache.py` `Fetcher._request` re-raises an `HTTPError` below 500 at once, and any other network error after its retries.
- **Effect:** when an exchange refuses the connection, the run exits 1 with a Python traceback and no message saying what to do. The week is not written, so exit 1 is not wrong, but SKILL's exit-1 row describes an invariant or layout failure. On 2026-11-30 at about 21:25, TWSE answered `resolve_asof` with HTTP 307 and no `Location` header, and a later probe got `RemoteDisconnected`. A scheduled run that meets such a block ends this way.
- **Fix:** catch the network errors `Fetcher` retries, and `HTTPError`, in `main`. Print the source and the error with "rerun later, and the cache resumes", and give it an exit code and SKILL row that say so (exit 3, as for a MOPS throttle, fits).
