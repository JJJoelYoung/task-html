"""Unit tests for shortlist.py: hysteresis selection, deep metrics cache, BUY proxy, and tiers (no network)."""

import io
import json
import sys
import tempfile
import unittest
import urllib.error
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shared import NotPublishedError, QuotaError  # noqa: E402
from shortlist import DEEP_FIELDS, buy_proxy, cb_dilution, deep_metrics, select, tier  # noqa: E402

BUILD = {"gaps": ["g1"], "price": {"metrics": {"close": 120.0}},
         "valuation": {"PER": {"p50": 15.0, "current_percentile": 40.0},
                       "PBR": {"current": 2.0, "p90": 3.0, "current_percentile": 55.0}},
         "financials": {"core_baseline": {"ntm_eps": 10.0, "applicable": True, "high_volatility": False},
                        "cash_conversion": 0.9},
         "institutional": {"cost_zone": {"low": 100.0, "high": 110.0}}}


def rows(passing=(), failing=()):
    """Ranked rows: trend-pass codes get rank_trend 1, 2, … in order, and trend-fail codes likewise."""
    out = [{"code": c, "trend_ok": True, "rank_trend": i} for i, c in enumerate(passing, 1)]
    return out + [{"code": c, "trend_ok": False, "rank_trend": i} for i, c in enumerate(failing, 1)]


def with_code_at(code, rank, n=45):
    names = [f"P{i}" for i in range(1, n + 1)]
    names[rank - 1] = code
    return names


class Select(unittest.TestCase):
    def test_incumbent_stays_within_40(self):
        self.assertIn("B", select(rows(with_code_at("B", 35)), {"B"})[0])
        self.assertNotIn("C", select(rows(with_code_at("C", 25)), {"B"})[0])
        self.assertNotIn("B", select(rows(with_code_at("B", 41)), {"B"})[0])
        self.assertIn("B", select(rows(with_code_at("B", 40)), {"B"})[0])     # the stay bound is inclusive

    def test_entrants_are_top_20(self):
        actionable, _ = select(rows(with_code_at("X", 21)), set())
        self.assertEqual(actionable, [f"P{i}" for i in range(1, 21)])

    def test_incumbent_failing_trend_leaves_actionable(self):
        actionable, left = select(rows(passing=["P1"], failing=["B"]), {"B"})
        self.assertEqual((actionable, left), (["P1"], ["B"]))

    def test_cap_30_keeps_best_ranks(self):
        prev = {f"P{i}" for i in range(21, 36)}
        actionable, _ = select(rows([f"P{i}" for i in range(1, 46)]), prev)
        self.assertEqual(actionable, [f"P{i}" for i in range(1, 31)])

    def test_order_follows_rank_not_input(self):
        r = rows([f"P{i}" for i in range(1, 6)])[::-1]
        self.assertEqual(select(r, set())[0], [f"P{i}" for i in range(1, 6)])

    def test_left_watch_top_10(self):
        _, left = select(rows(passing=["A"], failing=[f"F{i}" for i in range(1, 16)])[::-1], set())
        self.assertEqual(left, [f"F{i}" for i in range(1, 11)])


DM = {"cb_applicable": True, "ntm_eps": 10, "per_p50": 15, "close": 120, "pbr_now": 2.0, "pbr_p90": 3.0}


class Proxy(unittest.TestCase):
    def test_buy_proxy(self):                           # PER leg 1.25 is below PBR leg 1.5
        proxy, basis = buy_proxy(DM)
        self.assertAlmostEqual(proxy, 25.0)
        self.assertEqual(basis, "per_p50")

    def test_buy_proxy_capped_at_pbr_p90(self):         # 9933 at w48: the PER leg alone gave +120.1%
        proxy, basis = buy_proxy({"cb_applicable": True, "ntm_eps": 6.33, "per_p50": 18.81, "close": 54.1,
                                  "pbr_now": 1.99, "pbr_p90": 2.2})
        self.assertAlmostEqual(proxy, (2.2 / 1.99 - 1) * 100)
        self.assertEqual(basis, "pbr_p90")

    def test_buy_proxy_tie_is_per_basis(self):          # both legs 1.25
        self.assertEqual(buy_proxy(dict(DM, pbr_p90=2.5))[1], "per_p50")

    def test_buy_proxy_none_when_not_applicable(self):
        for change in ({"cb_applicable": False}, {"ntm_eps": -1}, {"per_p50": 0}, {"close": None}, {"ntm_eps": None},
                       {"pbr_now": None}, {"pbr_now": -0.5}, {"pbr_p90": 0}):
            self.assertEqual(buy_proxy(dict(DM, **change)), (None, None), change)

    def test_dilution_lowers_only_the_per_leg(self):
        self.assertAlmostEqual(buy_proxy(DM, 0.25)[0], 0.0)                           # 10 ÷ 1.25 × 15 ÷ 120
        capped = dict(DM, close=100.0, pbr_p90=2.4)                                    # PER leg 1.5, PBR leg 1.2
        proxy, basis = buy_proxy(capped, 0.1)
        self.assertAlmostEqual(proxy, 20.0)
        self.assertEqual(basis, "pbr_p90")

    def test_tier_rules(self):
        self.assertEqual(tier("actionable", True, set(), 16.0), "A")
        self.assertEqual(tier("actionable", True, set(), 15.0), "B")
        self.assertEqual(tier("actionable", True, {"attention"}, 30.0), "B")
        self.assertEqual(tier("left_watch", False, set(), 30.0), "B")
        self.assertEqual(tier("actionable", False, set(), 30.0), "B")
        self.assertEqual(tier("actionable", True, set(), None), "B")
        self.assertEqual(tier("actionable", True, {"tib", "cash_offering", "exception_lane"}, 30.0), "A")
        for flag in ("disposition", "periodic_auction", "one_off_revenue"):
            self.assertEqual(tier("actionable", True, {flag}, 30.0), "B", flag)


