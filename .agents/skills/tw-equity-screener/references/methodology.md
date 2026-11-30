# Methodology

`methodology_version`: 1.4

The rules and parameters of the weekly screen. The scripts implement them, and each week's `funnel.json` `params` records the values that week used. Change a rule here and in its script together, with a unit test, under section 10. [J] marks a value set by judgment rather than evidence, as the research document's sections 4 and 5 tag it; each is a candidate for review under the adoption bar.

## 0. Common rules

- **Universe**: every equity (CFICode `ES*`) in the ISIN lists of TWSE (both sections), TPEx, and the Emerging board. A security is keyed `{code}@{listing_date}`; data inside one week is keyed by `code`, which is unique at any one time.
- **One status each**: every master security ends each week in exactly one terminal status (section 3), with a reason where the status has one.
- **Missing is null**: a missing input is null, never zero. There are two exceptions. A stock absent from T86 or the TPEx institutional table had no institutional flow that day. `adv20` counts a date without a trade as 0.
- **Point in time**:
  - A quarterly season is used only on or after its deadline: Q1 May 15, Q2 Aug 14, Q3 Nov 14, and Q4 Mar 31 of the next year. The run reads the 9 latest due seasons.
  - The market's latest revenue month is the previous month from the 11th on, and the month before that until then. The run reads the 25 months up to it.
  - Corporate-action tables are read by calendar month. A month is cached for good once it ended before the fetch date (today, not `asof`), and only events dated on or before `asof` adjust a return.
  - A run reads only what was fetched by its cutoff: the day before the first trading date after `asof`, or today when the calendar lists none. The one exception is below.
  - The ISIN lists and snapshot tables answer only the current state. A live run on or before its cutoff fetches today's copy. Any other run reads the newest copy fetched between `asof` and the cutoff: a past `asof`, which exits 4 without one, and a live run whose `asof` stepped back past an incomplete date (a Monday run before Monday's tables are out writes Friday's week). That live run fetches today's copy only when it has none, the one case where a copy from after the cutoff is read. Without a usable CB snapshot (`convertibles`), the CB dilution is null and EPS stays undiluted.
  - A MOPS page is kept once per fetch date. Only a live run on or before its cutoff fetches one again: a revenue month until the 25th of the next month, and a season until 30 days after its deadline. Otherwise a run reads the newest copy fetched on or before its cutoff, else the oldest copy.
- **Windows**: 270 trading dates of daily tables, with flows and holdings for the latest 30. A calendar date before `asof` that neither board traded (a typhoon closure the calendar still lists) is skipped, never cached, and listed in `funnel.json` `closed_dates`; the next older date takes its place.
- **Units**: percent or percentage points, except `rev_surge` (a z-score) and counts. Revenue and income are in thousand NT$.
- **Shared definitions**, imported through `scripts/shared.py` and never restated here:
  - the trend filter: [`tw-equity-report` methodology](../../tw-equity-report/references/methodology.md) section 2, run on the last 120 dates with a close;
  - the 6-month median revenue YoY (`rev_yoy_med6`): the same file, section 4 (core baseline);
  - the shortlist deep metrics: `fetch.build`, the same file, sections 1 to 5.

## 1. Price history

| Helper | Definition |
|---|---|
| `history_days` | Dates with a close in the trailing run, counted across boards, so a board transfer keeps its history. The run breaks at the first gap of more than 60 consecutive dates without a close. |
| `adv20` | Median traded value over the last 20 dates; a date without a row or a trade counts as 0. |
| `price_rows` | The last 120 dates with a close, in FinMind's row shape, for the trend filter. |
| `week_ends` | The last date of each of the last 13 ISO weeks, the `asof` week included. |
| `adjustment`(i, j) | The product of the stock's corporate-action ratios (reference price ÷ prior close) dated after date i and on or before date j, or 1. The events are ex-rights and ex-dividend dates, capital reductions, and par-value changes ([data-sources](data-sources.md) section 2). An event on a date without a close (a closure, or a day the stock did not trade) takes effect at the stock's next close. |
| `momentum_6_1` | close(i − 21) ÷ close(i − 126) ÷ `adjustment`(i − 126, i − 21) − 1. |

