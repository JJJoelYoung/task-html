# Data Sources

Every endpoint the screen reads, and how it reads each one. `scripts/cache.py` fetches the exchange, OpenAPI, ISIN, and MOPS sources; FinMind goes through `tw-equity-report/scripts/finmind_client.py`. Field names are the sources' own labels.

## 0. Fetch rules

- Requests to `twse.com.tw`, `tpex.org.tw`, `mopsov.twse.com.tw`, and `isin.twse.com.tw` are spaced at least 3 s apart, sent with User-Agent `Mozilla/5.0 (compatible; tw-equity-screener)`, and time out after 60 s. A network error or HTTP 5xx is retried 3 times, after 10, 30, and 90 s.
- A network error left after those retries, any other HTTP error, or a FinMind network error ends the run with exit 3 and `network error on {source}/{key}: {url}: {error}; rerun later, and the cache resumes` (FinMind errors name no page). The run had written nothing, and everything fetched stays cached. Three sources do not end the run: the optional CB snapshot is skipped, a MOPS page with an older copy falls back to it, and a CB conversion price falls back to its copy or to the price at issuance (section 5).
- TLS uses Python's default context, except that `mopsov.twse.com.tw` also gets the cipher `AES256-GCM-SHA384` (`EXTRA_CIPHER_HOSTS` in `scripts/cache.py`); certificates and host names are always verified.
- The raw cache is `raw/{source}/{key}.gz` under `TW_SCREENER_CACHE`, or under `~/.cache/tw-equity-screener` when that is unset. It is never committed.
- After each live run, `scripts/prune.py` deletes what no rerun of the last 13 weeks (`KEEP_WEEKS`) reads, and the run prints `cache prune: {files} files, {MB} MB`. An `--asof` run never prunes. A source without a rule below is never touched.
  - Daily tables (the seven `ASOF_TABLES` sources): the newest 270 + 5 × 13 = 335 dates per source, the panel of a rerun 13 weeks back, plus every `asof` in `forward.csv`, whose forward returns start there. Quote tables take most of the cache, about 400 KB a date.
  - ISIN lists, OpenAPI snapshots, and `finmind/{asof}/` folders: those from the last 91 days, since a rerun reads only copies from its own week.
  - MOPS pages, CB conversion prices included: per page, every copy fetched in the last 91 days plus the newest one before them, which is the copy a rerun 13 weeks back reads.
  - Corporate-action months: a final month that ended before the oldest kept daily date goes, since no kept panel date reaches it. A `-partial` month is never deleted.
- A response is cached only after it validates. A holiday, an unpublished date, or a block page fails validation, raises `NoDataError` (exit 3), and is never cached.
- A cached response is served without a request, except for the MOPS rows marked as refreshed and the partial corporate-action months (section 2).
- A MOPS page is cached as `{key}@{fetch date}`, one copy per fetch date. A live run on or before its cutoff fetches a page again inside its refresh window (section 5). Otherwise a run reads the newest copy fetched on or before its cutoff, else the oldest copy, and fetches only when no copy exists. A copy cached before methodology 1.4 is keyed `{key}` alone and counts as the oldest. CB conversion prices instead read their newest copy of any fetch date, since their rows carry effective dates (section 5).
- A run reads only copies fetched by its cutoff: the day before the first trading date after `asof`, or today when the calendar lists none.
- The ISIN and OpenAPI sources answer only the current state. A live run on or before its cutoff fetches them again and caches them under today's date. A past `asof` reads the newest copy fetched between `asof` and the cutoff, and exits 4 without one. So does a live run whose `asof` stepped back past an incomplete date (a Monday run before Monday's tables are out), except that with no such copy it fetches today's. A copy cached before methodology 1.4 is keyed by its run's `asof`, which lies in that range. The exception is the optional `convertibles` snapshot: when it is missing for a past `asof`, empty, unreadable, or its fetch fails, the run goes on with undiluted EPS and a gap.

## 1. Exchange daily tables (by date)

All are GET requests answering UTF-8 JSON. In the URLs, `{ymd}` is `YYYYMMDD`, `{y}/{m}/{d}` is the Gregorian date, and `{roc}` is the ROC year (Gregorian − 1911).

