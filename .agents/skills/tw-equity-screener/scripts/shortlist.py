"""L5 shortlist with hysteresis, FinMind deep metrics per shortlisted stock, the BUY proxy, and L6 tiers."""

import json
import os

import shared

RED_FLAGS = {"disposition", "attention", "periodic_auction", "one_off_revenue"}
TIER_A_PROXY = 15.0
CB_GAP = "CB dilution unknown: NTM EPS is not diluted"
CB_PRICE_GAP = "CB {bond}: conversion price after resets unknown, issuance price used"
DEEP_FIELDS = {                     # field -> path in the fetch.build output
    "close": ("price", "metrics", "close"),
    "per_p50": ("valuation", "PER", "p50"),
    "per_pct": ("valuation", "PER", "current_percentile"),
    "pbr_pct": ("valuation", "PBR", "current_percentile"),
    "pbr_now": ("valuation", "PBR", "current"),
    "pbr_p90": ("valuation", "PBR", "p90"),
    "ntm_eps": ("financials", "core_baseline", "ntm_eps"),
    "cb_applicable": ("financials", "core_baseline", "applicable"),
    "cb_high_vol": ("financials", "core_baseline", "high_volatility"),
    "cash_conversion": ("financials", "cash_conversion"),
    "cost_zone": ("institutional", "cost_zone"),
    "gaps": ("gaps",),
}


def select(ranked, prev_actionable, enter=20, stay=40, cap=30, left_n=10):
    """(actionable codes, left-side watch codes), each ordered by rank_trend."""
    passing = sorted((r for r in ranked if r["trend_ok"]), key=lambda r: r["rank_trend"])
    failing = sorted((r for r in ranked if not r["trend_ok"]), key=lambda r: r["rank_trend"])
    actionable = [r["code"] for r in passing
                  if r["rank_trend"] <= enter or (r["code"] in prev_actionable and r["rank_trend"] <= stay)]
    return actionable[:cap], [r["code"] for r in failing[:left_n]]


def _dig(d, path):
    for key in path:
        if not isinstance(d, dict):
            return None
        d = d.get(key)
    return d


def deep_metrics(code, asof, cache_dir, build=shared.fetch_build):
    """DEEP_FIELDS from fetch.build(code, [], asof), cached whole at {cache_dir}/finmind/{asof}/{code}.json.

    QuotaError, NotPublishedError, and network errors propagate, so a rerun resumes from the cache. Any other
    build failure (FinMind lacks a section for this name) gives every field None and a gap, and is not cached."""
    path = cache_dir / "finmind" / asof / f"{code}.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        try:
            data = build(code, [], asof)
        except (shared.QuotaError, shared.NotPublishedError, OSError):
            raise
        except Exception as e:
            print(f"deep metrics unavailable for {code}: {type(e).__name__}: {e}", flush=True)
            return dict(dict.fromkeys(DEEP_FIELDS), gaps=[f"deep metrics unavailable: {type(e).__name__}: {e}"])
        if data.get("asof", asof) < asof:       # every shortlisted code traded on asof (L1), so FinMind is behind
            raise shared.NotPublishedError(f"FinMind prices for {code} end at {data['asof']}, before {asof}; "
                                           "FinMind usually adds a day in the evening, so rerun later")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, path)
    return {field: _dig(data, p) for field, p in DEEP_FIELDS.items()}


def _positive(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x > 0


def cb_dilution(bonds, close, shares, asof):
    """In-the-money convertible shares as a fraction of `shares`: 0.0 without bonds, None when it cannot be known.

    A bond counts when its conversion price (in effect on `asof`, after resets) is below the close and its
    conversion period has not ended before `asof`."""
    if not bonds:
        return 0.0
    if not _positive(close) or not _positive(shares):
        return None
    convertible = sum(b["outstanding"] / b["conversion_price"] for b in bonds
                      if b["conversion_price"] < close and (b["end"] is None or b["end"] >= asof))
    return convertible / shares


def buy_proxy(dm, dilution=0.0):
    """(proxy, basis): (min(PER leg, PBR leg) − 1) × 100 and the binding leg, or (None, None).

    PER leg = NTM core baseline EPS ÷ (1 + dilution) × own 5-year PER P50 ÷ close. PBR leg = own 5-year PBR P90 ÷
    current PBR, undiluted since the band formed on undiluted book value per share; it mirrors tw-equity-report's
    implied cross-multiple check. basis is "pbr_p90" only when the PBR leg is strictly lower."""
    eps, p50, close, pbr_now, pbr_p90 = (dm.get(k) for k in ("ntm_eps", "per_p50", "close", "pbr_now", "pbr_p90"))
    if dm.get("cb_applicable") is not True or not all(_positive(x) for x in (eps, p50, close, pbr_now, pbr_p90)):
        return None, None
    per_leg, pbr_leg = eps / (1 + dilution) * p50 / close, pbr_p90 / pbr_now
    return ((pbr_leg - 1) * 100, "pbr_p90") if pbr_leg < per_leg else ((per_leg - 1) * 100, "per_p50")


def tier(list_name, trend_ok, flags, proxy):
    ok = list_name == "actionable" and trend_ok and not (set(flags) & RED_FLAGS)
    return "A" if ok and proxy is not None and proxy > TIER_A_PROXY else "B"