`price_rows` (the trend filter), `adv20`, the price floor, the regime, and forward returns read unadjusted closes. The trend filter matches `tw-equity-report`, whose FinMind prices are unadjusted.

## 2. Raw variables

| Variable | Definition | Needs |
|---|---|---|
| `rev_yoy_med6` | The shared definition (section 0) | |
| `rev_accel` | Mean of the last 3 monthly YoY − mean of the last 12 | 12 consecutive months |
| `rev_surge` | d_t = R_t − R_{t−12}; (d_t − mean(d_{t−12..t−1})) ÷ pstdev(d_{t−12..t−1}); null when that pstdev is 0 | 25 consecutive months |
| `rev3`, `rev3_ly`, `rev_yoy3` | Revenue over the last 3 months; over the same months a year earlier; `rev3 ÷ rev3_ly × 100 − 100` | |
| `opm_ttm` | Σ operating income ÷ Σ revenue × 100 | 4 consecutive quarters |
| `opm_delta_4q` | `opm_ttm` of the last 4 quarters − the same over quarters 5 to 8 back | 8 consecutive quarters |
| `opm_spread_4q` | max − min of the last 4 quarterly operating margins | 4 consecutive quarters |
| `roe_ttm` | TTM EPS ÷ (close ÷ PBR) × 100 | 4 consecutive quarters; PBR > 0 |
| `op_income_recent` | Σ operating income over the latest consecutive quarters, at most 4: the TTM, or fewer for a recent listing (the L2 loss test) | 1 to 4 consecutive quarters ending at the latest, each with operating income |
| `earnings_yield`, `book_yield` | 100 ÷ PER when PER > 0; 100 ÷ PBR when PBR > 0 | The `asof` valuation tables |
| `flow20_pct` | Σ (foreign + investment trust) net shares over the last 20 dates ÷ shares outstanding × 100 | Shares outstanding |
| `trust_days20` | Dates in the last 20 with investment-trust net buying above 0 | |
| `ret13w` | close ÷ close 65 dates earlier ÷ `adjustment` over those dates × 100 − 100 | |
| `persist13` [J] | Of the 13 week-ends, how many put the stock's `momentum_6_1` in the top third: rank ≤ ceil(n ÷ 3) among the full-track stocks with momentum that week | Momentum at all 13 week-ends |
| `one_off` | The latest month has a 備註 note and a YoY above 100% | |

- **Quarters**: income is filed year to date. Q1 is used as filed; a later quarter is YTD(s) − YTD(s − 1) of the same year.
- **Foreign and trust flows**: foreign is foreign investors plus foreign dealers; trust is investment trusts.
- **Shares outstanding**: TWSE 發行股數 from `MI_QFIIS`; TPEx 發行股數 from the quotes.
- **Late filer**: when a stock's latest revenue month is before the market's latest month, every revenue variable (`rev_yoy_med6`, `rev_accel`, `rev_surge`, `rev3`, `rev3_ly`, `rev_yoy3`) is null.
- **Non-general template**: a code that filed on any template other than the general one in the 9 seasons, and is not on the general template in the latest season, is non-general (section 3).

## 3. Funnel (L0 to L5)

Track: `full` for TWSE and TPEx stocks with `history_days` ≥ 120 [J]; every other security, Emerging included, is `watch` (section 8). A young stock enters the full funnel at the first weekly run after it reaches 120 days.

Statuses are evaluated in this order, and the first match is final:

