"""Unit tests for mops.py on trimmed MOPS fixtures and a scripted fetcher (no network)."""

import http.client
import sys
import unittest
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cache import NoDataError  # noqa: E402
from mops import (REVENUE_FILES, ThrottledError, cached, conversion_prices, deadline, due_seasons,  # noqa: E402
                  fetch_income, fetch_revenue, has_code_header, page, parse_conversion_prices, parse_income,
                  parse_revenue, price_on, revenue_rows, standalone)
from helpers import fixture  # noqa: E402

HEADER_ONLY = "<table><tr><th>公司<br>代號</th><th>公司名稱</th></tr></table>"


def inc(revenue, op_income, eps):
    return {"revenue": revenue, "op_income": op_income, "pretax": None, "net_income": None, "net_parent": None,
            "eps": eps}


def revenue_html(code, name, note):
    cells = [code, name, "1,000", "900", "800", "11.11", "25.00", "9,000", "8,000", "12.50", note]
    return ("<table><tr><th>產業別：水泥工業</th><th>單位：千元</th></tr></table><table><tr align=right>"
            + "".join(f"<td>{c}</td>" for c in cells) + "</tr></table>")


class MopsFetcher:
    """Serves `pages[source]` (else a header-only page) through the caller's validator, recording each call, and
    caches it in `store` like cache.Fetcher; `fetched` lists the (source, key) pairs that went to the network."""

    def __init__(self, pages):
        self.pages = pages
        self.calls, self.fetched, self.store = [], [], {}

    def keys(self, source):
        return sorted(k for s, k in self.store if s == source)

    def get(self, source, key, url, *, encoding, validate, form=None, refresh=False):
        self.calls.append({"source": source, "key": key, "url": url, "encoding": encoding, "form": form,
                           "refresh": refresh})
        if not refresh and (source, key) in self.store:
            return self.store[(source, key)]
        text = self.pages.get(source, HEADER_ONLY)
        if not validate(text):
            raise NoDataError(source)
        self.fetched.append((source, key))
        self.store[(source, key)] = text
        return text


class Revenue(unittest.TestCase):
    def test_parse_revenue(self):
        rows = {r["code"]: r for r in parse_revenue(fixture("mops_sii_115_10_0.html", "cp950"))}
        r = rows["1101"]
        self.assertEqual((r["revenue"], r["revenue_last_year"], r["yoy_pct"], r["industry"], r["note"]),
                         (16357176, 13882248, 17.82, "水泥工業", None))
        self.assertIsNotNone(rows["1303"]["note"])
        self.assertNotIn("合計", rows)

    def test_parse_revenue_industry_per_block(self):
        rows = {r["code"]: r for r in parse_revenue(fixture("mops_sii_115_10_0.html", "cp950"))}
        self.assertEqual((len(rows), rows["1303"]["industry"], rows["1102"]["industry"]), (25, "塑膠工業", "水泥工業"))

    def test_name_star_stripped_and_blank_note_none(self):
        (r,) = parse_revenue(revenue_html("2330", "台積電*", "&nbsp;"))
        self.assertEqual((r["name"], r["note"], r["revenue"]), ("台積電", None, 1000))

    def test_revenue_rows_oldest_first(self):
        oct_, sep = parse_revenue(revenue_html("2330", "a", "-")), parse_revenue(revenue_html("2330", "a", "-"))
        sep[0]["revenue"] = 950.0
        self.assertEqual(revenue_rows({(2026, 10): oct_, (2026, 9): sep})["2330"],
                         [{"revenue_year": 2026, "revenue_month": 9, "revenue": 950.0},
                          {"revenue_year": 2026, "revenue_month": 10, "revenue": 1000.0}])

    def test_code_header_matches_across_br(self):    # both MOPS pages print the header as 公司<br>代號
        self.assertEqual((has_code_header("<th>公司<br>代號</th>"), has_code_header("<p>查詢無資料</p>")),
                         (True, False))

    def test_fetch_revenue_files_and_refresh(self):
        f = MopsFetcher({"rev_sii_0": fixture("mops_sii_115_10_0.html", "cp950")})
        rows = fetch_revenue(f, 2026, 10, "2026-11-23", "2026-11-23", True)
        self.assertEqual(len(rows), 25)
        self.assertEqual([(c["source"], c["key"], c["encoding"], c["refresh"]) for c in f.calls],
                         [(s, "2026-10@2026-11-23", "cp950", True) for s in
                          ("rev_sii_0", "rev_sii_1", "rev_otc_0", "rev_otc_1", "rev_rotc_0")])
        self.assertEqual(f.calls[4]["url"], "https://mopsov.twse.com.tw/nas/t21/rotc/t21sc03_115_10_0.html")
        fetch_revenue(f, 2026, 9, "2026-11-23", "2026-11-23", True)     # refreshed only until the 25th of the next month
        self.assertEqual((f.calls[5]["url"], f.calls[5]["refresh"]),
                         ("https://mopsov.twse.com.tw/nas/t21/sii/t21sc03_115_9_0.html", False))