| Source (cache key) | URL | Validation | Fields used |
|---|---|---|---|
| TWSE quotes (`twse_quotes/{date}`) | `https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX?date={ymd}&type=ALLBUT0999&response=json` | `stat` is `OK`, and `data` or a table has rows | Table `每日收盤行情`: 證券代號, 開盤價, 最高價, 最低價, 收盤價, 成交股數, 成交金額. The first table's 發行量加權股價指數 row: 收盤指數 (the TAIEX) |
| TPEx quotes (`tpex_quotes/{date}`) | `https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes?date={y}/{m}/{d}&id=&response=json` | `stat` is `ok` in any case, and the first table has rows | Tables `上櫃股票行情` and `管理股票`: 代號, 開盤, 最高, 最低, 收盤, 成交股數, 成交金額(元), 發行股數 |
| TWSE institutional (`twse_t86/{date}`) | `https://www.twse.com.tw/rwd/zh/fund/T86?date={ymd}&selectType=ALLBUT0999&response=json` | As TWSE quotes | 證券代號. Foreign = 外陸資買賣超股數(不含外資自營商) + 外資自營商買賣超股數; trust = 投信買賣超股數; dealer = 自營商買賣超股數 |
| TPEx institutional (`tpex_insti/{date}`) | `https://www.tpex.org.tw/www/zh-tw/insti/dailyTrade?type=Daily&sect=EW&date={y}/{m}/{d}&response=json` | As TPEx quotes | By position in the first table, since its field names repeat: cell 0 code, 10 foreign (dealers included), 13 trust, 22 dealer total, 23 three-institution total. A row whose cell 23 is not cells 10 + 13 + 22 stops the run as a layout change |
| TWSE foreign holding (`twse_qfiis/{date}`) | `https://www.twse.com.tw/rwd/zh/fund/MI_QFIIS?date={ymd}&selectType=ALLBUT0999&response=json` | As TWSE quotes | 證券代號, 發行股數, 全體外資及陸資持股比率 |
| TWSE valuation (`twse_per/{date}`) | `https://www.twse.com.tw/rwd/zh/afterTrading/BWIBBU_d?date={ymd}&selectType=ALL&response=json` | As TWSE quotes, and `date` equals `{ymd}` | 證券代號, 本益比, 股價淨值比, 殖利率(%) |
| TPEx valuation (`tpex_per/{date}`) | `https://www.tpex.org.tw/web/stock/aftertrading/peratio_analysis/pera_result.php?l=zh-tw&o=json&d={roc}/{m}/{d}` | As TPEx quotes, and `date` equals `{ymd}` | The first table: 股票代號, 本益比, 股價淨值比, 殖利率(%) |

Quotes are fetched for the last 270 trading dates, the institutional and holding tables for the last 30, and valuation for `asof` only. A cell is a number once commas and spaces are stripped; `--`, `N/A`, and other text read as null.

## 2. Corporate-action tables (by month)

`scripts/corporate.py` reads four date-range tables, one request per table and calendar month, from the first panel date's month to `asof`'s. All are GET requests answering UTF-8 JSON. `{a}` and `{b}` are the span's first and last dates. Columns name the date, code, prior close, and reference fields, in that order.

| Source | URL | Valid when | Fields |
|---|---|---|---|
| `twse_twt49u` | `https://www.twse.com.tw/rwd/zh/exRight/TWT49U?startDate={a:YYYYMMDD}&endDate={b:YYYYMMDD}&response=json` | `stat` is `OK`, `strDate` and `endDate` equal the request, and the fields are present. For a partial month only, `stat` `很抱歉，沒有符合條件的資料!` (no rows) is also valid. | 資料日期, 股票代號, 除權息前收盤價, 除權息參考價 |
| `twse_twtauu` | `https://www.twse.com.tw/rwd/zh/reducation/TWTAUU?startDate={a:YYYYMMDD}&endDate={b:YYYYMMDD}&response=json` | As TWT49U, but the no-data answer is valid for any month | 恢復買賣日期, 股票代號, 停止買賣前收盤價格, 恢復買賣參考價. A positive 除權參考價 replaces the reference. |
| `tpex_exdailyq` | `https://www.tpex.org.tw/web/stock/exright/dailyquo/exDailyQ_result.php?l=zh-tw&d={a:ROC yyy/mm/dd}&ed={b:ROC yyy/mm/dd}&o=json` | `stat` is `ok` in any case, `date` equals `{a:YYYYMMDD}~{b:YYYYMMDD}`, and the first table has the fields. A final month must have rows. | 除權息日期, 代號, 除權息前收盤價, 除權息參考價 |
| `tpex_revivt` | `https://www.tpex.org.tw/www/zh-tw/bulletin/revivt?startDate={a:YYYY/MM/DD}&endDate={b:YYYY/MM/DD}&response=json` | As exDailyQ, but an empty month is valid | 恢復買賣日期, 股票代號, 最後交易日之收盤價格, 減資恢復買賣開始日參考價格. A positive 除權參考價 replaces the reference. |