| Layer | Rule | Status (reason) |
|---|---|---|
| Track | Watch track | `watch_track` |
| L1 | Any exclusion tag (below) | `excluded_status` (the tags) |
| L1 | No close on `asof` | `excluded_no_quote` |
| L1 | `adv20` below NT$30,000,000 [J] | `excluded_liquidity` |
| L1 | Close below NT$10 [J] | `excluded_price` |
| L2 | Industry 金融保險業 (excluded in v1) | `excluded_financial` |
| L2 | Non-general template (section 2) | `insufficient_data` (`non_general_template`) |
| L2 | `op_income_recent` unknown (no quarter to test) | `insufficient_data` (`no_income`) |
| L2 | `op_income_recent` ≤ 0 | `excluded_loss` |
| Score | Availability below 0.70 (section 4) | `insufficient_data` (`availability`) |
| L3 | Unfavoured industry, outside the exception lane (section 5) | `excluded_sector` (the industry) |
| L4 | Any group score below −1 [J] | `excluded_floor` (the groups) |
| L4 | Every other scored stock | `ranked` |
| L5 | Shortlisted (section 6) | `shortlist_actionable`, `shortlist_left_watch` |

Status tags, from the snapshots and the quotes:

| Tag | Kind | Source |
|---|---|---|
| `altered_trading` | Exclusion | TWSE `TWT85U`; TPEx `tpex_cmode` AlteredTrading |
| `managed` | Exclusion | TPEx `tpex_cmode` ManagedStock; the TPEx quotes' 管理股票 table |
| `suspended` | Exclusion | TWSE `TWTAWU`, halted on or before `asof` and not resumed by then; TPEx `tpex_cmode` SuspensionOfTrading |
| `disposition` (處置) | Red flag | TWSE `punish`, TPEx `tpex_disposal_information`, while the period ends on or after `asof` |
| `attention` (注意) | Red flag | TWSE `notice`, TPEx `tpex_trading_warning_information` |
| `periodic_auction` | Red flag | TPEx `tpex_cmode` PeriodicTrading or MatchingFrequency |
| `one_off_revenue` | Red flag | `one_off` (section 2) |
| `cash_offering` | Flag | TWSE `TWT48U_ALL`, TPEx `tpex_exright_prepost`: a subscription ratio above 0 and an ex-date on or after `asof` |
| `tib` | Flag | The Taiwan Innovation Board, which v1 includes |
| `exception_lane` | Flag | Passed L3 through the exception lane |

A status row whose date cannot be read counts as in force. Red flags block Tier A (section 7); the other flags only annotate.

## 4. Composite (L4)

Over the stocks that pass L2:

1. Winsorize each variable market-wide at its 5th and 95th percentiles (linear interpolation).
2. Z-score it within its ISIN industry (the label TWSE and TPEx share), with the population standard deviation; a standard deviation of 0 gives 0. An industry with fewer than 5 values uses the market-wide z-score. Clip at ±3.
3. Group score: the member-weighted mean of the available member z-scores, each times its sign.
4. Availability: the sum of the weights of the groups that have a score. Below 0.70, the stock is `insufficient_data`.
5. Composite = 0.8 × Σ (weight × group score) ÷ availability + 0.2 × sector score (section 5).

| Group | Weight [J] | Members (member weight, sign) |
|---|---|---|
| Growth | 0.35 | `rev_yoy_med6` (1, +), `rev_accel` (1, +), `rev_surge` (1, +), `opm_delta_4q` (1, +) |
| Valuation | 0.25 | `earnings_yield` (0.67, +), `book_yield` (0.33, +) |
| Quality | 0.15 | `opm_ttm` (1, +), `opm_spread_4q` (1, −), `roe_ttm` (1, +) |
| Flow | 0.15 | `flow20_pct` (1, +), `trust_days20` (1, +) |
| Persistence | 0.10 | `persist13` (1, +) |

## 5. Sector gate (L3)

Per industry, over its members that pass L2:

| Input | Definition |
|---|---|
| `rev_breadth` | The % of members with `rev_yoy3` above 0, among those with a value |
| `rev_yoy3` | Σ `rev3` ÷ Σ `rev3_ly` × 100 − 100, over the members with both |
| `rel_ret13` | The members' mean `ret13w` − the mean over every stock that passes L2 |
| `trend_breadth` | The % of members passing the trend filter |