class Income(unittest.TestCase):
    def test_parse_income_templates(self):
        gen, other = parse_income(fixture("mops_t163sb04_sii_115_03.html", "utf-8"))
        self.assertEqual((gen["1101"]["revenue"], gen["1101"]["op_income"], gen["1101"]["eps"]),
                         (112522875, 9571599, 0.63))
        self.assertTrue({"2801", "1409"} <= other)
        self.assertNotIn("1409", gen)

    def test_parse_income_all_fields(self):
        gen, _ = parse_income(fixture("mops_t163sb04_sii_115_03.html", "utf-8"))
        self.assertEqual(gen["1101"], {"revenue": 112522875, "op_income": 9571599, "pretax": 11467348,
                                       "net_income": 7921300, "net_parent": 5089876, "eps": 0.63})

    def test_parse_income_partial_general_header_is_other(self):   # property insurers print 稅前純益（純損）
        head = ["公司代號", "公司名稱", "營業收入", "營業成本", "營業費用", "營業利益（損失）", "營業外收入及支出",
                "繼續營業單位稅前純益（純損）", "本期淨利（淨損）", "淨利（淨損）歸屬於母公司業主", "基本每股盈餘（元）"]
        cells = ["2816", "旺旺保", "8,116,878", "1", "1", "987,339", "1", "1,006,663", "1", "1", "1.00"]
        page = ("<table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr><tr>"
                + "".join(f"<td>{c}</td>" for c in cells) + "</tr></table>")
        self.assertEqual(parse_income(page), ({}, {"2816"}))

    def test_standalone_differencing(self):
        ytd = {(2026, 1): {"X": inc(100, 10, 1.0)}, (2026, 2): {"X": inc(250, 30, 2.5)},
               (2026, 3): {"X": inc(400, 45, 4.0)}}
        out = standalone(ytd)["X"]
        self.assertEqual([q["revenue"] for q in out], [100, 150, 150])
        self.assertEqual([q["op_income"] for q in out], [10, 20, 15])

    def test_standalone_skips_undifferenceable(self):
        ytd = {(2026, 1): {"X": inc(100, 10, 1.0)}, (2026, 3): {"X": inc(400, 45, 4.0)}}
        self.assertEqual([(q["year"], q["season"]) for q in standalone(ytd)["X"]], [(2026, 1)])

    def test_standalone_none_field_stays_none(self):
        ytd = {(2025, 4): {"X": inc(900, 90, 9.0)}, (2025, 3): {"X": inc(600, None, 6.0)}}
        q4 = standalone(ytd)["X"][-1]
        self.assertEqual((q4["season"], q4["revenue"], q4["op_income"], q4["pretax"]), (4, 300, None, None))

    def test_deadlines(self):
        self.assertEqual([deadline(2026, s) for s in (1, 2, 3, 4)],
                         ["2026-05-15", "2026-08-14", "2026-11-14", "2027-03-31"])

    def test_due_seasons(self):
        s = due_seasons("2026-11-23")
        self.assertEqual((s[0], s[-1], len(s)), ((2024, 3), (2026, 3), 9))
        self.assertEqual(due_seasons("2026-11-13")[-1], (2026, 2))

    def test_fetch_income_form_and_refresh(self):
        f = MopsFetcher({"inc_sii": fixture("mops_t163sb04_sii_115_03.html", "utf-8")})
        gen, other = fetch_income(f, 2026, 3, "2026-11-23", "2026-11-23", True)
        self.assertEqual((gen["1101"]["eps"], {"2801", "1409"} <= other), (0.63, True))
        self.assertEqual(f.calls[0], {
            "source": "inc_sii", "key": "2026-Q3@2026-11-23", "url": "https://mopsov.twse.com.tw/mops/web/ajax_t163sb04",
            "encoding": "utf-8", "refresh": True,
            "form": {"encodeURIComponent": "1", "step": "1", "firstin": "1", "off": "1", "isQuery": "Y",
                     "TYPEK": "sii", "year": "115", "season": "03"}})
        self.assertEqual([c["source"] for c in f.calls], ["inc_sii", "inc_otc"])
        fetch_income(f, 2026, 2, "2026-11-23", "2026-11-23", True)      # refreshed only until 30 days after its deadline
        self.assertEqual((f.calls[2]["key"], f.calls[2]["refresh"]), ("2026-Q2@2026-11-23", False))



