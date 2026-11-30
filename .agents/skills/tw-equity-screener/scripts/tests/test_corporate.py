"""Unit tests for corporate.py with answers shaped like the live exchange tables (no network)."""

import io
import json
import sys
import tempfile
import unittest
import urllib.parse
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cache import Fetcher, NoDataError  # noqa: E402
from corporate import (SOURCES, event_date, fetch_events, month_spans, par_value_events, parse,  # noqa: E402
                       uncached)

NO_DATA = "很抱歉，沒有符合條件的資料!"
FIELDS = {
    "twse_twt49u": ["資料日期", "股票代號", "股票名稱", "除權息前收盤價", "除權息參考價", "權值+息值", "權/息", "漲停價格",
                    "跌停價格", "開盤競價基準", "減除股利參考價", "詳細資料", "最近一次申報資料 季別/日期",
                    "最近一次申報每股 (單位)淨值", "最近一次申報每股 (單位)盈餘"],
    "twse_twtauu": ["恢復買賣日期", "股票代號", "名稱", "停止買賣前收盤價格", "恢復買賣參考價", "漲停價格", "跌停價格",
                    "開盤競價基準", "除權參考價", "減資原因", "詳細資料"],
    "tpex_exdailyq": ["除權息日期", "代號", "名稱", "除權息前收盤價", "除權息參考價", "權值", "息值", "權值+息值", "權/息",
                      "漲停價", "跌停價", "開始交易基準價", "減除股利參考價", "現金股利", "每仟股無償配股", "現金增資股數",
                      "現金增資認購價", "公開承銷股數", "員工認購股數", "原股東認購股數", "按持股比例仟股認購"],
    "tpex_revivt": ["恢復買賣日期", "股票代號", "名稱", "最後交易日之收盤價格", "減資恢復買賣開始日參考價格", "漲停價格",
                    "跌停價格", "開始交易基準價", "除權參考價", "減資原因", "詳細資料"],
}


def padded(source, cells):
    return list(cells) + [""] * (len(FIELDS[source]) - len(cells))


def body(source, a, b, rows):
    """A live-shaped answer for the range a..b (ISO dates): TWSE says no data for no rows, TPEx echoes the range."""
    a8, b8 = a.replace("-", ""), b.replace("-", "")
    if source.startswith("twse"):
        if not rows:
            return {"stat": NO_DATA}
        return {"stat": "OK", "title": "t", "fields": FIELDS[source], "data": rows, "strDate": a8, "endDate": b8}
    return {"date": f"{a8}~{b8}", "stat": "ok", "tables": [{"title": "", "fields": FIELDS[source], "data": rows}]}


def text(source, rows, a="2026-10-01", b="2026-10-31"):
    return json.dumps(body(source, a, b, [padded(source, r) for r in rows]), ensure_ascii=False)


def roc(iso):
    d = date.fromisoformat(iso)
    return f"{d.year - 1911}/{d.month:02d}/{d.day:02d}"


ETF_ROWS = {"twse_twt49u": ("0050", "元大台灣50"), "tpex_exdailyq": ("006201", "元大富櫃50")}