- The sector score is the mean of the four inputs' z-scores across the industries with at least 5 members (population standard deviation; a null input is skipped). An industry with fewer than 5 members scores 0 and is never unfavoured.
- The lowest floor(count ÷ 3) of those industries by score are unfavoured [J]; ties break by industry name.
- **Exception lane**: a stock in an unfavoured industry passes when its composite ranks within the top ceil(5% × scored stocks) market-wide [J], flagged `exception_lane`. The rest are `excluded_sector`.

## 6. Ranking and shortlist (L4 and L5)

- `ranked` stocks are ordered by composite, ties by code; `rank` counts from 1. `rank_trend` counts separately among the stocks that pass the trend filter and among those that fail it.
- **Actionable**: trend-pass stocks with `rank_trend` ≤ 20, plus last week's actionable stocks still at `rank_trend` ≤ 40 (hysteresis), in `rank_trend` order, cut at 30 [J].
- **Left-side watch (左側觀察)**: the 10 best trend-fail stocks by `rank_trend` [J].
- **Deep metrics**: `fetch.build(code, [], asof)` for every shortlisted stock, cached whole at `finmind/{asof}/{code}.json` under the raw cache root. The row keeps the close, PER P50 and current percentile, PBR current value, P90, and current percentile, NTM core baseline EPS with its `applicable` and `high_volatility` flags, cash conversion, the institutional cost zone, and gaps.
- **Revenue note**: `revenue_note` holds the latest revenue month and its 備註 note, when it has one, for the weekly review.

## 7. BUY proxy and tiers (L6)

- **BUY proxy** = (min(PER leg, PBR leg) − 1) × 100.
  - **PER leg** = NTM core baseline EPS ÷ (1 + CB dilution) × own 5-year PER P50 ÷ close. The NTM EPS applies the 6-month YoY median capped to ±50% (`tw-equity-report` methodology section 4).
  - **CB dilution** (`cb_dilution_pct` ÷ 100) = Σ outstanding amount ÷ conversion price over the stock's NT$ convertible bonds whose conversion price is below the close and whose conversion period has not ended before `asof`, divided by shares outstanding. It is 0 when the snapshot lists no NT$ bond for the stock; otherwise it is null when the close or the shares are missing. It is also null for every stock when the CB snapshot is missing, empty, unreadable, or its fetch failed. A null dilution leaves EPS undiluted and adds a gap. The conversion price is the one in effect on `asof`, from MOPS t120sg06: the latest price change (listing, anti-dilution adjustment, or reset) dated on or before `asof`. Prices are looked up only for the shortlisted stocks' bonds still convertible on `asof`. A bond MOPS gives no price for keeps the snapshot's conversion price at issuance, and its stock gets a gap.
  - **PBR leg** = own 5-year PBR P90 ÷ current PBR, undiluted. It mirrors the implied cross-multiple check in `tw-equity-report` methodology section 6, where a Base case above the other band's P90 needs a written basis that a script cannot supply.
  - `proxy_basis` names the binding leg: `pbr_p90` when the PBR leg is strictly lower, else `per_p50`.
  - The proxy and its basis are null unless the core baseline is applicable and all five inputs (EPS, PER P50, close, current PBR, PBR P90) are positive.
- **Tier A**: actionable, passes the trend filter, has no red flag, and has a BUY proxy above 15.0 [J], mirroring `tw-equity-report`'s BUY rule. **Tier B**: every other shortlisted stock.

## 8. Watch track and regime