class Copies(unittest.TestCase):       # known issue M15: a page is kept per fetch date, so a rerun reads what was known
    URL = "https://mopsov.twse.com.tw/nas/t21/sii/t21sc03_115_10_0.html"

    def read(self, f, cutoff):
        return page(f, "rev_sii_0", "2026-10", self.URL, encoding="cp950", refresh=False, cutoff=cutoff,
                    today="2026-11-30")

    def test_refresh_keys_on_fetch_date(self):
        f = MopsFetcher({"rev_sii_0": fixture("mops_sii_115_10_0.html", "cp950")})
        sources = [f"rev_{board}_{kind}" for board, kind in REVENUE_FILES]
        fetch_revenue(f, 2026, 10, "2026-11-15", "2026-11-14", True)      # the first live run
        f.fetched.clear()
        fetch_revenue(f, 2026, 10, "2026-11-15", "2026-11-23", False)     # a past run never fetches
        self.assertEqual(f.fetched, [])
        fetch_revenue(f, 2026, 10, "2026-11-23", "2026-11-23", True)      # a live run inside the window
        self.assertEqual(f.fetched, [(s, "2026-10@2026-11-23") for s in sources])
        f.fetched.clear()
        fetch_revenue(f, 2026, 10, "2026-11-29", "2026-11-26", True)      # past the 25th of the next month
        self.assertEqual(f.fetched, [])
        self.assertEqual(f.keys("rev_sii_0"), ["2026-10@2026-11-14", "2026-10@2026-11-23"])

    def test_stepped_back_live_run_reads_copy_before_cutoff(self):    # final review: a Monday run writing Friday
        f = MopsFetcher({"rev_sii_0": fixture("mops_sii_115_10_0.html", "cp950")})
        fetch_revenue(f, 2026, 10, "2026-11-22", "2026-11-21", True)      # the Saturday run
        f.fetched.clear()
        fetch_revenue(f, 2026, 10, "2026-11-22", "2026-11-23", True)      # inside the window, past the cutoff
        self.assertEqual(f.fetched, [])

    def test_reads_newest_copy_on_or_before_cutoff(self):
        f = MopsFetcher({})
        a, b, c = (revenue_html(code, "x", "-") for code in ("2001", "2002", "2003"))
        for day, text in (("2026-11-14", a), ("2026-11-21", b), ("2026-11-28", c)):
            f.store[("rev_sii_0", f"2026-10@{day}")] = text
        self.assertEqual([self.read(f, cutoff) for cutoff in ("2026-11-22", "2026-11-28", "2026-11-14")], [b, c, a])
        self.assertEqual(self.read(f, "2026-11-13"), a)             # nothing that old: the oldest copy
        self.assertEqual(f.fetched, [])

    def test_legacy_unversioned_page_is_read(self):       # pages before methodology 1.4 carry no fetch date
        f = MopsFetcher({})
        old, new = revenue_html("2001", "x", "-"), revenue_html("2002", "x", "-")
        f.store[("rev_sii_0", "2026-10")] = old
        f.store[("rev_sii_0", "2026-10@2026-11-28")] = new
        self.assertEqual((self.read(f, "2026-11-22"), self.read(f, "2026-11-29")), (old, new))
        self.assertEqual((cached(f, "rev_sii_0", "2026-10"), cached(f, "rev_sii_0", "2026-1")), (True, False))
        self.assertEqual(f.fetched, [])



