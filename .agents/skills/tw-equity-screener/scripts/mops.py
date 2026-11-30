"""MOPS monthly revenue, quarterly income, and CB conversion prices, parsed from the public HTML tables.

Revenue comes from the per-board monthly files (thousand NT$), income from the
t163sb04 summary (year-to-date, thousand NT$). Both pages print the code column
as 公司<br>代號, so the "has data" check strips tags before it looks for 公司代號.
A convertible bond's conversion prices, each with its effective date, come from
t120sg06, one page per bond.
"""

import html
import re
from collections import defaultdict
from datetime import date, timedelta

from cache import NETWORK_ERRORS, NoDataError
from exchange import num
from snapshots import tw_date

REVENUE_URL = "https://mopsov.twse.com.tw/nas/t21/{board}/t21sc03_{roc}_{month}_{kind}.html"
REVENUE_FILES = [("sii", 0), ("sii", 1), ("otc", 0), ("otc", 1), ("rotc", 0)]
INCOME_URL = "https://mopsov.twse.com.tw/mops/web/ajax_t163sb04"
INCOME_BOARDS = ("sii", "otc")
REVENUE_REFRESH_DAY = 25           # the latest month is re-fetched until this day of the following month
INCOME_REFRESH_DAYS = 30           # the latest due season is re-fetched until this many days after its deadline
MOPS_BACKOFF_S = (60, 180, 600)    # waits before each retry of a page MOPS answered without its table
CB_PRICE_URL = "https://mopsov.twse.com.tw/mops/web/ajax_t120sg06"
CB_PRICE_SOURCE = "cb_price"


class ThrottledError(NoDataError):
    """MOPS kept answering a page without its table, and no earlier copy of the page exists."""
DEADLINES = {1: "05-15", 2: "08-14", 3: "11-14"}
GENERAL_FIELDS = (("revenue", "營業收入"), ("op_income", "營業利益（損失）"), ("pretax", "稅前淨利（淨損）"),
                  ("net_income", "本期淨利（淨損）"), ("net_parent", "淨利（淨損）歸屬於母公司業主"),
                  ("eps", "基本每股盈餘（元）"))
INCOME_KEYS = tuple(key for key, _ in GENERAL_FIELDS)

TAG_RE = re.compile(r"<[^>]+>")
ROW_RE = re.compile(r"(?is)<tr[^>]*>(.*?)</tr>")
CELL_RE = re.compile(r"(?is)<td[^>]*>(.*?)</td>")
TH_RE = re.compile(r"(?is)<th[^>]*>(.*?)</th>")
TABLE_RE = re.compile(r"(?is)<table.*?</table>")
INDUSTRY_RE = re.compile(r"產業別：([^<]+)")
CODE_RE = re.compile(r"^[0-9A-Z]{4,6}$")
ROC_DATE_RE = re.compile(r"\d{2,3}/\d{2}/\d{2}")


def _text(cell):
    return html.unescape(TAG_RE.sub("", cell)).strip()


def has_code_header(text):
    """The page carries the 公司代號 column, however its header is broken across tags."""
    return "公司代號" in TAG_RE.sub("", text)


def parse_revenue(page):
    """Company rows of one monthly revenue file; revenue is in thousand NT$."""
    out, industry = [], None
    for row in ROW_RE.findall(page):
        m = INDUSTRY_RE.search(row)
        if m:
            industry = m.group(1).strip()
            continue
        cells = [_text(c) for c in CELL_RE.findall(row)]
        if len(cells) != 11 or not CODE_RE.match(cells[0]):
            continue                    # header rows, 合計 rows, and layout cells
        out.append({"code": cells[0], "name": cells[1].rstrip("*").strip(), "industry": industry,
                    "revenue": num(cells[2]), "revenue_last_year": num(cells[4]), "yoy_pct": num(cells[6]),
                    "note": None if cells[10] in ("", "-") else cells[10]})
    return out


def revenue_rows(months):
    """Per code, FinMind-shaped rows {revenue_year, revenue_month, revenue}, oldest first."""
    out = defaultdict(list)
    for (year, month) in sorted(months):
        seen = set()
        for r in months[(year, month)]:
            if r["revenue"] is None or r["code"] in seen:
                continue
            seen.add(r["code"])
            out[r["code"]].append({"revenue_year": year, "revenue_month": month, "revenue": r["revenue"]})
    return dict(out)


def deadline(year, season):
    """The statutory filing deadline of a season's report, as an ISO date."""
    return f"{year + 1}-03-31" if season == 4 else f"{year}-{DEADLINES[season]}"