- **Months**: a month whose last day is before the fetch date (today, not `asof`) is final, cached at `{source}/{YYYY-MM}`, and never fetched again. The month holding the fetch date is partial: it is requested up to the fetch date, cached at `{source}/{YYYY-MM}-partial`, and fetched again by every run.
- **Non-empty rule**: TWT49U and exDailyQ list ETF distributions, so every past month had rows (TWT49U 40 to 425 a month, exDailyQ 50 to 318, over 2025-10 to 2026-11). An empty final month of either therefore means the table changed or was blocked: it fails validation (exit 3) and is not cached. TWTAUU and revivt, by contrast, were empty in 5 and 3 of those 14 months.
- **Echo**: the date echo catches a parameter the server ignored. It covers every TPEx answer, and every TWSE answer that has rows.
- **Ratio**: each event's ratio is the reference price ÷ the prior close. Rows whose date cannot be read, or whose prices are missing or not positive, are skipped. Par-value changes come from FinMind `TaiwanStockParValueChange` (section 6).
- **One event per code and date**: a reduction table wins over a par-value change, which wins over an ex-rights table; each drop is printed. No two sources listed the same code on the same date over 2025-10-17 to 2026-11-27.
- Only events dated on or before `asof` are returned. They adjust the momentum and 13-week returns (methodology section 1).

## 3. OpenAPI snapshots (current state only)

GET requests answering UTF-8 JSON; a response validates when it is a JSON list. The cache key is `{name}/{fetch date}` (`{name}/{asof}` before methodology 1.4). TWSE paths are under `https://openapi.twse.com.tw/v1/` and TPEx paths under `https://www.tpex.org.tw/openapi/v1/`.

| Name | Path | Fields used | Use |
|---|---|---|---|
| `TWT85U` | `exchangeReport/TWT85U` | Code | `altered_trading` |
| `TWTAWU` | `exchangeReport/TWTAWU` | Code, TradingHaltDate, TradingResumptionDate | `suspended` |
| `punish` | `announcement/punish` | Code, DispositionPeriod | `disposition` |
| `notice` | `announcement/notice` | Code | `attention` |
| `TWT48U_ALL` | `exchangeReport/TWT48U_ALL` | Code, Date, SubscriptionRatio | `cash_offering` |
| `applylistingLocal` | `company/applylistingLocal` | By position: 1 code, 2 name, 3 application date, 9 listing date, 11 price | Upcoming listings |
| `TWT88U` | `exchangeReport/TWT88U` | SecurCode, 1stTradingDate, 5thTradingDate, PriceUnderwritten | First five trading days |
| `suspendListing` | `company/suspendListingCsvAndHtml` | Code, DelistingDate | Delisting dates |
| `cmode` | `tpex_cmode` | SecuritiesCompanyCode, AlteredTrading, ManagedStock, SuspensionOfTrading, PeriodicTrading, MatchingFrequency | `altered_trading`, `managed`, `suspended`, `periodic_auction` |
| `disposal` | `tpex_disposal_information` | SecuritiesCompanyCode, DispositionPeriod | `disposition` |
| `warning` | `tpex_trading_warning_information` | SecuritiesCompanyCode | `attention` |
| `exright` | `tpex_exright_prepost` | SecuritiesCompanyCode, ExRrightsExDividendDate, SubscriptionRatioToNewSharesIssued | `cash_offering` |
| `applicants` | `tpex_esb_applicant_companies` | SecuritiesCompanyCode, CompanyName, Date, ListingDate, OfferingPrice | Upcoming listings |
| `ipo_no_limit` | `tpex_ipo_no_limit` | SecuritiesCompanyCode, StartDateForStabilizationOperation, EndDateForStabilizationOperation, UnderwritingPrice | First five trading days |
| `esb_quotes` | `tpex_esb_latest_statistics` | SecuritiesCompanyCode, Average, LatestPrice, TransactionVolume, ApplyingStatus | Emerging quotes |
| `convertibles` | `bond_ISSBD5_data` | IssuerCode, BondCode, Currency, OutstandingAmount, Conversion/ExchangePriceAtIssuance, Conversion/ExchangePeriodEndDate | CB dilution (methodology section 7), whose conversion price comes from MOPS (section 5) when it has one. Optional (`OPTIONAL` in `scripts/snapshots.py`). It covers TWSE issuers too, since every Taiwan CB trades on TPEx. OutstandingAmount is in NT$; rows in another currency or without a positive amount and price are skipped. An empty list fails validation, so it is never cached. |