class Exchanges:
    """The four tables. Each answer lists the rows dated inside the requested range and echoes that range. Like the
    live tables, TWT49U and exDailyQ always have an ETF row dated the range's first day, for the sources in `etf`."""

    ROUTES = (("TWT49U", "twse_twt49u"), ("TWTAUU", "twse_twtauu"), ("exDailyQ", "tpex_exdailyq"),
              ("revivt", "tpex_revivt"))

    def __init__(self, etf=True):
        self.rows = {s: [] for s in SOURCES}        # source -> [(ISO date, cells)]
        self.etf, self.urls, self.override = set(ETF_ROWS) if etf else set(), [], {}

    def add(self, source, iso, cells):
        self.rows[source].append((iso, padded(source, cells)))

    def requests(self, source, start):
        """How many requests went to `source` for ranges starting on `start` (ISO)."""
        return sum(1 for url in self.urls if self.route(url) == source and self.span(url)[0] == start)

    def route(self, url):
        return next(source for marker, source in self.ROUTES if marker in url)

    @staticmethod
    def span(url):
        q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(url).query).items()}
        a, b = (q["startDate"], q["endDate"]) if "startDate" in q else (q["d"], q["ed"])
        def iso(s):
            parts = s.split("/") if "/" in s else [s[:4], s[4:6], s[6:]]
            y, m, d = (int(x) for x in parts)
            return date(y + 1911 if y < 1911 else y, m, d).isoformat()
        return iso(a), iso(b)

    def __call__(self, request, timeout):
        url = request.full_url
        self.urls.append(url)
        source = self.route(url)
        a, b = self.span(url)
        if source in self.override:
            return io.BytesIO(json.dumps(self.override[source](a, b), ensure_ascii=False).encode("utf-8"))
        rows = [cells for iso, cells in self.rows[source] if a <= iso <= b]
        if source in self.etf:
            d = date.fromisoformat(a)
            day = (f"{d.year - 1911}年{d.month:02d}月{d.day:02d}日" if source == "twse_twt49u"
                   else f"{d.year - 1911}/{d.month:02d}/{d.day:02d}")
            rows.append(padded(source, [day, *ETF_ROWS[source], "100.00", "99.00"]))
        return io.BytesIO(json.dumps(body(source, a, b, rows), ensure_ascii=False).encode("utf-8"))


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ex = Exchanges()
        self.fetcher = Fetcher(root=tmp.name, pause_s=0, opener=self.ex, sleep=lambda s: None)
        self.finmind_calls, self.par_rows = [], []

    def finmind(self, dataset, data_id, start, end=None):
        self.finmind_calls.append((dataset, data_id, start, end))
        return self.par_rows

    def fetch(self, start="2026-10-15", asof="2026-11-27", today="2026-11-28"):
        with redirect_stdout(io.StringIO()) as out:
            events = fetch_events(self.fetcher, self.finmind, start, asof, today)
        self.out = out.getvalue()
        etfs = {code for code, _ in ETF_ROWS.values()}
        return {c: v for c, v in events.items() if c not in etfs}


class Spans(unittest.TestCase):
    def test_month_spans_follow_the_fetch_date(self):
        spans = month_spans("2025-10-17", "2026-11-27", "2026-11-28")
        self.assertEqual((len(spans), spans[0], spans[-1]),
                         (14, ("2025-10", "2025-10-01", "2025-10-31", False),
                          ("2026-11-partial", "2026-11-01", "2026-11-28", True)))
        self.assertEqual(month_spans("2025-10-17", "2026-11-27", "2026-12-01")[-1],
                         ("2026-11", "2026-11-01", "2026-11-30", False))
        self.assertEqual(month_spans("2026-02-02", "2026-02-27", "2026-03-02"),
                         [("2026-02", "2026-02-01", "2026-02-28", False)])

    def test_month_ending_on_the_fetch_date_is_partial(self):     # the last day may still list events
        self.assertEqual(month_spans("2026-11-02", "2026-11-27", "2026-11-30"),
                         [("2026-11-partial", "2026-11-01", "2026-11-30", True)])

    def test_event_dates(self):
        self.assertEqual([event_date(s) for s in ("1141020", "114年10月17日", "114/10/20", "--", "")],
                         ["2025-10-20", "2025-10-17", "2025-10-20", None, None])
        self.assertIsNone(event_date("114/13/01"))


class Parse(unittest.TestCase):
    def test_parse_rows(self):
        self.assertEqual(parse("twse_twt49u", text("twse_twt49u", [["115年07月09日", "2453", "凌群", "60.00", "57.00"]])),
                         [("2453", "2026-07-09", 0.95)])
        (code, d, ratio), = parse("twse_twtauu", text("twse_twtauu", [
            ["114/10/20", "2314", "台揚", "10.30", "24.46", "26.90", "22.05", "24.45", "--", "彌補虧損", "2314  ,20251007"]]))
        self.assertEqual((code, d), ("2314", "2025-10-20"))
        self.assertAlmostEqual(ratio, 24.46 / 10.30)
        (code, d, ratio), = parse("tpex_exdailyq", text("tpex_exdailyq", [
            ["114/10/17", "00734B", "台新JPM新興債        ", "15.73", "15.57", "0.000000", "0.160000"]]))
        self.assertEqual((code, d), ("00734B", "2025-10-17"))
        self.assertAlmostEqual(ratio, 15.57 / 15.73)
        (code, d, ratio), = parse("tpex_revivt", text("tpex_revivt", [
            ["1141020", "6167", "久正", "11.95", "12.17", "13.35", "11.00", "12.15", "0.00", "現金減資", "<table></table>"]]))
        self.assertEqual((code, d), ("6167", "2025-10-20"))
        self.assertAlmostEqual(ratio, 12.17 / 11.95)          # its 除權參考價 of 0.00 is ignored

    def test_reduction_with_cash_offering_uses_exright_reference(self):
        (_, _, ratio), = parse("twse_twtauu", text("twse_twtauu", [
            ["114/10/20", "2314", "台揚", "10.30", "24.46", "26.90", "22.05", "24.45", "20.00", "彌補虧損"]]))
        self.assertAlmostEqual(ratio, 20.00 / 10.30)

    def test_unusable_rows_skipped(self):
        rows = [["115年07月09日", "2453", "凌群", "60.00", "--"], ["115年07月09日", "2454", "聯發科", "0.00", "57.00"],
                ["尚未公告", "2455", "全新", "60.00", "57.00"]]
        self.assertEqual(parse("twse_twt49u", text("twse_twt49u", rows)), [])
        self.assertEqual(parse("twse_twtauu", json.dumps({"stat": NO_DATA}, ensure_ascii=False)), [])

    def test_par_value_rows(self):
        rows = [{"date": "2026-09-07", "stock_id": "6949", "before_close": 1490.0, "after_ref_close": 74.5},
                {"date": "2026-09-07", "stock_id": "6950", "before_close": 0.0, "after_ref_close": 74.5}]
        self.assertEqual(par_value_events(rows), [("6949", "2026-09-07", 0.05)])