def due_seasons(asof, n=9):
    """The n latest seasons whose deadline is on or before `asof`, oldest first."""
    out, year, season = [], int(asof[:4]), 4
    while len(out) < n:
        if deadline(year, season) <= asof:
            out.append((year, season))
        year, season = (year, season - 1) if season > 1 else (year - 1, 4)
    return out[::-1]


def parse_income(page):
    """({code: general-template YTD fields}, codes on every other template)."""
    general, other = {}, set()
    for table in TABLE_RE.findall(page):
        head = [re.sub(r"\s+", "", _text(h)) for h in TH_RE.findall(table)]
        if "公司代號" not in head:
            continue
        code_col = head.index("公司代號")
        cols = ({key: head.index(name) for key, name in GENERAL_FIELDS}
                if all(name in head for _, name in GENERAL_FIELDS) else None)
        for row in ROW_RE.findall(table):
            cells = [_text(c) for c in CELL_RE.findall(row)]
            if not cells:
                continue                # header rows hold th cells only
            if len(cells) != len(head):
                raise ValueError(f"income row {cells[:2]} has {len(cells)} cells under {len(head)} headers")
            if cols:
                general[cells[code_col]] = {key: num(cells[i]) for key, i in cols.items()}
            else:
                other.add(cells[code_col])
    return general, other


def _minus(a, b):
    return None if a is None or b is None else a - b


def standalone(ytd):
    """Standalone quarters from YTD figures: Q1 as filed, Qs = YTD(s) − YTD(s−1) of the same year."""
    out = defaultdict(list)
    for (year, season) in sorted(ytd):
        for code, row in ytd[(year, season)].items():
            if season == 1:
                q = {k: row.get(k) for k in INCOME_KEYS}
            else:
                prev = ytd.get((year, season - 1), {}).get(code)
                if prev is None:
                    continue
                q = {k: _minus(row.get(k), prev.get(k)) for k in INCOME_KEYS}
            out[code].append(dict(q, year=year, season=season))
    return dict(out)


def revenue_url(board, kind, year, month):
    """The monthly revenue file; the month is not zero-padded."""
    return REVENUE_URL.format(board=board, roc=year - 1911, month=month, kind=kind)


def income_form(board, year, season):
    return {"encodeURIComponent": "1", "step": "1", "firstin": "1", "off": "1", "isQuery": "Y", "TYPEK": board,
            "year": str(year - 1911), "season": f"{season:02d}"}


def _copies(fetcher, source, key):
    """(fetch date, cache key) of every cached copy of a page, oldest first. A copy is keyed `{key}@{fetch date}`;
    one from before methodology 1.4 is keyed `{key}` alone and counts as the oldest."""
    out = []
    for k in fetcher.keys(source):
        if k == key:
            out.append(("", k))
        elif k.startswith(key + "@"):
            out.append((k[len(key) + 1:], k))
    return sorted(out)


def cached(fetcher, source, key):
    """Whether any copy of the page is cached."""
    return bool(_copies(fetcher, source, key))


def page(fetcher, source, key, url, *, encoding, form=None, refresh, cutoff, today, stale=None):
    """One MOPS page. With `refresh`, or with no copy cached, fetch today's copy. Otherwise read the newest copy
    fetched on or before `cutoff`, so a past week reads what was known then, else the oldest copy.

    Every page a run reads is past its publication date, so a page without its table means MOPS is throttling. The
    fetch is retried after each MOPS_BACKOFF_S wait, or tried once when a page of this run already fell back. It then
    falls back to the copy a cached read gives, appending {page, copy} to `stale`, or raises ThrottledError with no
    copy. A network error on a refresh falls back the same way, without waits, since the fetcher already retried."""
    copies = _copies(fetcher, source, key)
    older = max((c for c in copies if c[0] <= cutoff), default=copies[0]) if copies else None

    def get(k, refresh):
        return fetcher.get(source, k, url, encoding=encoding, validate=has_code_header, form=form, refresh=refresh)

    if older and not refresh:
        return get(older[1], False)
    waits = () if stale else MOPS_BACKOFF_S
    try:
        for wait in waits:
            try:
                return get(f"{key}@{today}", refresh)
            except NoDataError:
                fetcher.sleep(wait)
        return get(f"{key}@{today}", refresh)
    except NoDataError as e:
        if older is None:
            waited = f", waiting {', '.join(map(str, waits))} s" if waits else ""
            raise ThrottledError(f"{source}/{key}: no table after {len(waits) + 1} attempt"
                                 f"{'s' * bool(waits)}{waited} ({e})") from e
    except NETWORK_ERRORS:
        if older is None:          # Fetcher already retried these
            raise
    if stale is not None:
        stale.append({"page": f"{source}/{key}", "copy": older[0] or "legacy"})
    return get(older[1], False)


