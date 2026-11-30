"""Corporate-action events by calendar month, as (code, date, ratio) with ratio = reference price ÷ prior close.

Sources (data-sources section 2): TWSE TWT49U (ex-rights and ex-dividends) and TWTAUU (capital reductions), TPEx
exDailyQ (ex-rights and ex-dividends) and revivt (capital reductions), through the raw cache; and FinMind
TaiwanStockParValueChange (par-value changes on both boards). A month that ended before the fetch date is cached for
good; the month holding the fetch date is fetched again by every run."""

import calendar
import json
import re
from datetime import date

from exchange import num

SOURCES = ("twse_twt49u", "twse_twtauu", "tpex_exdailyq", "tpex_revivt")
PAR_VALUE = "finmind_par_value"
NO_DATA = "很抱歉，沒有符合條件的資料!"      # TWSE's answer for a range without events
FIELDS = {        # source -> (date, code, prior close, reference, the cash-offering reference that replaces it)
    "twse_twt49u": ("資料日期", "股票代號", "除權息前收盤價", "除權息參考價", None),
    "twse_twtauu": ("恢復買賣日期", "股票代號", "停止買賣前收盤價格", "恢復買賣參考價", "除權參考價"),
    "tpex_exdailyq": ("除權息日期", "代號", "除權息前收盤價", "除權息參考價", None),
    "tpex_revivt": ("恢復買賣日期", "股票代號", "最後交易日之收盤價格", "減資恢復買賣開始日參考價格", "除權參考價"),
}
NEVER_EMPTY = {"twse_twt49u", "tpex_exdailyq"}  # ETF distributions put rows in every past month
RANK = {"twse_twtauu": 0, "tpex_revivt": 0, PAR_VALUE: 1, "twse_twt49u": 2, "tpex_exdailyq": 2}   # lower wins


def month_spans(start, asof, today):
    """(key, first, last, refresh) per calendar month from start's month to asof's, as ISO dates. A month whose last
    day is before `today` is final ("YYYY-MM", the whole month); any other is partial ("YYYY-MM-partial", to today)."""
    y, m = int(start[:4]), int(start[5:7])
    out = []
    while (y, m) <= (int(asof[:4]), int(asof[5:7])):
        first, last = date(y, m, 1).isoformat(), date(y, m, calendar.monthrange(y, m)[1]).isoformat()
        out.append((f"{y:04d}-{m:02d}", first, last, False) if last < today
                   else (f"{y:04d}-{m:02d}-partial", first, today, True))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def url(source, a, b):
    da, db = date.fromisoformat(a), date.fromisoformat(b)
    if source.startswith("twse"):
        path = "exRight/TWT49U" if source == "twse_twt49u" else "reducation/TWTAUU"
        return f"https://www.twse.com.tw/rwd/zh/{path}?startDate={da:%Y%m%d}&endDate={db:%Y%m%d}&response=json"
    if source == "tpex_exdailyq":
        roc = [f"{d.year - 1911}/{d.month:02d}/{d.day:02d}" for d in (da, db)]
        return ("https://www.tpex.org.tw/web/stock/exright/dailyquo/exDailyQ_result.php"
                f"?l=zh-tw&d={roc[0]}&ed={roc[1]}&o=json")
    return ("https://www.tpex.org.tw/www/zh-tw/bulletin/revivt"
            f"?startDate={da:%Y/%m/%d}&endDate={db:%Y/%m/%d}&response=json")


def _table(source, j):
    """(fields, rows) of an answer, or None when it has no table."""
    if source.startswith("twse"):
        fields, rows = j.get("fields"), j.get("data")
    else:
        tables = j.get("tables") or [{}]
        fields, rows = tables[0].get("fields"), tables[0].get("data")
    return (fields, rows) if isinstance(fields, list) and isinstance(rows, list) else None