class Fetch(Base):
    def test_urls(self):                       # one final month: four requests, in SOURCES order
        fetch_events(self.fetcher, self.finmind, "2026-10-15", "2026-10-30", "2026-11-02")
        self.assertEqual(self.ex.urls, [
            "https://www.twse.com.tw/rwd/zh/exRight/TWT49U?startDate=20261001&endDate=20261031&response=json",
            "https://www.twse.com.tw/rwd/zh/reducation/TWTAUU?startDate=20261001&endDate=20261031&response=json",
            "https://www.tpex.org.tw/web/stock/exright/dailyquo/exDailyQ_result.php?l=zh-tw&d=115/10/01&ed=115/10/31&o=json",
            "https://www.tpex.org.tw/www/zh-tw/bulletin/revivt?startDate=2026/10/01&endDate=2026/10/31&response=json"])

    def test_events_from_every_source(self):
        self.ex.add("twse_twt49u", "2026-10-20", ["115年10月20日", "2453", "凌群", "60.00", "57.00"])
        self.ex.add("tpex_exdailyq", "2026-11-03", ["115/11/03", "6488", "環球晶", "150.00", "147.00"])
        self.ex.add("tpex_revivt", "2026-11-05", ["1151105", "6167", "久正", "11.95", "12.17", "", "", "", "0.00"])
        events = self.fetch()
        self.assertEqual(set(events), {"2453", "6488", "6167"})
        self.assertAlmostEqual(events["2453"][0][1], 0.95)
        self.assertEqual([d for d, _ in events["6488"]], ["2026-11-03"])

    def test_empty_twtauu_month_is_cached(self):         # Review Focus 1: TWTAUU was empty in 5 of 14 months
        events = self.fetch("2026-10-15", "2026-10-30", "2026-11-02")
        self.assertEqual(events, {})
        self.assertTrue(self.fetcher.has("twse_twtauu", "2026-10"))
        self.fetch("2026-10-15", "2026-10-30", "2026-11-02")
        self.assertEqual(self.ex.requests("twse_twtauu", "2026-10-01"), 1)

    def test_empty_past_twt49u_month_raises(self):       # Review Focus 1: a past month always lists ETF rows
        self.ex.etf.discard("twse_twt49u")
        with self.assertRaises(NoDataError):
            self.fetch("2026-10-15", "2026-10-30", "2026-11-02")
        self.assertFalse(self.fetcher.has("twse_twt49u", "2026-10"))
        self.assertEqual(self.fetch("2026-11-02", "2026-11-27", "2026-11-28"), {})     # a partial month may be empty
        self.assertTrue(self.fetcher.has("twse_twt49u", "2026-11-partial"))

    def test_empty_past_exdailyq_month_raises(self):     # final review: exDailyQ had 50-318 rows in every month too
        self.ex.etf.discard("tpex_exdailyq")
        with self.assertRaises(NoDataError):
            self.fetch("2026-10-15", "2026-10-30", "2026-11-02")
        self.assertFalse(self.fetcher.has("tpex_exdailyq", "2026-10"))
        self.assertEqual(self.fetch("2026-11-02", "2026-11-27", "2026-11-28"), {})     # a partial month may be empty
        self.assertTrue(self.fetcher.has("tpex_exdailyq", "2026-11-partial"))

    def test_echo_mismatch_raises(self):                  # a parameter the server ignored
        for source, answer in (
                ("tpex_exdailyq", lambda a, b: body("tpex_exdailyq", "2026-11-29", "2026-11-29", [])),
                ("twse_twt49u", lambda a, b: body("twse_twt49u", "2026-11-29", "2026-11-29",
                                                  [padded("twse_twt49u", ["115年11月29日", "0050", "e", "1", "1"])]))):
            with self.subTest(source=source):
                self.setUp()
                self.ex.override[source] = answer
                with self.assertRaises(NoDataError):
                    self.fetch("2026-10-15", "2026-10-30", "2026-11-02")
                self.assertFalse(self.fetcher.has(source, "2026-10"))

    def test_tpex_answer_without_fields_raises(self):
        self.ex.override["tpex_revivt"] = lambda a, b: {"date": f"{a.replace('-', '')}~{b.replace('-', '')}",
                                                         "stat": "ok", "tables": []}
        with self.assertRaises(NoDataError):
            self.fetch("2026-10-15", "2026-10-30", "2026-11-02")

    def test_partial_month_refetched_until_final(self):   # Review Focus 2
        self.fetch(today="2026-11-28")
        self.fetch(today="2026-11-28")
        for source in SOURCES:
            self.assertEqual((self.ex.requests(source, "2026-10-01"), self.ex.requests(source, "2026-11-01")), (1, 2))
        self.ex.urls.clear()
        self.fetch(today="2026-12-09")                     # two weekly runs skipped
        self.assertEqual([self.ex.span(u) for u in self.ex.urls], [("2026-11-01", "2026-11-30")] * 4)
        self.assertTrue(all(self.fetcher.has(source, "2026-11") for source in SOURCES))
        self.ex.urls.clear()
        self.fetch(today="2026-12-10")
        self.assertEqual(self.ex.urls, [])

    def test_events_after_asof_dropped(self):             # Review Focus 5
        self.ex.add("twse_twt49u", "2026-11-28", ["115年11月28日", "2330", "台積電", "1000.00", "995.00"])
        self.ex.add("twse_twt49u", "2026-11-27", ["115年11月27日", "2317", "鴻海", "200.00", "195.00"])
        events = self.fetch(asof="2026-11-27", today="2026-11-28")
        self.assertNotIn("2330", events)
        self.assertIn("2317", events)

    def test_par_value_from_finmind(self):
        self.par_rows = [{"date": "2026-09-07", "stock_id": "6949", "before_close": 1490.0, "after_ref_close": 74.5},
                         {"date": "2026-11-30", "stock_id": "6950", "before_close": 100.0, "after_ref_close": 10.0}]
        events = self.fetch()
        self.assertEqual(self.finmind_calls, [("TaiwanStockParValueChange", "", "2026-10-15", "2026-11-27")])
        self.assertEqual(events, {"6949": [("2026-09-07", 0.05)]})

    def test_one_event_per_code_and_date(self):
        self.ex.add("twse_twt49u", "2026-11-02", ["115年11月02日", "2323", "中環", "10.00", "9.90"])
        self.ex.add("twse_twtauu", "2026-11-02", ["115/11/02", "2323", "中環", "10.00", "5.00", "", "", "", "--"])
        self.par_rows = [{"date": "2026-11-02", "stock_id": "2323", "before_close": 10.0, "after_ref_close": 1.0}]
        events = self.fetch()
        self.assertEqual(events["2323"], [("2026-11-02", 0.5)])
        self.assertIn("corporate actions: 2323 2026-11-02: kept twse_twtauu, dropped twse_twt49u", self.out)
        self.assertIn("corporate actions: 2323 2026-11-02: kept twse_twtauu, dropped finmind_par_value", self.out)

    def test_events_sorted_by_date(self):
        self.ex.add("twse_twt49u", "2026-11-20", ["115年11月20日", "2453", "凌群", "60.00", "57.00"])
        self.ex.add("twse_twt49u", "2026-10-20", ["115年10月20日", "2453", "凌群", "62.00", "60.00"])
        self.assertEqual([d for d, _ in self.fetch()["2453"]], ["2026-10-20", "2026-11-20"])

    def test_uncached_counts_requests(self):
        self.assertEqual(uncached(self.fetcher, "2026-10-15", "2026-11-27", "2026-11-28"), 8)
        self.fetch()
        self.assertEqual(uncached(self.fetcher, "2026-10-15", "2026-11-27", "2026-11-28"), 4)


if __name__ == "__main__":
    unittest.main()