class Blocked(MopsFetcher):
    """A MopsFetcher whose network plays `outcomes` in order, the last one repeating: a page, or an exception to
    raise. It records each wait instead of sleeping."""

    def __init__(self, *outcomes):
        super().__init__({})
        self.outcomes, self.sleeps = list(outcomes), []

    def sleep(self, seconds):
        self.sleeps.append(seconds)

    def get(self, source, key, url, *, encoding, validate, form=None, refresh=False):
        if not refresh and (source, key) in self.store:
            return self.store[(source, key)]
        out = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(out, BaseException):
            raise out
        if not validate(out):
            raise NoDataError(f"{source}/{key}")
        self.fetched.append((source, key))
        self.store[(source, key)] = out
        return out


BLOCK = "<html><p>FOR SECURITY REASONS, THIS PAGE CAN NOT BE ACCESSED!</p></html>"   # MOPS's throttle page


class Throttle(unittest.TestCase):     # known issues M9 and M20: MOPS answers a burst of requests without the table
    GOOD, OLD = (HEADER_ONLY + revenue_html(code, "x", "-") for code in ("2001", "2002"))     # pages that validate

    def read(self, f, source="rev_sii_0", refresh=True, stale=None):
        return page(f, source, "2026-10", Copies.URL, encoding="cp950", refresh=refresh, cutoff="2026-11-29",
                    today="2026-11-30", stale=stale)

    def test_throttled_page_backs_off_then_raises(self):
        f = Blocked(BLOCK)
        with self.assertRaises(ThrottledError) as cm:
            self.read(f, refresh=False)
        self.assertIsInstance(cm.exception, NoDataError)                # exit 3, like an unpublished table
        self.assertIn("rev_sii_0/2026-10: no table after 4 attempts, waiting 60, 180, 600 s", str(cm.exception))
        self.assertEqual((f.sleeps, f.keys("rev_sii_0")), ([60, 180, 600], []))

    def test_throttle_recovers_on_retry(self):
        f = Blocked(BLOCK, self.GOOD)
        self.assertEqual(self.read(f, refresh=False), self.GOOD)
        self.assertEqual((f.sleeps, f.keys("rev_sii_0")), ([60], ["2026-10@2026-11-30"]))

    def test_failed_refresh_falls_back_to_older_copy(self):
        f = Blocked(BLOCK)
        f.store[("rev_sii_0", "2026-10@2026-11-21")] = self.OLD
        f.store[("rev_sii_1", "2026-10")] = self.OLD
        stale = []
        self.assertEqual(self.read(f, stale=stale), self.OLD)
        self.assertEqual(stale, [{"page": "rev_sii_0/2026-10", "copy": "2026-11-21"}])
        self.assertEqual(f.sleeps, [60, 180, 600])
        self.assertEqual(self.read(f, "rev_sii_1", stale=stale), self.OLD)    # later pages of the run try once
        self.assertEqual(stale[1:], [{"page": "rev_sii_1/2026-10", "copy": "legacy"}])
        self.assertEqual(f.sleeps, [60, 180, 600])

    def test_network_failure_on_refresh_falls_back(self):
        f = Blocked(urllib.error.URLError("reset"))
        f.store[("rev_sii_0", "2026-10")] = self.OLD
        stale = []
        self.assertEqual(self.read(f, stale=stale), self.OLD)
        self.assertEqual((stale, f.sleeps), ([{"page": "rev_sii_0/2026-10", "copy": "legacy"}], []))
        with self.assertRaises(urllib.error.URLError):                  # the fetcher already retried
            self.read(Blocked(urllib.error.URLError("reset")))

    def test_every_network_error_on_refresh_falls_back(self):   # final review: Fetcher retries these too
        for exc in (TimeoutError("read"), http.client.RemoteDisconnected("closed"),
                    http.client.IncompleteRead(b"<ta", 100)):
            with self.subTest(exc=type(exc).__name__):
                f = Blocked(exc)
                f.store[("rev_sii_0", "2026-10")] = self.OLD
                stale = []
                self.assertEqual(self.read(f, stale=stale), self.OLD)
                self.assertEqual((stale, f.sleeps), ([{"page": "rev_sii_0/2026-10", "copy": "legacy"}], []))


CB_HEAD = ("代碼", "簡稱", "類型", "轉(交)換價格", "轉(交)換股數", "重設日期(起迄日期)", "重設幅度%", "累積重設幅度%")


def cb_page(*rows):
    """A t120sg06 conversion-price page: a th header row, then td rows as MOPS prints them."""
    return ("<table><tr>" + "".join(f"<th>{h}</th>" for h in CB_HEAD) + "</tr>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>")