Dates arrive as ROC (`1151120`, `115/11/20`) or Gregorian (`20261029`), and periods as `start～end` or `start~end`. A date that cannot be read leaves the status in force.

## 4. ISIN security master (current state only)

| Source (cache key) | URL | Encoding | Validation | Fields used |
|---|---|---|---|---|
| ISIN list (`isin{mode}/{fetch date}`; `{asof}` before methodology 1.4) | `https://isin.twse.com.tw/isin/C_public.jsp?strMode={mode}`, with mode 2 for TWSE, 4 for TPEx, and 5 for Emerging | cp950 | The page has a `<table` | Cells: 0 有價證券代號及名稱 (the code, then the name after the first space), 1 ISIN, 2 上市日, 3 市場別, 4 產業別, 5 CFICode. A row counts when its ISIN matches `^[A-Z]{2}[A-Z0-9]{9}[0-9]$` and its CFICode starts with `ES` |

市場別 sets the market and board: 上市 is TWSE main, 上市臺灣創新板 is TWSE `tib`, 上櫃 is TPEx, and 興櫃 is Emerging. Any other value stops the run.

## 5. MOPS revenue, income, and CB conversion prices

| Source (cache key) | Request | Encoding | Validation | Fields used | Refreshed |
|---|---|---|---|---|---|
| Monthly revenue (`rev_{board}_{kind}/{YYYY-MM}@{fetch date}`) | GET `https://mopsov.twse.com.tw/nas/t21/{board}/t21sc03_{roc}_{month}_{kind}.html`: board `sii`, `otc`, or `rotc`; kind 0 or 1; the month not zero-padded | cp950 | 公司代號 appears once tags are stripped | Rows of 11 cells whose code matches `^[0-9A-Z]{4,6}$`: 0 code, 1 name (a trailing `*` stripped), 2 the month's revenue, 4 the same month a year earlier, 6 YoY %, 10 備註. The industry comes from the `產業別：` rows | By a live run on or before its cutoff, until the 25th of the next month |
| Quarterly income (`inc_{board}/{YYYY}-Q{s}@{fetch date}`) | POST `https://mopsov.twse.com.tw/mops/web/ajax_t163sb04` with `encodeURIComponent=1`, `step=1`, `firstin=1`, `off=1`, `isQuery=Y`, `TYPEK={board}`, `year={roc}`, `season=01` to `04`: board `sii` or `otc` | UTF-8 | As revenue | Tables with a 公司代號 header. The general template is a table whose header has all six fields: 營業收入, 營業利益（損失）, 稅前淨利（淨損）, 本期淨利（淨損）, 淨利（淨損）歸屬於母公司業主, 基本每股盈餘（元）. Codes on any other template are kept by code only, including the property insurers, whose table has 營業收入 and 營業利益（損失） but prints 繼續營業單位稅前純益（純損） | By a live run on or before its cutoff, until 30 days after the season's deadline |
| CB conversion prices (`cb_price/{bond}@{fetch date}`) | POST `https://mopsov.twse.com.tw/mops/web/ajax_t120sg06` with `encodeURIComponent=1`, `step=1`, `firstin=true`, `bond_id={BondCode}`, and blank `data_type`, `date1`, and `date2`; one request per bond | UTF-8 | 重設日期 appears once tags are stripped. The 查無符合資料 answer also prints 轉(交)換價格, in its title, so that cannot be the check | Rows of 8 cells whose first cell matches `^[0-9A-Z]{4,6}$`: 3 the conversion price, 5 the effective date (the first ROC date when the cell holds a range). Every listing, anti-dilution adjustment, and reset is a row, newest first | A live run on or before its cutoff fetches every bond again. Otherwise the newest copy of any fetch date is read, and a bond without one is fetched |