BOND = {"bond": "99332", "outstanding": 5_999_900_000.0, "conversion_price": 51.8, "end": "2029-07-23"}


class Dilution(unittest.TestCase):
    def test_cb_dilution_in_the_money(self):
        self.assertAlmostEqual(cb_dilution([BOND], 54.1, 962_011_700, "2026-11-27"),
                               5_999_900_000 / 51.8 / 962_011_700)

    def test_cb_dilution_skips_out_of_money_and_ended(self):
        self.assertEqual(cb_dilution([BOND], 51.8, 1e9, "2026-11-27"), 0.0)          # at the price is not in the money
        self.assertEqual(cb_dilution([dict(BOND, end="2026-11-26")], 54.1, 1e9, "2026-11-27"), 0.0)
        self.assertEqual(cb_dilution([dict(BOND, end="2026-11-27")], 54.1, 1e9, "2026-11-27"),
                         5_999_900_000 / 51.8 / 1e9)                                   # convertible through its end date
        self.assertEqual(cb_dilution([], None, None, "2026-11-27"), 0.0)

    def test_cb_dilution_unknown(self):
        self.assertIsNone(cb_dilution([BOND], None, 1e9, "2026-11-27"))
        self.assertIsNone(cb_dilution([BOND], 54.1, None, "2026-11-27"))


class Deep(unittest.TestCase):
    def test_deep_metrics_cached(self):
        calls = []

        def build(code, peers, asof):
            calls.append((code, peers, asof))
            return BUILD

        with tempfile.TemporaryDirectory() as tmp:
            first = deep_metrics("2330", "2026-11-20", Path(tmp), build=build)
            second = deep_metrics("2330", "2026-11-20", Path(tmp), build=build)
            path = Path(tmp) / "finmind" / "2026-11-20" / "2330.json"
            self.assertTrue(path.exists())
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), BUILD)
        self.assertEqual(calls, [("2330", [], "2026-11-20")])
        self.assertEqual(first, second)
        self.assertEqual(first, {"close": 120.0, "per_p50": 15.0, "per_pct": 40.0, "pbr_pct": 55.0, "pbr_now": 2.0, "pbr_p90": 3.0,
                                 "ntm_eps": 10.0,
                                 "cb_applicable": True, "cb_high_vol": False, "cash_conversion": 0.9,
                                 "cost_zone": {"low": 100.0, "high": 110.0}, "gaps": ["g1"]})

    def test_deep_metrics_missing_sections_are_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            dm = deep_metrics("1101", "2026-11-20", Path(tmp), build=lambda c, p, a: {"gaps": [], "valuation": None})
        self.assertEqual((dm["per_p50"], dm["ntm_eps"], dm["cb_applicable"], dm["gaps"]), (None, None, None, []))

    def test_quota_error_propagates_and_caches_nothing(self):
        def build(code, peers, asof):
            raise QuotaError("quota")

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(QuotaError):
                deep_metrics("2330", "2026-11-20", Path(tmp), build=build)
            self.assertFalse((Path(tmp) / "finmind" / "2026-11-20" / "2330.json").exists())

    def test_build_behind_asof_is_not_published(self):     # final review I3: FinMind has not added asof yet
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(NotPublishedError) as caught:
                deep_metrics("2330", "2026-11-20", Path(tmp), build=lambda c, p, a: dict(BUILD, asof="2026-11-19"))
            self.assertFalse((Path(tmp) / "finmind").exists())
            dm = deep_metrics("2330", "2026-11-20", Path(tmp), build=lambda c, p, a: dict(BUILD, asof="2026-11-20"))
        self.assertIn("2026-11-19", str(caught.exception))
        self.assertEqual(dm["close"], 120.0)

    def test_failed_build_gives_empty_metrics_uncached(self):     # final review I5: one name never stops the week
        def build(code, peers, asof):
            raise IndexError("list index out of range")

        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()) as out:
            dm = deep_metrics("2330", "2026-11-20", Path(tmp), build=build)
            self.assertFalse((Path(tmp) / "finmind").exists())
        self.assertEqual(dm, dict(dict.fromkeys(DEEP_FIELDS),
                                  gaps=["deep metrics unavailable: IndexError: list index out of range"]))
        self.assertEqual(buy_proxy(dm), (None, None))
        self.assertIn("deep metrics unavailable for 2330", out.getvalue())

    def test_network_and_unpublished_errors_propagate(self):     # a rerun resumes from the cache
        for error in (urllib.error.URLError("down"), ConnectionResetError("reset"), NotPublishedError("W20")):
            def build(code, peers, asof, error=error):
                raise error

            with tempfile.TemporaryDirectory() as tmp, self.subTest(error=type(error).__name__):
                with self.assertRaises(type(error)):
                    deep_metrics("2330", "2026-11-20", Path(tmp), build=build)


if __name__ == "__main__":
    unittest.main()