- **Upcoming listings**: TWSE `applylistingLocal` and TPEx `tpex_esb_applicant_companies` rows applied within the last 365 days whose listing date is on or after `asof`, or not set; sorted by listing date (unset last), then application date.
- **Recent listings**: watch-track TWSE and TPEx stocks listed within 365 days of `asof`, with `history_days`, `days_to_full` = 120 − `history_days`, and the first-five-day window from `TWT88U` or `tpex_ipo_no_limit`. An older watch-track stock, such as one back from a long suspension or a holding company formed by share swap, is left out; the run prints its code.
- **Emerging standouts**: Emerging stocks with `rev_yoy_med6` ≥ 20.0 and each of the last 3 monthly YoY above 0 [J], shown with their Emerging quote (average, last, volume, applying status).
- **Regime flag**, on the TAIEX close from the TWSE quotes:
  - It reports the close, MA60, the MA60 change over 5 dates, and `ret12m`, the return against the close 250 dates back. `above_ma60` is close > MA60.
  - `transition` is true when `above_ma60`, or the sign of `ret12m`, changed within the last 20 dates; `reasons` names `ma60_cross` or `ret12m_sign`.
  - With fewer than 270 closes, `transition` is null and `reasons` is `insufficient_history`.
  - The flag annotates the page and never blocks the shortlist.

## 9. Week over week and forward tracking

- **Universe events**: listings, new keys, exits, transfers, renames, and reused codes. A code that changed market is one event, not an exit plus a new key: a **listing** when it left the Emerging board for TWSE or TPEx (how most IPOs list), else a **transfer**. A new key is a code that was absent last week, mostly a new Emerging registration. Status changes are tag changes against the previous week's `universe.csv`.
- **Invariants**: the statuses sum to the master count, and the master count moved by new listings minus exits. A failure exits 1 before anything is written.
- **Diff**: entries; exits with a reason (`rank_out`, `trend_failed`, the new status, or `delisted`); rank and composite deltas; streaks; and each shortlisted code's latest `tw-equity-report`. Everything compares against the latest earlier week folder. When that folder is not the ISO week just before, the skipped week breaks every streak, which restarts at 1.
- **Forward tracking**: `forward.csv` records each week's Tier A and actionable lists with their `asof` closes. For each list and each fully elapsed horizon of 4, 13, 26, and 52 weeks, `forward_stats` reports:
  - `weeks` (cohorts) and `names` (name observations, pooled);
  - `hit_rate`, the % of observations beating the TAIEX;
  - `median_excess_taiex`, and `median_excess_ew` against the equal-weight L1 universe of the cohort's week;
  - `turnover`, the mean weekly share of names replaced.
- **Forward pricing**: a close missing on the horizon date falls back to the latest earlier close. A cohort whose TAIEX close at either end lies outside the 270-date panel is skipped, so the 52-week row covers only cohorts inside it. Returns use unadjusted closes and exclude costs and dividends.
- **BUY conversion**, the primary metric: the share of covered Tier A stays whose report rated 買進 with an action other than 左側觀察. A stay is a run of consecutive recorded weeks in Tier A, so a name counts once per stay, however long. Its report is the first `tw-equity-report` dated on or after the stay's first `asof` and before the same code's next stay; a later report never rewrites it. A stay with no such report is not counted.

## 10. Change control and adoption bar

- Every rule change bumps `methodology_version` (`METHODOLOGY_VERSION` in `scripts/history.py`, stamped on every week file) and adds a changelog line with its reason. Record every variant tried, adopted or not, since an unrecorded search overfits.
- A new factor or threshold is adopted only when a point-in-time backtest gives it a t-statistic above 3 (Harvey, Liu and Zhu, 2016). When several variants are compared, also estimate the probability of backtest overfitting (PBO) by combinatorially symmetric cross-validation, and reject a variant whose PBO is above 0.05 (Bailey et al., 2017).
- Expect about half of a published premium to survive. Judge the results against the base rate that most screens fail to beat their benchmark.
- Review the persistence group first. If its forward contribution is not positive after 26 weeks, propose removing it.