Revenue is in thousand NT$. Income is year to date, so standalone quarters are differenced. An income row whose cell count differs from its header stops the run.

Conversion prices are looked up only for the shortlisted stocks' bonds still convertible on `asof`, about 10 to 20 requests a week, and only rows dated on or before `asof` count, so a copy fetched later gives the same price. A bond whose fetch fails reads its newest copy; with none, or with no row by `asof`, it keeps the conversion price at issuance and its stock gets a gap. After a network error, which the fetcher already retried, the remaining bonds read only their copies, so a block costs one retry cycle, not one per bond. The run prints `CB conversion prices: {n} bonds, {k} reset, {u} unknown`.

## 6. FinMind (through `tw-equity-report`)

| Dataset | Request | Use | Cache |
|---|---|---|---|
| `TaiwanStockTradingDate` | `data_id` empty, from 450 days before the earlier of today and `asof` | The trading calendar | None |
| `TaiwanStockInfo` | `data_id` empty | Reconciliation against the ISIN master | None |
| `TaiwanStockParValueChange` | `data_id` empty, from the first panel date to `asof` | Par-value changes on both boards, as `after_ref_close` ÷ `before_close` (section 2) | None |
| The 9 Free datasets of `fetch.build` | One build per shortlisted stock, at most 40 | Deep metrics (methodology.md section 6) | `finmind/{asof}/{code}.json` under the raw cache root |

The token comes from `FINMIND_TOKEN` when it is set. A quota error exits 2; deep metrics already cached are kept, so a rerun resumes.

## 7. Quirks