# 99332 中鼎二 as MOPS listed it on 2026-11-30, newest first
CHUNG_DING = cb_page(("99332", "中鼎二", "反稀釋", "43.60", "2,293", "115/09/14", "0.00", "0.00"),
                     ("99332", "中鼎二", "反稀釋", "45.20", "2,212", "115/07/08", "0.00", "0.00"),
                     ("99332", "中鼎二", "反稀釋", "45.50", "2,197", "114/08/23", "0.00", "0.00"),
                     ("99332", "中鼎二", "掛牌", "51.80", "1,930", "113/07/23", "0.00", "0.00"))
HUANG_PU = cb_page(("25283", "皇普三", "反稀釋", "34.90", "2,865", "115/08/03", "0.00", "0.00"),
                   ("25283", "皇普三", "掛牌", "46.40", "2,155", "113/12/31", "0.00", "0.00"))
NO_MATCH = "<html><body><center>轉(交)換公司債轉(交)換價格查詢</center><p>查無符合資料</p></body></html>"


class ConversionPrices(unittest.TestCase):     # known issue M23: resets lower the price TPEx lists at issuance
    def prices(self, f, bonds, asof="2026-11-27", today="2026-11-28", refresh=True):
        return conversion_prices(f, bonds, asof, today, refresh)

    def test_parse_conversion_prices(self):
        self.assertEqual(parse_conversion_prices(CHUNG_DING), [("2026-09-14", 43.6), ("2026-07-08", 45.2),
                                                               ("2025-08-23", 45.5), ("2024-07-23", 51.8)])
        self.assertEqual(parse_conversion_prices(NO_MATCH), [])

    def test_range_date_cell_takes_its_first_date(self):     # 重設日期(起迄日期) can hold a range
        page_ = cb_page(("25283", "皇普三", "重設", "38.00", "2,631", "115/10/01~115/10/07", "-5.00", "-5.00"))
        self.assertEqual(parse_conversion_prices(page_), [("2026-10-01", 38.0)])

    def test_price_in_effect_on_asof(self):
        rows = parse_conversion_prices(CHUNG_DING)
        self.assertEqual([price_on(rows, d) for d in ("2026-09-13", "2026-09-14", "2026-11-27", "2024-07-22")],
                         [45.2, 43.6, 43.6, None])

    def test_live_run_fetches_today_and_past_run_reads_cache(self):
        f = MopsFetcher({"cb_price": CHUNG_DING})
        self.assertEqual(self.prices(f, ["99332"]), ({"99332": 43.6}, []))
        self.assertEqual(f.fetched, [("cb_price", "99332@2026-11-28")])
        self.assertEqual(f.calls[0]["form"]["bond_id"], "99332")
        # a past week reads the cached copy: its rows carry effective dates, so a later copy cannot leak
        self.assertEqual(self.prices(f, ["99332"], asof="2026-09-11", today="2026-11-30", refresh=False),
                         ({"99332": 45.2}, []))
        self.assertEqual(f.fetched, [("cb_price", "99332@2026-11-28")])
        self.prices(f, ["99332", "25283"], asof="2026-09-11", today="2026-11-30", refresh=False)
        self.assertEqual(f.fetched[1:], [("cb_price", "25283@2026-11-30")])     # no copy yet, so it is fetched

    def test_failed_fetch_falls_back_to_cached_copy(self):
        f = Blocked(BLOCK)
        f.store[("cb_price", "99332@2026-11-21")] = CHUNG_DING
        self.assertEqual(self.prices(f, ["99332"]), ({"99332": 43.6}, []))

    def test_no_table_is_unknown_and_not_cached(self):
        f = Blocked(NO_MATCH)
        self.assertEqual(self.prices(f, ["99332"]), ({}, ["99332"]))
        self.assertEqual(f.keys("cb_price"), [])

    def test_network_error_stops_further_fetches(self):     # Fetcher already spent 130 s retrying the first one
        f = Blocked(urllib.error.URLError("reset"), CHUNG_DING)
        f.store[("cb_price", "25283@2026-11-21")] = HUANG_PU
        self.assertEqual(self.prices(f, ["99332", "25283", "61301"]), ({"25283": 34.9}, ["99332", "61301"]))
        self.assertEqual(f.fetched, [])


if __name__ == "__main__":
    unittest.main()