## Changelog

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-11-24 | First version, from the research document of 2026-11-23 (sections 4 and 5). |
| 1.1 | 2026-11-29 | BUY conversion counts each Tier A stay once and keeps its first report (known issue M12). Version 1.0 counted every (week, code) row and used only each code's newest report. |
| 1.2 | 2026-11-30 | An Emerging-to-listed move is a listing, not a transfer (known issue M2), and a skipped week restarts every streak (M16). Version 1.1 counted most IPOs as transfers and carried streaks across a missing week. |
| 1.3 | 2026-11-30 | The BUY proxy takes the lower of the PER P50 leg and a PBR P90 leg (PBR P90 ÷ current PBR), mirroring the implied cross-multiple check in tw-equity-report methodology section 6 (known issue M22). The PER leg's NTM EPS is divided by 1 + the in-the-money CB share fraction, taken at the conversion price at issuance (known issue M23 tracks the gap). Variants compared on w48: PBR P90 (adopted; 9933 +10.6% against its report's Base +12.6%), PBR P75 (9933 +1.5%, 2618 +15.6%), the industry median PER (9933 +46.3%, 3293 +4.7%), and the PER P50 of days at a similar implied ROE (6782 +166% on 12 days). The cap mirrors an existing report rule rather than adding a factor, so the adoption bar does not apply. Version 1.2 used the PER P50 alone. |
| 1.3 | 2026-11-30 | Price returns divide out corporate actions (known issue M6). momentum_6_1 (so persist13) and ret13w (so rel_ret13) divide by the product of reference price ÷ prior close over the ex-rights and ex-dividend dates, capital reductions, and par-value changes inside their window, from TWT49U, TWTAUU, exDailyQ, revivt, and FinMind TaiwanStockParValueChange. Rejected: close − 漲跌價差 (the TWSE quotes print X and 0.00 on ex-days, and TPEx prints text), and flagging names with an event (69% of full-track stocks had one in the w48 momentum window). The trend filter, adv20, the price floor, the regime, and forward returns stay unadjusted. A data correction, not a new factor. Version 1.2 used unadjusted closes. |
| 1.4 | 2026-11-30 | The NTM and CY core baseline apply the 6-month revenue YoY median capped to ±50% (known issue M21; `tw-equity-report` `metrics.GROWTH_CAP_PCT`). Version 1.3 applied the full median, so after a multi-fold ramp the TTM revenue, which already holds most of it, was grown by it again: in week 2026-w48, 5289 had a median of 606% and an NTM EPS of 2,032 against a close of 784. Only names above the high-volatility threshold change, and the PBR P90 leg already capped most of them. Deep metrics cached under `finmind/{asof}/` keep the NTM EPS they were built with, so a rerun of an earlier week changes only if that folder is fetched again. |
| 1.4 | 2026-11-30 | Recent listings keep only stocks listed within 365 days of `asof` (known issue M7). Version 1.3 listed every watch-track TWSE or TPEx stock, so week 2026-w48 showed 1780 (listed 2010), 6236 (2003), 3718 (1999), and 4804 (2015, suspended, no history) as new listings. Statuses, scores, and lists do not change. |
| 1.4 | 2026-11-30 | Cached copies are keyed by fetch date (known issue M15). Version 1.3 kept the ISIN lists and snapshots under `asof` and refreshed MOPS pages while `asof` was inside the refresh window, so a rerun of an old week fetched today's MOPS pages, and a weekday-morning live run stored today's lists under the previous trading day. A past week, and a live run whose `asof` stepped back to it, now reads only copies fetched before its next session. Copies from earlier versions stay readable: an ISIN list or snapshot under its `asof`, and a MOPS page without a fetch date as its oldest copy. |
| 1.5 | 2026-11-30 | CB dilution uses the conversion price in effect on `asof`, from MOPS t120sg06, instead of the price at issuance in TPEx `bond_ISSBD5_data` (known issue M23). Resets and anti-dilution adjustments lower the price, so version 1.4 understated the dilution and could count a bond as out of the money after its reset price fell below the close: 99332 中鼎二 went from 51.80 at issuance to 43.60 on 2026-09-14, so 9933's dilution rises from about 12.0% to about 14.3%, and 25283 皇普三 went from 46.40 to 34.90. A bond MOPS gives no price for keeps the price at issuance, with a gap. |