def validator(source, a, b, final):
    """Valid when the answer echoes the range a..b and has the fields; TWSE's no-data answer is valid too. A final
    TWT49U or exDailyQ month must have rows: both list ETF distributions every month, so an empty past month means
    the table broke, and caching it would hide that month for good."""
    a8, b8 = a.replace("-", ""), b.replace("-", "")
    need = FIELDS[source][:4]

    def validate(text):
        try:
            j = json.loads(text)
        except ValueError:
            return False
        if not isinstance(j, dict):
            return False
        if source.startswith("twse"):
            if j.get("stat") == NO_DATA:
                return not (final and source in NEVER_EMPTY)
            if j.get("stat") != "OK" or (j.get("strDate"), j.get("endDate")) != (a8, b8):
                return False
        elif str(j.get("stat", "")).lower() != "ok" or j.get("date") != f"{a8}~{b8}":
            return False
        table = _table(source, j)
        if table is None or not all(f in table[0] for f in need):
            return False
        return not (final and source in NEVER_EMPTY and not table[1])

    return validate


def event_date(s):
    """A 7-digit ROC date ("1141020") or three digit groups ("114年10月17日", "114/10/20") as ISO, else None."""
    s = str(s or "").strip()
    parts = (s[:3], s[3:5], s[5:]) if re.fullmatch(r"\d{7}", s) else re.findall(r"\d+", s)
    if len(parts) != 3:
        return None
    y, m, d = (int(x) for x in parts)
    try:
        return date(y + 1911 if y < 1911 else y, m, d).isoformat()
    except ValueError:
        return None


def parse(source, text):
    """[(code, ISO date, reference ÷ prior close)] for every row with a readable date and positive prices."""
    table = _table(source, json.loads(text))
    if table is None:
        return []
    fields, rows = table
    date_f, code_f, before_f, ref_f, offer_f = FIELDS[source]
    at = {f: fields.index(f) for f in (date_f, code_f, before_f, ref_f, offer_f) if f in fields}
    out = []
    for r in rows:
        d, before, ref = event_date(r[at[date_f]]), num(r[at[before_f]]), num(r[at[ref_f]])
        offer = num(r[at[offer_f]]) if offer_f in at else None
        if offer is not None and offer > 0:
            ref = offer
        if d and before and before > 0 and ref and ref > 0:
            out.append((str(r[at[code_f]]).strip(), d, ref / before))
    return out


def par_value_events(rows):
    """FinMind TaiwanStockParValueChange rows as [(stock_id, date, after_ref_close ÷ before_close)]."""
    out = []
    for r in rows:
        before, after, d = num(r.get("before_close")), num(r.get("after_ref_close")), str(r.get("date", ""))
        if before and before > 0 and after and after > 0 and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
            out.append((str(r.get("stock_id", "")).strip(), d, after / before))
    return out


def uncached(fetcher, start, asof, today):
    """The requests fetch_events will send: every partial month, and every final month not yet cached."""
    return sum(1 for key, _, _, refresh in month_spans(start, asof, today) for source in SOURCES
               if refresh or not fetcher.has(source, key))


def fetch_events(fetcher, finmind, start, asof, today):
    """{code: [(date, ratio)]} in date order, for events dated start's month through `asof`.

    One event per code and date: a reduction table beats a par-value change, which beats an ex-rights table."""
    found = {}

    def add(source, code, d, ratio):
        if d > asof:
            return
        kept = found.get((code, d))
        if kept is None:
            found[(code, d)] = (source, ratio)
            return
        win, lose = (source, kept[0]) if RANK[source] < RANK[kept[0]] else (kept[0], source)
        print(f"corporate actions: {code} {d}: kept {win}, dropped {lose}", flush=True)
        if win == source:
            found[(code, d)] = (source, ratio)

    for key, a, b, refresh in month_spans(start, asof, today):
        for source in SOURCES:
            text = fetcher.get(source, key, url(source, a, b), encoding="utf-8",
                               validate=validator(source, a, b, not refresh), refresh=refresh)
            for code, d, ratio in parse(source, text):
                add(source, code, d, ratio)
    for code, d, ratio in par_value_events(finmind("TaiwanStockParValueChange", "", start, asof)):
        add(PAR_VALUE, code, d, ratio)
    events = {}
    for (code, d), (_, ratio) in sorted(found.items(), key=lambda kv: kv[0][1]):
        events.setdefault(code, []).append((d, ratio))
    return events