def fetch_revenue(fetcher, year, month, cutoff, today, live, *, stale=None):
    """Every board's revenue rows for one month. A live run on or before its cutoff re-fetches a month until the
    25th of the next month."""
    ny, nm = (year + 1, 1) if month == 12 else (year, month + 1)
    refresh = live and today <= cutoff and today <= f"{ny:04d}-{nm:02d}-{REVENUE_REFRESH_DAY}"
    rows = []
    for board, kind in REVENUE_FILES:
        rows.extend(parse_revenue(page(fetcher, f"rev_{board}_{kind}", f"{year:04d}-{month:02d}",
                                       revenue_url(board, kind, year, month), encoding="cp950", refresh=refresh,
                                       cutoff=cutoff, today=today, stale=stale)))
    return rows


def fetch_income(fetcher, year, season, cutoff, today, live, boards=INCOME_BOARDS, *, stale=None):
    """General-template YTD income by code and the codes on other templates, merged over `boards`.
    A live run on or before its cutoff re-fetches a season until 30 days after its deadline, to pick up late filers."""
    until = date.fromisoformat(deadline(year, season)) + timedelta(days=INCOME_REFRESH_DAYS)
    refresh = live and today <= cutoff and today <= until.isoformat()
    general, other = {}, set()
    for board in boards:
        g, o = parse_income(page(fetcher, f"inc_{board}", f"{year:04d}-Q{season}", INCOME_URL, encoding="utf-8",
                                 form=income_form(board, year, season), refresh=refresh, cutoff=cutoff, today=today,
                                 stale=stale))
        general.update(g)
        other |= o
    return general, other


def cb_price_form(bond):
    """The t120sg06 query for every conversion price of one bond."""
    return {"encodeURIComponent": "1", "step": "1", "firstin": "true", "bond_id": bond, "data_type": "",
            "date1": "", "date2": ""}


def has_price_header(text):
    """The page carries the conversion-price table. Its 查無符合資料 answer names 轉(交)換價格 in its title too, so
    the check looks for the 重設日期 column."""
    return "重設日期" in TAG_RE.sub("", text)


def parse_conversion_prices(page):
    """[(ISO effective date, conversion price)] in page order (newest first). A 重設日期 cell holding a range gives its
    first date; rows without a readable date or a positive price are skipped."""
    out = []
    for row in ROW_RE.findall(page):
        cells = [_text(c) for c in CELL_RE.findall(row)]
        if len(cells) != 8 or not CODE_RE.match(cells[0]):
            continue                    # header rows and layout cells
        m = ROC_DATE_RE.search(cells[5])
        day, price = tw_date(m.group(0)) if m else None, num(cells[3])
        if day and price is not None and price > 0:
            out.append((day, price))
    return out


def price_on(rows, asof):
    """The conversion price in effect on `asof`: the latest row dated on or before it, or None."""
    dated = [r for r in rows if r[0] <= asof]
    return max(dated, key=lambda r: r[0])[1] if dated else None


def conversion_prices(fetcher, bonds, asof, today, refresh):
    """({bond: conversion price in effect on `asof`}, [bonds whose price is unknown]) from t120sg06.

    A bond's page is cached as `{bond}@{fetch date}`. With `refresh`, or with no copy cached, today's copy is
    fetched; otherwise the newest copy is read. Each row carries its effective date, and only rows on or before `asof`
    count, so a copy fetched after `asof` gives what was in effect then. A failed fetch reads the newest copy
    instead. After a network error, which the fetcher already retried, the remaining bonds read only their copies."""
    prices, unknown, offline = {}, [], False

    def get(key, refresh_):
        return fetcher.get(CB_PRICE_SOURCE, key, CB_PRICE_URL, encoding="utf-8", validate=has_price_header,
                           form=cb_price_form(key.split("@")[0]), refresh=refresh_)

    for bond in bonds:
        copies, text = _copies(fetcher, CB_PRICE_SOURCE, bond), None
        if (refresh or not copies) and not offline:
            try:
                text = get(f"{bond}@{today}", True)
            except NoDataError:
                pass
            except NETWORK_ERRORS:
                offline = True
        if text is None and copies:
            text = get(copies[-1][1], False)
        price = price_on(parse_conversion_prices(text), asof) if text else None
        if price is None:
            unknown.append(bond)
        else:
            prices[bond] = price
    return prices, unknown