| Quirk | Handling |
|---|---|
| **KY ISINs**: foreign issuers, such as Cayman companies, have non-`TW` ISINs (`KYG…`), and 3673 TPK-KY is `ESVTFR`. | Match the ISIN pattern and a CFICode starting with `ES`; never require a `TW` prefix or exactly `ESVUFR`. |
| **創新板 section**: the Taiwan Innovation Board stocks (31 on 2026-11-23) sit in their own section of `strMode=2`, with 市場別 上市臺灣創新板. Reading only the 股票 section, or only 上市, drops them. | Kept as TWSE board `tib` and flagged `tib`. |
| **MOPS `_0`/`_1` split**: TWSE and TPEx revenue comes in separate files for domestic (`_0`) and foreign (`_1`) issuers; Emerging has `_0` only. | Fetch all five files every month. |
| **T86 omissions**: T86 and the TPEx institutional table list only the stocks that institutions traded that day. | A missing row is zero flow, never a dropped stock. |
| **Full-width `Ｙ`**: `tpex_cmode` marks a mode with the full-width `Ｙ`, not `Y`. | Any non-blank value sets the tag. |
| **`notice` placeholder row**: on a day without notices, `announcement/notice` returns one row with a blank Code. | Blank codes are skipped. |
| **Calendar closures**: `TaiwanStockTradingDate` can list a date the market did not trade, such as a typhoon closure, until FinMind corrects it (the 2024-07-24 and 07-25 closures were absent when checked on 2026-11-25). | A date before `asof` whose TWSE quotes fail and whose TPEx quotes have no rows dated that day is skipped, never cached, and listed in `funnel.json` `closed_dates`. If either board traded, the run exits 3. |
| **`TaiwanStockTradingDate` lists future dates**: it is the exchange calendar, not a record of trading. | `asof` resolves among the dates on or before today, stepping back at most 3 dates to the latest one whose seven daily tables (`ASOF_TABLES` in `scripts/exchange.py`) are all out. |
| **TPEx 管理股票 table**: managed stocks trade in their own table of the TPEx quotes, not in 上櫃股票行情. | Read both tables for quotes, and tag the second table's codes `managed`. |
| **`applylistingLocal` keys**: the keys are shifted by one column. | Read its rows by position. |
| **TPEx valuation columns**: the table gained a column (財報年/季) between 2024 and 2026, and its names carry trailing spaces. | Read fields by name and strip values. |
| **Valuation dates**: the valuation endpoints can answer with another day's table. | Require the response `date` to equal `asof`. |
| **MOPS code header**: MOPS prints the header as `公司<br>代號`. | Strip tags before matching it. |
| **MOPS throttling**: after a burst of requests, MOPS answers a page without its table (a security notice), and the first live backfill hit it on 2026-11-28. Every page a run reads is already published, so a page without its table means throttling. | Retry after 60, 180, and 600 s (`mops.MOPS_BACKOFF_S`); once one page of a run has given up, later pages try once. Then fall back to the copy a cached read gives and list it in `funnel.json` `stale_pages`, or, with no copy, exit 3 with `MOPS throttled`. A network error on a refresh also falls back, after the fetcher's own retries. |
| **MOPS restatements**: MOPS regenerates historical revenue files and may restate their comparison figures. | The cache keeps every copy by fetch date, and a past week reads the copy fetched before its next session; a live run refreshes a month only until the 25th of the next month. |
| **Reused codes and transfers**: codes are reused after a delisting, and a board transfer resets 上市日. | Securities are keyed `{code}@{listing_date}`. A code that changed market is one transfer event, and its price history counts across boards. |
| **No quote row**: a suspended or untraded stock has no row that day. | Its close is null (`excluded_no_quote` on `asof`), and its traded value counts as 0 in `adv20`. |
| **Conversion price at issuance**: `bond_ISSBD5_data` has no current conversion price. 9933 中鼎二 (99332) shows 51.80, while its price after resets is 43.60. | Take the price in effect on `asof` from MOPS t120sg06 (section 5); the snapshot's price is only the fallback. |
| **X on TWSE ex-days**: the TWSE quotes print the change sign as `<p>X</p>` with 漲跌價差 0.00 on an ex-day, and X also marks other days without a corporate action (477 of them in the check of 2026-11-30). | Never derive events from the quotes; read the event tables (section 2). |
| **TPEx change-cell text**: the TPEx quotes print 除權, 除息, or 除權息 in the change cell on an ex-day. | As above. |
| **TWSE no-data answer**: TWT49U and TWTAUU answer a range without events with `{"stat": "很抱歉，沒有符合條件的資料!"}` and no date echo. TPEx answers `stat` ok with an empty table. | Valid, except for a final TWT49U month; an empty final exDailyQ month is invalid too (section 2). |
| **TWT49U leaves out combined cases**: 本表不含除息併案辦理退還股款減資或分割減資之資料. | TWTAUU lists them, so both tables are read. |
| **Events on dates without a close**: some events fall on a market closure (2026-07-10 for 8 stocks; 2026-10-23 for 2028 and 6931), others on a day the stock did not trade. | The event takes effect at the stock's next close (methodology section 1). |
| **No TPEx par-value table**: `bulletin/parValueChange` returns 404. | FinMind `TaiwanStockParValueChange` covers both boards; TWSE's TWTB8U is not read, so no change counts twice. |
| **FinMind capital reductions refused**: `TaiwanStockCapitalReductionReferencePrice` is refused at the register level, although the FinMind docs mark it Free. | The exchange reduction tables are read instead. |
| **MOPS TLS cipher**: since the afternoon of 2026-11-30, `mopsov.twse.com.tw` negotiates only `AES256-GCM-SHA384` (TLS 1.2, RSA key exchange), which Python's default context leaves out, so every MOPS request failed with `SSLV3_ALERT_HANDSHAKE_FAILURE`. `curl` on Windows (Schannel) still connected. | `scripts/cache.py` `open_url` adds that one cipher for that host only. |
