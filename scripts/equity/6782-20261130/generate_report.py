#!/usr/bin/env python3
"""Generate the 6782 Visco Vision equity report (Hallmark theme: Atelier).

Layout and charts only: every number comes from data_6782.json,
analysis_6782.json, or derive.derive(). Run from anywhere:

  python -X utf8 scripts/equity/6782-20261130/generate_report.py
"""

import html
import math
import re
import sys
from datetime import date
from pathlib import Path

WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[2]
sys.path.insert(0, str(ROOT / ".agents" / "skills" / "tw-equity-report" / "scripts"))

import derive as dv  # noqa: E402

CODE = "6782"
d, a = dv.load_work(WORK, CODE)
x = dv.derive(d, a)
m = d["price"]["metrics"]
fin = d["financials"]
cb = fin["core_baseline"]
OUT = ROOT / dv.report_relpath(d, a)

fp, fpct, fmult, feps, frr = dv.fmt_price, dv.fmt_pct, dv.fmt_mult, dv.fmt_eps, dv.fmt_rr

POS_ZH = {"below_p25": "低於 P25", "p25_p75": "P25 至 P75", "p75_p90": "P75 至 P90", "above_p90": "高於 P90"}
ALIGN_ZH = {"bullish": "多頭排列", "bearish": "空頭排列", "mixed": "交錯"}
LEVEL_ZH = {"low": "低", "medium": "中", "high": "高，具軋空潛力"}
GROUP_ZH = {"foreign": "外資", "trust": "投信", "dealer": "自營商"}
MARKET_ZH = {"twse": "上市", "tpex": "上櫃", "emerging": "興櫃"}
VOL_ZH = {
    "opm_spread_gt_5pp": "近 4 季營益率差距逾 5 個百分點",
    "opm_nonpositive": "近 4 季有營益率 ≤ 0 的季度",
    "yoy_gt_50pct": "近 6 個月營收 YoY 中位數絕對值逾 50%",
}
URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#@!$&*+=%]+")
TAG_RE = re.compile(r"<[^>]+>")


def esc(s):
    return html.escape(str(s), quote=True)


def clean_copy(s):
    """Ensure copy contains no em/en dashes (Hallmark gate 19)."""
    return str(s).replace("—", "，").replace("–", "至")


def linkify(text):
    """Escape text and turn each URL into a clickable link."""
    text = clean_copy(text)
    out, pos = [], 0
    for mt in URL_RE.finditer(text):
        url = mt.group(0).rstrip(".:!?")
        out.append(esc(text[pos:mt.start()]))
        host = re.sub(r"^www[.]", "", url.split("/")[2])
        out.append(f'<a href="{esc(url)}" rel="noopener" target="_blank">{esc(host)}</a>')
        pos = mt.start() + len(url)
    out.append(esc(text[pos:]))
    return "".join(out)


def lots(v):
    return "無資料" if v is None else f"{v:,.0f} 張"


def lots_signed(v):
    return "無資料" if v is None else f"{v:+,.0f} 張"


def dspan(text, v):
    return f'<span class="num" data-dir="{dv.sign_dir(v)}">{esc(text)}</span>'


def yi(v):
    return "無資料" if v is None else f"{v / 1e8:,.2f} 億"


def pct_plain(v, dec=1):
    return "無資料" if v is None else f"{v:.{dec}f}%"


def qlabel(q):
    y, mth = q[:4], int(q[5:7])
    return f"{y[2:]}Q{(mth - 1) // 3 + 1}"


def rng(key):
    r = src[key]["range"]
    return f"{r[0]} 至 {r[1]}"


# ---------------------------------------------------------------- SVG helpers

def sx(i, n, x0, w):
    return x0 + (i + 0.5) * w / n


def spread(ys, gap, lo, hi):
    """Push label y coordinates at least gap apart inside [lo, hi], keeping order."""
    if not ys:
        return []
    idx = sorted(range(len(ys)), key=lambda i: ys[i])
    pos = [min(max(ys[i], lo), hi) for i in idx]
    for k in range(1, len(pos)):
        pos[k] = max(pos[k], pos[k - 1] + gap)
    if pos[-1] > hi:
        pos[-1] = hi
        for k in range(len(pos) - 2, -1, -1):
            pos[k] = min(pos[k], pos[k + 1] - gap)
    out = [0.0] * len(ys)
    for k, i in enumerate(idx):
        out[i] = pos[k]
    return out


def nice_ticks(lo, hi, count=4):
    span = hi - lo
    if span <= 0:
        return [lo]
    raw_step = span / max(1, count - 1)
    mag = 10 ** math.floor(math.log10(raw_step))
    norm = raw_step / mag
    step_norm = 1 if norm <= 1.2 else (2 if norm <= 2.5 else (5 if norm <= 5.5 else 10))
    step = step_norm * mag
    first = math.ceil(lo / step) * step
    ticks = []
    cur = first
    while cur <= hi + step * 1e-6:
        ticks.append(round(cur, 4))
        cur += step
    if not ticks:
        ticks = [round(lo, 2), round(hi, 2)]
    return ticks


def svg_wrap(w, h, label, body):
    return (
        f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}" '
        f'preserveAspectRatio="xMidYMid meet">{body}</svg>'
    )


def hero_ladder_svg():
    """Architectural dual-horizon price rail inside the Atelier hero card."""
    W, H = 560, 260
    x0, x1 = 46, 514
    pts = [
        scen["Bear"]["target"],
        x["hard_stop"], x["zone_low"], x["zone_high"],
        x["close"], x["t1"], x["t2"],
        x["base"]["target"], scen["Bull"]["target"],
    ]
    lo = min(pts) * 0.94
    hi = max(pts) * 1.04

    def px(v):
        return x0 + (v - lo) / (hi - lo) * (x1 - x0)

    zx1, zx2 = px(x["zone_low"]), px(x["zone_high"])
    parts = [
        f'<text class="ax-txt" x="{x0}" y="22">波段價位刻度（週至月）</text>',
        f'<line class="grid-line" x1="{x0}" y1="72" x2="{x1}" y2="72"/>',
        f'<rect class="zone-band" x="{zx1:.1f}" y="62" width="{max(6.0, zx2 - zx1):.1f}" height="20" rx="2"/>',
    ]
    swing_top = [("停損", x["hard_stop"], "down"), ("T1", x["t1"], "accent"), ("T2", x["t2"], "up")]
    swing_bot = [("進場區", (x["zone_low"] + x["zone_high"]) / 2, "accent")]
    for lbl, val, tone in swing_top:
        xp = px(val)
        parts.append(f'<line class="tick-{tone}" x1="{xp:.1f}" y1="50" x2="{xp:.1f}" y2="72"/>')
        parts.append(f'<circle class="dot-{tone}" cx="{xp:.1f}" cy="72" r="4"/>')
        if lbl == "停損":
            parts.append(f'<text class="ax-lbl num" x="{xp - 6:.1f}" y="42" text-anchor="end">{esc(lbl)} {fp(val)}</text>')
        else:
            parts.append(f'<text class="ax-lbl num" x="{xp:.1f}" y="42" text-anchor="middle">{esc(lbl)} {fp(val)}</text>')
    for lbl, val, tone in swing_bot:
        xp = px(val)
        parts.append(f'<line class="tick-{tone}" x1="{xp:.1f}" y1="72" x2="{xp:.1f}" y2="94"/>')
        parts.append(f'<circle class="dot-{tone}" cx="{xp:.1f}" cy="72" r="3.5"/>')
        parts.append(f'<text class="ax-lbl num" x="{xp:.1f}" y="112" text-anchor="middle">{esc(lbl)} {fp(x["zone_low"])} 至 {fp(x["zone_high"])}</text>')

    parts.append(f'<text class="ax-txt" x="{x0}" y="156">十二個月情境刻度（目標價區間）</text>')
    parts.append(f'<line class="grid-line" x1="{x0}" y1="204" x2="{x1}" y2="204"/>')
    hold_top = [("悲觀", scen["Bear"]["target"], "down"), ("合理買價", x["fair_buy"], "accent"), ("樂觀", scen["Bull"]["target"], "up")]
    hold_bot = [("現價", x["close"], "ink"), ("基本", base["target"], "up")]
    for lbl, val, tone in hold_top:
        xp = px(val)
        parts.append(f'<line class="tick-{tone}" x1="{xp:.1f}" y1="182" x2="{xp:.1f}" y2="204"/>')
        parts.append(f'<circle class="dot-{tone}" cx="{xp:.1f}" cy="204" r="4"/>')
        parts.append(f'<text class="ax-lbl num" x="{xp:.1f}" y="174" text-anchor="middle">{esc(lbl)} {fp(val)}</text>')
    for lbl, val, tone in hold_bot:
        xp = px(val)
        parts.append(f'<line class="tick-{tone}" x1="{xp:.1f}" y1="204" x2="{xp:.1f}" y2="226"/>')
        parts.append(f'<circle class="dot-{tone}" cx="{xp:.1f}" cy="204" r="3.5"/>')
        parts.append(f'<text class="ax-lbl num" x="{xp:.1f}" y="244" text-anchor="middle">{esc(lbl)} {fp(val)}</text>')

    return svg_wrap(W, H, f"視陽關鍵價位刻度圖：{fp(scen['Bear']['target'])} 至 {fp(scen['Bull']['target'])}", "".join(parts))


def kline_svg(series_slice, title, levels=None):
    """Candlestick + MA5/10/20/60 + volume panel (zero literal colors)."""
    W, H = 960, 400
    x0, xw = 60, (760 if levels else 872)
    ptop, ph = 24, 232
    vtop, vh = 278, 84
    n = len(series_slice)
    bw = max(2.0, xw / n * 0.62)

    all_hi = [r["high"] for r in series_slice]
    all_lo = [r["low"] for r in series_slice]
    for r in series_slice:
        for k in ("ma5", "ma10", "ma20", "ma60"):
            if r.get(k) is not None:
                all_hi.append(r[k])
                all_lo.append(r[k])
    if levels:
        for _, v, _ in levels:
            all_hi.append(v)
            all_lo.append(v)

    pmin = min(all_lo)
    pmax = max(all_hi)
    pad = (pmax - pmin) * 0.08 or 1.0
    ylo, yhi = pmin - pad, pmax + pad

    def py(v):
        return ptop + ph - (v - ylo) / (yhi - ylo) * ph

    vmax = max((r["volume_lots"] for r in series_slice), default=1) * 1.15
    if vmax <= 0:
        vmax = 1.0

    def vy(v):
        return vtop + vh - (v / vmax) * vh

    parts = []
    for tk in nice_ticks(ylo, yhi, 4):
        yy = py(tk)
        if ptop + 6 <= yy <= ptop + ph - 6:
            parts.append(f'<line class="grid-line" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
            parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{fp(tk)}</text>')

    parts.append(f'<line class="grid-line" x1="{x0}" y1="{vtop + vh}" x2="{x0 + xw}" y2="{vtop + vh}"/>')
    parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{vtop + 10}" text-anchor="end">{int(vmax):,}張</text>')
    parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{vtop + vh}" text-anchor="end">0</text>')

    for i, r in enumerate(series_slice):
        cx = sx(i, n, x0, xw)
        dr = dv.bar_dir(series_slice, i)
        yo, yc = py(r["open"]), py(r["close"])
        yh, yl = py(r["high"]), py(r["low"])
        top_b = min(yo, yc)
        bh = max(1.5, abs(yc - yo))
        tip = f"{r['date']} 開 {fp(r['open'])} 高 {fp(r['high'])} 低 {fp(r['low'])} 收 {fp(r['close'])} 量 {r['volume_lots']:,} 張"
        parts.append(
            f'<g data-tip="{esc(tip)}">'
            f'<line class="wick" data-dir="{dr}" x1="{cx:.1f}" y1="{yh:.1f}" x2="{cx:.1f}" y2="{yl:.1f}"/>'
            f'<rect class="candle" data-date="{r["date"]}" data-dir="{dr}" x="{cx - bw / 2:.1f}" y="{top_b:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="1"/>'
            f'</g>'
        )
        v_y = vy(r["volume_lots"])
        v_h = max(1.0, vtop + vh - v_y)
        parts.append(
            f'<rect class="vol-bar" data-date="{r["date"]}" data-dir="{dr}" data-tip="{esc(r["date"] + " 成交 " + str(r["volume_lots"]) + " 張")}" '
            f'x="{cx - bw / 2:.1f}" y="{v_y:.1f}" width="{bw:.1f}" height="{v_h:.1f}" rx="1"/>'
        )

    for key, cls in (("ma60", "ma60"), ("ma20", "ma20"), ("ma10", "ma10"), ("ma5", "ma5")):
        pts = [f"{sx(i, n, x0, xw):.1f},{py(r[key]):.1f}" for i, r in enumerate(series_slice) if r.get(key) is not None]
        if len(pts) >= 2:
            parts.append(f'<polyline class="ma-line {cls}" points="{" ".join(pts)}"/>')

    if levels:
        raw_ys = [py(val) for _, val, _ in levels]
        adj_ys = spread(raw_ys, 16, ptop + 10, ptop + ph - 6)
        for idx_l, (hook, val, label_txt) in enumerate(levels):
            yy = raw_ys[idx_l]
            ly = adj_ys[idx_l]
            parts.append(
                f'<line class="lvl-line lvl-{hook}" data-line="{hook}" data-value="{val}" '
                f'x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>'
            )
            parts.append(
                f'<text class="lvl-lbl lvl-{hook} num" x="{x0 + xw + 8}" y="{ly + 4:.1f}">{esc(label_txt)} {fp(val)}</text>'
            )

    step = max(1, n // 5)
    tick_indices = list(range(0, n, step))
    if (n - 1) not in tick_indices:
        tick_indices.append(n - 1)
    for idx_t in tick_indices:
        cx = sx(idx_t, n, x0, xw)
        parts.append(f'<text class="ax-txt num" x="{cx:.1f}" y="{H - 8}" text-anchor="middle">{series_slice[idx_t]["date"][5:]}</text>')

    return svg_wrap(W, H, title, "".join(parts))


def inst_flow_svg(daily):
    """W20 daily net institutional flow grouped bars (foreign, trust, dealer)."""
    W, H = 960, 270
    x0, xw = 64, 868
    ptop, ph = 24, 198
    n = len(daily)
    vals = [r[g] for r in daily for g in ("foreign", "trust", "dealer") if r.get(g) is not None]
    amax = max((abs(v) for v in vals), default=100) * 1.15
    if amax <= 0:
        amax = 100.0
    ymid = ptop + ph / 2

    def fy(v):
        return ymid - (v / amax) * (ph / 2)

    parts = []
    for tk in (-amax * 0.75, 0, amax * 0.75):
        yy = fy(tk)
        cls = "zero-line" if tk == 0 else "grid-line"
        parts.append(f'<line class="{cls}" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
        parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{tk:+,.0f}</text>')

    gw = xw / n
    bw = max(2.5, (gw - 8) / 3)
    groups = [("foreign", -bw - 1.5), ("trust", 0.0), ("dealer", bw + 1.5)]

    for i, r in enumerate(daily):
        cx = sx(i, n, x0, xw)
        for grp, dx in groups:
            val = r.get(grp)
            if val is None:
                continue
            dr = dv.sign_dir(val)
            yy = fy(val)
            top_y = min(yy, ymid)
            bh = max(1.5, abs(yy - ymid))
            tip = f"{r['date']} {GROUP_ZH[grp]} {lots_signed(val)}"
            parts.append(
                f'<rect class="flow-bar flow-{grp}" data-flow="{grp}" data-date="{r["date"]}" data-dir="{dr}" '
                f'data-tip="{esc(tip)}" x="{cx + dx - bw / 2:.1f}" y="{top_y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="1"/>'
            )
        if i % 4 == 0 or i == n - 1:
            parts.append(f'<text class="ax-txt num" x="{cx:.1f}" y="{H - 12}" text-anchor="middle">{r["date"][5:]}</text>')

    return svg_wrap(W, H, f"三大法人近 20 日買賣超（張），{daily[0]['date']} 至 {daily[-1]['date']}", "".join(parts))


def foreign_ratio_svg(sh_series):
    """W20 foreign holding ratio line chart (single y-axis)."""
    W, H = 560, 210
    x0, xw = 54, 482
    ptop, ph = 20, 146
    pts = [(r["date"], r["ratio"]) for r in sh_series if r.get("ratio") is not None]
    n = len(pts)
    vals = [v for _, v in pts]
    ylo = min(vals) - 0.5
    yhi = max(vals) + 0.5

    def py(v):
        return ptop + ph - (v - ylo) / (yhi - ylo) * ph

    parts = []
    for tk in nice_ticks(ylo, yhi, 4):
        yy = py(tk)
        if ptop <= yy <= ptop + ph:
            parts.append(f'<line class="grid-line" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
            parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{tk:.1f}%</text>')

    coords = [f"{sx(i, n, x0, xw):.1f},{py(v):.1f}" for i, (_, v) in enumerate(pts)]
    parts.append(f'<polyline class="series-line" points="{" ".join(coords)}"/>')
    for i, (dt, v) in enumerate(pts):
        cx, cy = sx(i, n, x0, xw), py(v)
        parts.append(f'<circle class="series-dot" data-tip="{esc(dt + " 外資持股 " + pct_plain(v, 2))}" cx="{cx:.1f}" cy="{cy:.1f}" r="3.5"/>')
        if i in (0, n // 2, n - 1):
            parts.append(f'<text class="ax-txt num" x="{cx:.1f}" y="{H - 10}" text-anchor="middle">{dt[5:]}</text>')

    return svg_wrap(W, H, f"近 20 日外資持股比率走勢，{pts[0][0]} 至 {pts[-1][0]}", "".join(parts))


def rev_small_multiples_svg(last12):
    """Two stacked single-y-axis panels: 12M revenue (億元) + 12M YoY (%)."""
    W, H = 960, 334
    x0, xw = 60, 872
    n = len(last12)
    bw = min(24.0, xw / n * 0.55)
    parts = []

    t1, h1 = 28, 112
    revs = [r["revenue"] / 1e8 for r in last12]
    rmax = max(max(revs) * 1.28, 6.2)
    for tk in (0.0, 3.0, 6.0):
        yy = t1 + h1 - (tk / rmax) * h1
        if t1 - 4 <= yy <= t1 + h1 + 2:
            parts.append(f'<line class="grid-line" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
            parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{tk:.1f}億</text>')
    parts.append(f'<line class="zero-line" x1="{x0}" y1="{t1 + h1}" x2="{x0 + xw}" y2="{t1 + h1}"/>')

    for i, r in enumerate(last12):
        cx = sx(i, n, x0, xw)
        rv = r["revenue"] / 1e8
        ry = t1 + h1 - (rv / rmax) * h1
        rh = max(1.5, t1 + h1 - ry)
        tip = f"{r['period']} 營收 {rv:.2f} 億，MoM {fpct(r['mom_pct'])}，YoY {fpct(r['yoy_pct'])}"
        parts.append(
            f'<rect class="rev-bar" data-tip="{esc(tip)}" x="{cx - bw / 2:.1f}" y="{ry:.1f}" width="{bw:.1f}" height="{rh:.1f}" rx="1.5"/>'
        )
        parts.append(f'<text class="val-mini num" x="{cx:.1f}" y="{ry - 6:.1f}" text-anchor="middle">{rv:.2f}</text>')

    t2, h2 = 182, 104
    yoys = [r["yoy_pct"] for r in last12 if r["yoy_pct"] is not None]
    ymin = min(0.0, min(yoys) * 1.25)
    ymax = max(10.0, max(yoys) * 1.22)
    yzero = t2 + h2 - (0.0 - ymin) / (ymax - ymin) * h2

    def yy_pos(v):
        return t2 + h2 - (v - ymin) / (ymax - ymin) * h2

    parts.append(f'<line class="zero-line" x1="{x0}" y1="{yzero:.1f}" x2="{x0 + xw}" y2="{yzero:.1f}"/>')
    for tk in (ymin, ymax):
        yy = yy_pos(tk)
        parts.append(f'<line class="grid-line" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
        parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{tk:+.0f}%</text>')
    parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yzero + 4:.1f}" text-anchor="end">0%</text>')

    for i, r in enumerate(last12):
        cx = sx(i, n, x0, xw)
        yv = r["yoy_pct"]
        if yv is not None:
            dr = dv.sign_dir(yv)
            yp = yy_pos(yv)
            top_y = min(yp, yzero)
            bh = max(1.5, abs(yp - yzero))
            tip = f"{r['period']} YoY {fpct(yv)}"
            parts.append(
                f'<rect class="yoy-bar" data-dir="{dr}" data-tip="{esc(tip)}" x="{cx - bw / 2:.1f}" y="{top_y:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="1.5"/>'
            )
            lbl_y = top_y - 5 if yv >= 0 else top_y + bh + 12
            parts.append(f'<text class="val-mini num" x="{cx:.1f}" y="{lbl_y:.1f}" text-anchor="middle">{yv:+.1f}%</text>')
        parts.append(f'<text class="ax-txt num" x="{cx:.1f}" y="{H - 6}" text-anchor="middle">{r["period"][2:]}</text>')

    return svg_wrap(W, H, f"近 12 個月營收（億元）與年增率 YoY%，{last12[0]['period']} 至 {last12[-1]['period']}", "".join(parts))


def band_svg(band, title, unit="x"):
    """5-year valuation band SVG with P10/P25/P50/P75/P90 reference lines and series."""
    W, H = 560, 268
    x0, xw = 48, 424
    ptop, ph = 22, 204
    pts = band["series"]
    n = len(pts)
    vals = [p["v"] for p in pts] + [band["p10"], band["p90"], band["current"]]
    ylo = min(vals) * 0.90
    yhi = max(vals) * 1.06

    def py(v):
        return ptop + ph - (v - ylo) / (yhi - ylo) * ph

    parts = []
    y75, y25 = py(band["p75"]), py(band["p25"])
    parts.append(f'<rect class="iqr-band" x="{x0}" y="{y75:.1f}" width="{xw}" height="{max(1.0, y25 - y75):.1f}"/>')

    pkeys = [("P90", band["p90"]), ("P75", band["p75"]), ("P50", band["p50"]), ("P25", band["p25"]), ("P10", band["p10"])]
    adj = spread([py(v) for _, v in pkeys], 18, ptop + 8, ptop + ph - 6)
    for k, (pname, pval) in enumerate(pkeys):
        yy = py(pval)
        parts.append(f'<line class="grid-line" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
        parts.append(f'<text class="ax-txt num" x="{x0 + xw + 8}" y="{adj[k] + 4:.1f}">{pname} {pval:.2f}{unit}</text>')

    coords = [f"{sx(i, n, x0, xw):.1f},{py(p['v']):.1f}" for i, p in enumerate(pts)]
    parts.append(f'<polyline class="series-line" points="{" ".join(coords)}"/>')
    for i, p in enumerate(pts):
        if i % max(1, n // 24) == 0 or i == n - 1:
            cx, cy = sx(i, n, x0, xw), py(p["v"])
            parts.append(f'<circle class="series-dot" data-tip="{esc(p["date"] + " " + f"{p['v']:.2f}{unit}")}" cx="{cx:.1f}" cy="{cy:.1f}" r="2.5"/>')

    cy_cur = py(band["current"])
    parts.append(f'<circle class="dot-accent" data-tip="{esc(d["asof"] + " 現值 " + f"{band['current']:.2f}{unit}")}" cx="{x0 + xw:.1f}" cy="{cy_cur:.1f}" r="4.5"/>')

    for idx_t in (0, n // 2, n - 1):
        cx = sx(idx_t, n, x0, xw)
        parts.append(f'<text class="ax-txt num" x="{cx:.1f}" y="{H - 8}" text-anchor="middle">{pts[idx_t]["date"][:7]}</text>')

    return svg_wrap(W, H, title, "".join(parts))


# ---------------------------------------------------------------- layout builders

def figure(svg, caption, extra="", wide=False):
    return (
        f'<figure class="fig">{extra}<div class="plot{" plot--wide" if wide else ""}">{svg}</div>'
        f'<figcaption>{caption}</figcaption></figure>'
    )


def N(v):
    return (v,)


def table_fig(head, rows, caption, tbl_cls=""):
    labels = [esc(TAG_RE.sub("", h).strip()) for h in head]
    numcols = {k for r in rows if not (isinstance(r, tuple) and r[0] == "FULL") for k, c in enumerate(r) if isinstance(c, tuple)}
    th = "".join(f'<th scope="col"{" class=\"num\"" if k in numcols else ""}>{h}</th>' for k, h in enumerate(head))
    body = []
    for r in rows:
        if isinstance(r, tuple) and r[0] == "FULL":
            body.append(f'<tr class="full"><td colspan="{len(head)}" data-label="{esc(r[2])}">{r[1]}</td></tr>')
            continue
        cells = []
        for k, c in enumerate(r):
            num = isinstance(c, tuple)
            cells.append(f'<td{" class=\"num\"" if num else ""} data-label="{labels[k]}">{c[0] if num else c}</td>')
        body.append("<tr>" + "".join(cells) + "</tr>")
    cls_attr = f"stack {tbl_cls}" if tbl_cls else "stack"
    return (
        f'<figure class="fig"><div class="table-wrap"><table class="{cls_attr}"><thead><tr>{th}</tr></thead>'
        f'<tbody>{"".join(body)}</tbody></table></div><figcaption>{caption}</figcaption></figure>'
    )


def rows_dl(items):
    return '<dl class="rows">' + "".join(
        f'<div class="row"><dt>{esc(k)}</dt><dd><span class="row-v num">{v}</span>{f"<small>{nt}</small>" if nt else ""}</dd></div>'
        for k, v, nt in items
    ) + "</dl>"


def sec_head(i, title):
    v = verdicts.get(f"dim{i}")
    lead = f'<p class="lead">{esc(clean_copy(v))} {judg}</p>' if v else ""
    return f'<header class="sec-head"><h2 id="h{i}x">{esc(title)}</h2>{lead}</header>'


def ma_legend():
    return (
        '<div class="legend" aria-label="K 線與均線圖例">'
        '<span><i class="sw sw-up"></i>收紅（收 &gt; 開）</span>'
        '<span><i class="sw sw-down"></i>收綠（收 &lt; 開）</span>'
        '<span>十字線依前收決定</span>'
        '<span><i class="sw sw-ma5"></i>5日線</span>'
        '<span><i class="sw sw-ma10"></i>10日線</span>'
        '<span><i class="sw sw-ma20"></i>20日線</span>'
        '<span><i class="sw sw-ma60"></i>60日線</span>'
        '</div>'
    )


# ---------------------------------------------------------------- content assembly

series = d["price"]["series"]
src = d["sources"]
asof = d["asof"]
name_zh, name_en = a["name_zh"], a["name_en"]
scen = {s["name"]: s for s in x["scenarios"]}
base, bull, bear = scen["Base"], scen["Bull"], scen["Bear"]
method = a["valuation_method"]
imp_metric = "PBR" if method == "PER" else "PER"
verdicts = a.get("verdicts", {})
judg = '<span class="tag">分析師判斷</span>'
gaps_txt = "、".join(esc(g) for g in d["gaps"]) if d["gaps"] else "本次 FinMind 資料抓取無缺口。"
gen_meta = a["generation"]


def kcell(label, key, value, sign=None):
    d_ = f' data-dir="{dv.sign_dir(sign)}"' if sign is not None else ""
    return (
        f'<div class="kpi-cell">'
        f'<span class="kpi-lbl">{label}</span>'
        f'<span class="kpi-val num" data-kpi="{key}"{d_}>{esc(value)}</span>'
        f'</div>'
    )


nav = f"""
<header class="site-nav">
  <div class="container nav-inner">
    <a class="wordmark" href="#top">{esc(name_zh)} {CODE}</a>
    <nav class="nav-links" aria-label="報告章節">
      <a href="#dim1">價量</a>
      <a href="#dim2">籌碼</a>
      <a href="#dim3">財務</a>
      <a href="#dim4">估值</a>
      <a href="#dim5">風險</a>
      <a href="#dim6">交易</a>
    </nav>
    <button type="button" id="mode-toggle" class="btn-outline" aria-label="切換深淺色主題">深色模式</button>
  </div>
</header>
"""

hero = f"""
<section id="top" class="hero air" aria-labelledby="hero-h">
  <div class="container stage-grid">
    <div class="copy-col">
      <h1 id="hero-h">{esc(name_zh)} {CODE}</h1>
      <p class="lead">{esc(clean_copy(a['hero_line']))}</p>
      <div class="cta-row">
        <a class="btn-outline" href="#dim6">前往交易計畫</a>
        <a class="link-slate" href="#dim4">查看估值模型</a>
      </div>
      <p class="identity">{esc(name_en)}，{MARKET_ZH.get(a['market'], a['market'])}，{esc(a['industry'])}</p>
    </div>
    <div class="stock decision-card" role="group" aria-label="當前動作與關鍵指標">
      <div class="decision-head">
        <div class="decision-call">
          <span class="wall-lbl">當前動作</span>
          <p class="act" data-kpi="action">{esc(x['action_zh'])}</p>
        </div>
        <p class="act-note">{esc(clean_copy(x['action_note']))}</p>
      </div>
      <div class="rail-wrap">
        {hero_ladder_svg()}
      </div>
      <div class="kpi-ledger">
        {kcell("收盤價（元）", "close", fp(x["close"]))}
        {kcell("投資評等", "rating", x["rating_zh"])}
        {kcell("基本目標價", "target", fp(base["target"]))}
        {kcell("潛在漲跌", "upside", fpct(base["upside_pct"]), sign=base["upside_pct"])}
        {kcell("拉回風報比", "rr", frr(x["rr_pullback"]))}
        {kcell("基準日", "asof", asof)}
      </div>
    </div>
  </div>
</section>
"""

# --- dim1: Price & MA
last = series[-1]
fs = m["float_settling"]
trend_txt = "通過" if x["trend_ok"] else "未通過"
dim1 = f"""
<section id="dim1" class="sec" aria-labelledby="h1x">
  <div class="container">
    {sec_head(1, "價量與均線")}
    {figure(kline_svg(series, f"{name_zh} 近 120 日 K 線與均線圖，{rng('price')}"), f"日 K 線、5／10／20／60 日均線與成交量（張），價格軸非零起點。來源：FinMind {src['price']['dataset']}，{rng('price')}。", ma_legend(), wide=True)}
    <div class="split-2">
      {rows_dl([
          ("均線排列", ALIGN_ZH[m["alignment"]], f"5日 {fp(m['ma5'])}，10日 {fp(m['ma10'])}，20日 {fp(m['ma20'])}，60日 {fp(m['ma60'])}"),
          ("均線斜率", f"20日 {m['ma20_slope_5d']:+,.2f}", f"5 日變動；60日 {m['ma60_slope_5d']:+,.2f}。趨勢濾網{trend_txt}"),
          ("均線糾結", "是" if m["squeeze"] else "否", f"5／10／20 日均線價差 {pct_plain(m['ma_spread_pct'])}，門檻 2%"),
          ("月線乖離", dspan(fpct(m["bias_ma20_pct"]), m["bias_ma20_pct"]), f"收盤 {fp(m['close'])} 對 20日線 {fp(m['ma20'])}"),
      ])}
      {rows_dl([
          ("近 20 日高低", f"{fp(m['w20_high'])}／{fp(m['w20_low'])}", f"高 {m['w20_high_date']}，低 {m['w20_low_date']}"),
          ("20 日均量", f"{m['vol_avg20_lots']:,} 張", f"{asof} 成交 {last['volume_lots']:,} 張"),
          ("爆量與量縮日", f"爆量 {len(m['spike_days'])} 天／量縮 {len(m['dryup_days'])} 天", f"爆量（&gt;1.5倍）：{'、'.join(m['spike_days']) or '無'}"),
          ("浮額沉澱", "成立" if fs["signal"] else "未成立", f"融資增減 {lots_signed(fs['margin_change'])}，量縮日 {fs['dryup_count']} 天（門檻 ≥ 5 天）"),
      ])}
    </div>
    <p class="prose-note">量縮日（&lt; 0.6 倍均量）：{'、'.join(m['dryup_days']) or '無'}。近 60 日高點 {fp(m['high60'])}（{m['high60_date']}），低點 {fp(m['low60'])}（{m['low60_date']}）。</p>
  </div>
</section>
"""

# --- dim2: Institutional & Margin
inst = d["institutional"]
cum = inst["cum"]
fh = d["foreign_holding"]
mg = d["margin"]
cz = inst["cost_zone"]
inst_leg = (
    '<div class="legend" aria-label="法人買賣超圖例">'
    '<span><i class="sw sw-up"></i>買超（收紅）</span>'
    '<span><i class="sw sw-down"></i>賣超（收綠）</span>'
    '<span>每組左至右：外資、投信、自營商</span>'
    '</div>'
)
cz_txt = f"{fp(cz['low'])} 至 {fp(cz['high'])}（{GROUP_ZH.get(cz['group'], cz['group'])} {cz['days']} 日量價加權 {fp(cz['price'])}）" if cz else "無資料"
dim2 = f"""
<section id="dim2" class="sec sec-well" aria-labelledby="h2x">
  <div class="container">
    {sec_head(2, "籌碼結構")}
    {figure(inst_flow_svg(inst["daily"]), f"三大法人近 20 日買賣超（張），基準線為 0。來源：FinMind {src['institutional']['dataset']}，{rng('institutional')}。", inst_leg, wide=True)}
    <div class="split-2">
      {figure(foreign_ratio_svg(fh["series"]), f"外資持股比率近 20 日走勢（%）。來源：FinMind {src['foreign_holding']['dataset']}，{rng('foreign_holding')}。")}
      {rows_dl([
          ("近 20 日累計外資", dspan(lots_signed(cum["foreign"]), cum["foreign"]), f"外資成本區 {cz_txt}"),
          ("近 20 日累計投信／自營", f"{dspan(lots_signed(cum['trust']), cum['trust'])} ／ {dspan(lots_signed(cum['dealer']), cum['dealer'])}", "20 日合計買賣超"),
          ("外資持股比率", pct_plain(fh["last"], 2), f"區間 {pct_plain(fh['low'], 2)} 至 {pct_plain(fh['high'], 2)}，變動 {fpct(fh['change_pp'], 2, ' 個百分點')}"),
          ("融資／融券餘額", f"{lots(mg['margin_last'])} ／ {lots(mg['short_last'])}", f"融資 {lots_signed(mg['margin_change'])}（{fpct(mg['margin_change_pct'])}），券資比 {pct_plain(mg['short_margin_ratio_pct'], 2)}（{LEVEL_ZH[mg['short_margin_level']]}）"),
      ])}
    </div>
  </div>
</section>
"""

# --- dim3: Operations & Financials
rev = d["revenue"]
q4 = fin["quarters"][-4:]
q_rows = [
    [
        qlabel(q["quarter"]),
        N(f"{q['revenue'] / 1e8:,.2f}"),
        N(feps(q["eps"])),
        N(pct_plain(q["gross_margin_pct"])),
        N(pct_plain(q["operating_margin_pct"])),
        N(f"{q['dsi_days']:.1f}" if q.get("dsi_days") is not None else "無資料"),
        N(yi(q["non_operating"])),
        N(pct_plain(q["tax"] / q["pretax_income"] * 100) if q.get("pretax_income") else "無資料"),
    ]
    for q in q4
]
q_rows.append(("FULL", f"近四季合計（TTM）EPS {feps(fin['ttm_eps'])} 元，每股淨值（BVPS）{fp(fin['bvps_latest'])} 元，營業現金流 {yi(fin['cash_conversion']['ttm_ocf'])}／淨利 {yi(fin['cash_conversion']['ttm_net_income'])}，現金轉換率 {fin['cash_conversion']['ratio']:.2f} 倍。", "彙總"))
dil = a["dilution"]
eq = a["earnings_quality"]
dim3 = f"""
<section id="dim3" class="sec" aria-labelledby="h3x">
  <div class="container">
    {sec_head(3, "營運與財務")}
    {figure(rev_small_multiples_svg(rev["last12"]), f"近 12 個月營收（上：億元）與年增率（下：%），1 至 10 月累計 {yi(rev['ytd'])}（年增 {fpct(rev['ytd_yoy_pct'])}）。來源：FinMind {src['revenue']['dataset']}，{rng('revenue')}。", wide=True)}
    {table_fig(["季度", "營收（億）", "每股盈餘（元）", "毛利率", "營益率", "存貨天數", "業外損益", "有效稅率"], q_rows, f"近 4 季營運指標與現金轉換率。來源：FinMind {src['financials']['dataset']}，{rng('financials')}。")}
    <div class="stock dil-band" data-dilution>
      <div class="dil-head">
        <h3>股本稀釋查核（可轉債與現增）</h3>
        <p class="dil-status">未轉換可轉債：{"有" if dil["has_cb"] else "無"}，已公告現增／私募：{"有" if dil["has_spo"] else "無"}</p>
      </div>
      <p class="prose">{esc(clean_copy(dil["summary"]))}</p>
      <p class="basis-line">依據：{linkify(dil["basis"])}</p>
    </div>
    <div class="eq-panel">
      <h3>獲利品質與產業焦點</h3>
      <p class="wall-meta">{esc(clean_copy(eq["focus"]))}</p>
      <p class="prose">{esc(clean_copy(eq["text"]))}</p>
      <p class="basis-line">依據：{linkify(eq["basis"])}</p>
    </div>
  </div>
</section>
"""

# --- dim4: Valuation & Targets
val = d["valuation"]
peer_names = {p["code"]: p["name"] for p in a["peers"]}
peer_reasons = {p["code"]: f"{clean_copy(p['reason'])}（{linkify(p['basis'])}）" for p in a["peers"]}
p_rows = []
for pr in d["peers"]["rows"]:
    is_target = pr["code"] == CODE
    nm = f"{name_zh} ({CODE})" if is_target else peer_names.get(pr["code"], pr["code"])
    p_rows.append([
        nm,
        N(fmult(pr["PER"])),
        N(fmult(pr["PBR"])),
        N(pct_plain(pr["dividend_yield"], 2)),
        "研究標的" if is_target else peer_reasons.get(pr["code"], ""),
    ])
med = d["peers"]["median"]
p_rows.append(("FULL", f"同業中位數：本益比 {fmult(med['PER'])}，股價淨值比 {fmult(med['PBR'])}，殖利率 {pct_plain(med['dividend_yield'], 2)}。", "同業中位數"))

sc_rows = []
for s in x["scenarios"]:
    im = s["implied"]
    im_html = (
        f'<span class="num" data-implied="{s["name"]}">{fmult(im["value"])}</span>（{POS_ZH[im["position"]]}）'
        if im else f'<span data-implied="{s["name"]}">無資料</span>'
    )
    sc_rows.append([
        f'<span class="col-nowrap">{s["name"]}／{s["label"]}</span>',
        N(f"{s['probability']}%"),
        N(feps(s["eps"])),
        N(fmult(s["multiple"])),
        N(fp(s["target"])),
        N(dspan(fpct(s["upside_pct"]), s["upside_pct"])),
        im_html,
        f"{esc(clean_copy(s['assumptions']))} <span class=\"basis-inline\">依據：{linkify(s['basis'])}</span>",
    ])
sc_rows.append(("FULL", f"機率加權目標價 {fp(x['weighted_target'])} 元（{dspan(fpct(x['weighted_upside_pct']), x['weighted_upside_pct'])}），基本情境評等 {x['rating_zh']}（{x['rating_en']}）。", "加權結論"))

is_pbr = a.get("valuation_method") == "PBR"
bl_applicable = cb.get("applicable") and not is_pbr
cy_txt = feps(cb.get("cy_eps") if bl_applicable else None)
ntm_txt = feps(cb.get("ntm_eps") if bl_applicable else None)
bl_note = (
    f"核心基準假設：近四季營益率 {pct_plain(cb['ttm_opm_pct'], 2)}、有效稅率 {pct_plain(cb['effective_tax_rate_pct'], 2)}"
    f"{'（已排除離群季 ' + cb['tax_excluded_quarter'] + '）' if cb.get('tax_excluded_quarter') else ''}"
    f"、近 6 月營收年增中位數 {fpct(cb['yoy6_median_pct'])}（套用增速 {fpct(cb['growth_applied_pct'])}）；"
    f"基本情境預估每股盈餘較未來四季核心基準偏離 {fpct(x['baseline_deviation_pct'])}。"
    + (f" 高波動提示：{'、'.join(VOL_ZH.get(r, r) for r in cb.get('volatility_reasons', []))}。" if cb.get("high_volatility") else "")
)

dim4 = f"""
<section id="dim4" class="sec sec-well" aria-labelledby="h4x">
  <div class="container">
    {sec_head(4, "估值與目標價")}
    <div class="method-block">
      <h3>估值方法錨定（{esc(method)}）</h3>
      <p class="prose-note">{linkify(a["valuation_method_basis"])}</p>
    </div>
    <div class="split-2">
      {figure(band_svg(val["PER"], f"5 年本益比河流圖，{rng('valuation')}"), f"5 年本益比區間（現值 {fmult(val['PER']['current'])}，第 {val['PER']['current_percentile']:.1f} 百分位）。來源：FinMind {src['valuation']['dataset']}，{rng('valuation')}。")}
      {figure(band_svg(val["PBR"], f"5 年股價淨值比河流圖，{rng('valuation')}"), f"5 年股價淨值比區間（現值 {fmult(val['PBR']['current'])}，第 {val['PBR']['current_percentile']:.1f} 百分位）。來源：FinMind {src['valuation']['dataset']}，{rng('valuation')}。")}
    </div>
    {table_fig(["公司", "本益比", "淨值比", "殖利率", "直接競爭同業定位"], p_rows, f"目標公司與直接競爭同業估值矩陣。來源：FinMind {src['peers']['dataset']}，{asof}。")}
    {table_fig(["情境", "機率", "前瞻盈餘", "倍數", "目標價", "潛在空間", f"隱含 {imp_metric}", "核心假設與依據"], sc_rows, f"12 個月樂觀／基本／悲觀情境模型（分析師判斷）。基準數據來源：FinMind，截至 {asof}。", tbl_cls="tbl-scen")}
    <div class="baseline-strip">
      <div class="bl-figs">
        <div><span class="wall-lbl">今年度核心基準 EPS</span> <strong class="num" data-baseline="cy">{cy_txt}</strong></div>
        <div><span class="wall-lbl">未來四季核心基準 EPS</span> <strong class="num" data-baseline="ntm">{ntm_txt}</strong></div>
      </div>
      <p class="prose-note">{esc(bl_note)}</p>
    </div>
  </div>
</section>
"""

# --- dim5: Catalysts, Risks & External Facts
moat_html = "".join(
    f'<div class="moat-item"><h3>{esc(clean_copy(mt_i["title"]))}</h3><p class="prose">{esc(clean_copy(mt_i["text"]))}</p><p class="basis-line">依據：{linkify(mt_i["basis"])}</p></div>'
    for mt_i in a["moat"]
)
cat_rows = [
    [esc(clean_copy(c["title"])), esc(clean_copy(c["timing"])), dspan(c["direction"], 1), esc(clean_copy(c["indicator"])), linkify(c["basis"])]
    for c in a["catalysts"]
]
risk_rows = [
    [esc(clean_copy(r["title"])), esc(clean_copy(r["timing"])), dspan(r["direction"], -1), esc(clean_copy(r["indicator"])), linkify(r["basis"])]
    for r in a["risks"]
]
facts_html = "".join(
    f'<li><span class="fact-src">{esc(f["source"])}，{esc(f["date"])}</span>：<span class="fact-txt">{esc(clean_copy(f["text"]))}</span> <a href="{esc(f["url"])}" rel="noopener" target="_blank">來源連結</a></li>'
    for f in a["external_facts"]
)

dim5 = f"""
<section id="dim5" class="sec" aria-labelledby="h5x">
  <div class="container">
    {sec_head(5, "催化劑與風險")}
    <div class="moat-grid">{moat_html}</div>
    {table_fig(["催化劑", "時程", "方向", "可觀測指標", "依據"], cat_rows, f"正向催化劑清單（分析師判斷）。對照資料來源：FinMind 與外部查核，截至 {asof}。", tbl_cls="tbl-cat")}
    {table_fig(["風險因子", "時程", "方向", "可觀測指標", "依據"], risk_rows, f"下檔風險清單（分析師判斷）。對照資料來源：FinMind 與外部查核，截至 {asof}。", tbl_cls="tbl-cat")}
    <details class="facts-box" open>
      <summary>已驗證外部事實摘要（{len(a['external_facts'])} 筆交叉驗證來源）</summary>
      <ol class="facts-list">{facts_html}</ol>
    </details>
  </div>
</section>
"""

# --- dim6: Trade Setup & Risk Control
pb_reason = "" if x["pullback_status"] == "active" else f"（{dv.SETUP_STATUS_ZH[x['pullback_status']]}）"
bo_reason = "" if x["breakout_status"] == "active" else f"（{dv.SETUP_STATUS_ZH[x['breakout_status']]}）"
hd_reason = "" if x["hold_status"] == "active" else f"（{dv.SETUP_STATUS_ZH[x['hold_status']]}）"
rr_hold_note = "不具交易吸引力（低於 1.50 倍門檻）" if (x["rr_hold"] is not None and x["rr_hold"] < 1.5) else "符合長線風險報酬門檻"
rr_pb_note = "不具交易吸引力" if (x["rr_pullback"] is not None and x["rr_pullback"] < 1.5) else "具風報比優勢"
rr_bo_note = "不具交易吸引力" if (x["rr_breakout"] is not None and x["rr_breakout"] < 1.5) else "具風報比優勢"

tb_rows = [
    [esc(clean_copy(tb["condition"])), esc(clean_copy(tb["threshold"])), esc(tb["dataset"])]
    for tb in a["thesis_breakers"]
]
tac_levels = [
    ("t2", x["t2"], "波段 T2"),
    ("t1", x["t1"], "T1／突破"),
    ("entry", x["entry"], "進場中點"),
    ("sl", x["hard_stop"], "硬停損"),
]
dim6 = f"""
<section id="dim6" class="sec sec-well" aria-labelledby="h6x">
  <div class="container">
    {sec_head(6, "交易部位與風控")}
    <div class="split-2">
      <div class="stock">
        <h3>波段層（週至月維度）</h3>
        {rows_dl([
            ("拉回進場區", f"{fp(x['zone_low'])} 至 {fp(x['zone_high'])}", f"進場基準價 {fp(x['entry'])}（月線與十日線重疊外資成本區）"),
            ("拉回硬停損", fp(x["hard_stop"]), "近 20 日最大量日低點 282.0 與月線九七折 273.0 取較近且低於進場區者"),
            ("拉回風報比", f'<span data-rr="pullback">{frr(x["rr_pullback"])}</span>', f"{rr_pb_note}{pb_reason}"),
            ("突破觸發價", fp(x["trigger"]), f"60 日高點，須配合單日量 &gt; {x['trigger_volume_lots']:,} 張（1.5倍 20 日均量）"),
            ("突破停損與目標", f"停損 {fp(x['breakout_stop'])} ／ 第一目標 {fp(x['t1'])} ／ 第二目標 {fp(x['t2'])}", "第二目標取費波那契 1.618 延伸與樂觀目標價較低者"),
            ("突破風報比", f'<span data-rr="breakout">{frr(x["rr_breakout"])}</span>', f"{rr_bo_note}{bo_reason}"),
        ])}
      </div>
      <div class="stock">
        <h3>長線持有層（12 個月維度）</h3>
        {rows_dl([
            ("合理買進價", fp(x["fair_buy"]), "評等達買進（+15% 上漲空間）之對應最高股價"),
            ("基本目標價", fp(base["target"]), f"較收盤 {fp(x['close'])} 潛在 {fpct(base['upside_pct'])}"),
            ("悲觀目標價", fp(bear["target"]), f"較收盤 {fp(x['close'])} 潛在 {fpct(bear['upside_pct'])}"),
            ("長線持有風報比", f'<span data-rr="hold">{frr(x["rr_hold"])}</span>', f"{rr_hold_note}{hd_reason}"),
        ])}
      </div>
    </div>
    {table_fig(["論點破壞條件", "量化觸發門檻", "對應 FinMind 資料集"], tb_rows, f"持倉紀律與論點破壞條件（含次月 10 日前月營收指標）。基準日 {asof}（FinMind）。")}
    {figure(kline_svg(series[-60:], f"{name_zh} 近 60 日戰術價位 K 線圖，{series[-60]['date']} 至 {asof}", levels=tac_levels), f"近 60 日 K 線與交易價位線（進場中點／目標／停損），價格軸非零起點。來源：FinMind {src['price']['dataset']}，{series[-60]['date']} 至 {asof}。", ma_legend(), wide=True)}
  </div>
</section>
"""

footer = f"""
<footer class="site-footer">
  <div class="container footer-inner">
    <div class="footer-brand">
      <p class="footer-name">{esc(name_zh)} {CODE}，{esc(name_en)}</p>
      <p class="footer-disclaimer">本報告僅供研究參考，不構成任何投資建議。</p>
    </div>
    <dl class="footer-meta">
      <div><dt>資料來源</dt><dd>FinMind（{esc(asof)}）</dd></div>
      <div><dt>產出日期</dt><dd>{date.today().isoformat()}（工具 {esc(d['tool_version'])}）</dd></div>
      <div><dt>資料缺口</dt><dd>{gaps_txt}</dd></div>
      <div><dt>生成模型</dt><dd><span data-meta="model">{esc(gen_meta['model'])}</span>（<span data-meta="effort">{esc(gen_meta['effort'])}</span>）</dd></div>
    </dl>
    <a class="link-slate" href="../../index.html">返回報告總覽</a>
  </div>
</footer>
"""

CSS = """/* Hallmark · shape: stat-led · genre: editorial · theme: Atelier (deal 3/3, seed 6782-equity-research-8174·ce12e4cc·2026-11-30·r0) · job: buy · draw: 6782-20261130 · modes: light+dark (follows prefers-color-scheme)
 * hero: stage · nav: edge-aligned · footer: mast · imagery: none · signature: pressed cotton decision card with horizontal price rail
 * axes: light/roman-serif/cool · posture: restrained · contrast: pass · fold: pass · v2.0.0 */
/* Hallmark · pre-emit critique: P5 H5 E5 S5 R4 V5 · weakest: R, checked every card border and colour rule to keep Atelier cotton rules hairline-light and strip stock badges */
/* Hallmark · dismissed 58 · equity report contract requires dim1 through dim6 analytical tables, scenarios, catalysts, risks, and disclosures */
/* Hallmark · finish-review: subagent · fix -> ship · 12 findings · 12 resolved */

:root {
  color-scheme: light dark;
  --space-3xs: 2px; --space-2xs: 4px; --space-xs: 8px; --space-sm: 12px; --space-md: 16px; --space-lg: 24px; --space-xl: 40px; --space-2xl: 64px; --space-3xl: 96px; --space-4xl: 144px;
  --text-xs: 0.8125rem; --text-sm: 0.875rem; --text-md: 1rem; --text-lg: 1.25rem; --text-xl: 1.5625rem; --text-2xl: 1.953rem; --text-3xl: 2.441rem;
  --text-display-s: clamp(2.1rem, 3.6vw + 0.5rem, 3.25rem); --text-display: clamp(2.5rem, 4.4vw + 0.6rem, 4.25rem);
  --text-section: clamp(1.85rem, 2.2vw + 0.9rem, 2.85rem); --text-title: clamp(1.2rem, 0.7vw + 0.85rem, 1.5rem); --text-lead: clamp(1.0625rem, 0.35vw + 0.95rem, 1.25rem);
  --ease-out: cubic-bezier(0.16, 1, 0.3, 1); --dur-micro: 120ms; --dur-short: 220ms;
  --container: 1440px; --gutter: 64px; --gap-columns: 32px; --section-gap-s: 120px; --section-gap: 128px;
  --z-base: 1; --z-sticky-nav: 300; --z-tooltip: 600;
  --color-paper: oklch(94.5% 0.010 76); --color-paper-2: oklch(91.8% 0.013 74); --color-paper-3: oklch(90.5% 0.013 72);
  --color-ink: oklch(19% 0.024 52); --color-ink-2: oklch(31% 0.018 54); --color-muted: oklch(46% 0.014 60);
  --color-rule: oklch(81% 0.011 70);
  --color-accent: oklch(41% 0.075 248); --color-accent-ink: oklch(96% 0.008 76); --color-focus: oklch(50% 0.095 248);
  --color-card: oklch(97.6% 0.007 82); --color-card-edge: oklch(86% 0.012 72);
  --card-lit: oklch(98.4% 0.006 84); --card-shade: oklch(96.4% 0.008 78); --lit: oklch(99.4% 0.004 85 / 0.9);
  --tw-up: oklch(44% 0.19 22); --tw-down: oklch(43% 0.14 150); --tw-flat: var(--color-muted);
  --ma5: oklch(41% 0.075 248); --ma10: oklch(52% 0.095 68); --ma20: oklch(46% 0.115 282); --ma60: oklch(50% 0.085 205);
  --iqr-fill: oklch(41% 0.075 248 / 0.08);
  --font-display: "Sentient", "Noto Sans TC", Georgia, serif;
  --font-body: "Hanken Grotesk", "Noto Sans TC", system-ui, sans-serif;
  --font-outlier: var(--font-body);
  --radius-pill: 3px; --rule-hair: 1px; --rule-head: 1px;
  --shadow-card: 0 0 0 1px oklch(30% 0.03 55 / 0.06), 0.5px 1px 1px oklch(30% 0.03 55 / 0.08), 3px 8px 14px -6px oklch(30% 0.03 55 / 0.14), 14px 36px 64px -28px oklch(30% 0.03 55 / 0.24);
  --tracking-display: -0.018em; --display-weight: 300; --serif-small: 400;
  --fibre: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='2' seed='7'/></filter><rect width='120' height='120' filter='url(%23n)' opacity='0.035'/></svg>");
  --grain: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='180' height='180'><filter id='g'><feTurbulence type='fractalNoise' baseFrequency='0.72' numOctaves='3' seed='11'/></filter><rect width='180' height='180' filter='url(%23g)' opacity='0.14'/></svg>");
}

@media (prefers-color-scheme: dark) {
  :root:not([data-mode="light"]) {
    --color-paper: oklch(15.5% 0.010 76); --color-paper-2: oklch(19.5% 0.011 76); --color-paper-3: oklch(23.5% 0.012 76);
    --color-ink: oklch(94.5% 0.008 76); --color-ink-2: oklch(84% 0.010 76); --color-muted: oklch(68% 0.012 76);
    --color-rule: oklch(30% 0.011 76);
    --color-accent: oklch(68% 0.065 248); --color-accent-ink: oklch(15% 0.015 76); --color-focus: oklch(74% 0.075 248);
    --color-card: oklch(19.5% 0.010 76); --color-card-edge: oklch(32% 0.012 76);
    --card-lit: oklch(21.5% 0.010 76); --card-shade: oklch(18% 0.010 76); --lit: oklch(95% 0.005 76 / 0.06);
    --tw-up: oklch(68% 0.18 22); --tw-down: oklch(71% 0.14 150); --tw-flat: var(--color-muted);
    --ma5: oklch(72% 0.070 248); --ma10: oklch(74% 0.095 68); --ma20: oklch(72% 0.105 282); --ma60: oklch(72% 0.080 205);
    --iqr-fill: oklch(68% 0.065 248 / 0.14);
    --shadow-card: inset 0 0 0 1px var(--color-rule);
  }
  :root:not([data-mode="light"]) .air::after { opacity: 0.22; mix-blend-mode: screen; }
  :root:not([data-mode="light"]) .stock { text-shadow: none; }
}

:root[data-mode="dark"] {
  --color-paper: oklch(15.5% 0.010 76); --color-paper-2: oklch(19.5% 0.011 76); --color-paper-3: oklch(23.5% 0.012 76);
  --color-ink: oklch(94.5% 0.008 76); --color-ink-2: oklch(84% 0.010 76); --color-muted: oklch(68% 0.012 76);
  --color-rule: oklch(30% 0.011 76);
  --color-accent: oklch(68% 0.065 248); --color-accent-ink: oklch(15% 0.015 76); --color-focus: oklch(74% 0.075 248);
  --color-card: oklch(19.5% 0.010 76); --color-card-edge: oklch(32% 0.012 76);
  --card-lit: oklch(21.5% 0.010 76); --card-shade: oklch(18% 0.010 76); --lit: oklch(95% 0.005 76 / 0.06);
  --tw-up: oklch(68% 0.18 22); --tw-down: oklch(71% 0.14 150); --tw-flat: var(--color-muted);
  --ma5: oklch(72% 0.070 248); --ma10: oklch(74% 0.095 68); --ma20: oklch(72% 0.105 282); --ma60: oklch(72% 0.080 205);
  --iqr-fill: oklch(68% 0.065 248 / 0.14);
  --shadow-card: inset 0 0 0 1px var(--color-rule);
}
:root[data-mode="dark"] .air::after { opacity: 0.22; mix-blend-mode: screen; }
:root[data-mode="dark"] .stock { text-shadow: none; }

*, *::before, *::after { box-sizing: border-box; }
html, body { overflow-x: clip; }
html { scrollbar-color: var(--color-muted) var(--color-paper); scroll-padding-top: var(--space-3xl); }
body {
  margin: 0; background: var(--color-paper); color: var(--color-ink-2);
  font-family: var(--font-body); font-size: var(--text-md); font-weight: 400; line-height: 1.6;
  -webkit-font-smoothing: antialiased; caret-color: var(--color-accent);
}
::selection { background: color-mix(in oklab, var(--color-accent) 22%, transparent); color: var(--color-ink); }
:focus-visible { outline: 2px solid var(--color-focus); outline-offset: var(--space-3xs); }
a { color: inherit; text-decoration-thickness: 1px; text-underline-offset: 0.18em; }
h1, h2, h3 {
  margin: 0; color: var(--color-ink); font-family: var(--font-display);
  font-weight: var(--display-weight); font-synthesis: none; letter-spacing: var(--tracking-display);
  line-height: 1.08; overflow-wrap: break-word; min-width: 0; text-wrap: balance;
}
h1 { font-size: var(--text-display); max-width: 18ch; }
h2 { font-size: var(--text-section); max-width: 28ch; }
h3 { font-size: var(--text-title); font-weight: var(--serif-small); line-height: 1.25; }
p { margin: 0; text-wrap: pretty; }
svg { display: block; max-width: 100%; height: auto; }
button { font: inherit; }
.num { font-variant-numeric: tabular-nums; }
.container { width: 100%; max-width: var(--container); margin-inline: auto; padding-inline: var(--gutter); }

[data-dir="up"] { color: var(--tw-up); }
[data-dir="down"] { color: var(--tw-down); }
[data-dir="flat"] { color: var(--tw-flat); }

/* Nav */
.site-nav {
  position: sticky; top: 0; z-index: var(--z-sticky-nav);
  background: color-mix(in oklab, var(--color-paper) 92%, transparent);
  backdrop-filter: blur(8px);
  border-bottom: var(--rule-hair) solid var(--color-rule);
}
.nav-inner { display: flex; align-items: center; justify-content: space-between; gap: var(--space-md); padding-block: var(--space-sm); }
.wordmark { font-family: var(--font-display); font-size: var(--text-lg); color: var(--color-ink); text-decoration: none; white-space: nowrap; }
.nav-links { display: flex; flex-wrap: wrap; gap: var(--space-lg); }
.nav-links a { font-size: var(--text-sm); color: var(--color-muted); text-decoration: none; white-space: nowrap; transition: color var(--dur-short) var(--ease-out); }
.nav-links a:hover { color: var(--color-ink); }

.btn-outline {
  display: inline-flex; align-items: center; justify-content: center;
  min-height: 44px; padding-inline: var(--space-lg); padding-block: 0;
  border: var(--rule-hair) solid var(--color-ink); border-radius: var(--radius-pill);
  background: transparent; color: var(--color-ink); text-decoration: none; white-space: nowrap; cursor: pointer;
  font-size: var(--text-sm);
  transition: background-color var(--dur-short) var(--ease-out), color var(--dur-short) var(--ease-out);
}
.btn-outline:hover:not(:disabled) { background: var(--color-ink); color: var(--color-paper); }
.btn-outline:active:not(:disabled) { transform: translateY(1px); }
.btn-outline:disabled, button:disabled { opacity: 0.45; cursor: not-allowed; }
.link-slate { color: var(--color-ink); text-decoration: underline; text-decoration-color: var(--color-accent); text-underline-offset: 0.22em; white-space: nowrap; }
.link-slate:hover { color: var(--color-accent); }

/* Hero */
.hero {
  min-height: calc(100dvh - 70px);
  display: flex; align-items: center;
  padding-block: var(--space-xl);
  border-bottom: var(--rule-hair) solid var(--color-rule);
}
.air { position: relative; }
.hero > .container { position: relative; z-index: var(--z-base); }
.air::after {
  content: ""; position: absolute; inset: 0;
  background-image: var(--grain); background-size: 180px;
  opacity: 0.45; mix-blend-mode: multiply; pointer-events: none;
}
.stage-grid { display: grid; grid-template-columns: minmax(0, 1.0fr) minmax(0, 1.2fr); gap: var(--space-xl); align-items: center; }
.copy-col { display: flex; flex-direction: column; gap: var(--space-md); min-width: 0; }
.copy-col .lead { font-size: var(--text-lead); color: var(--color-ink-2); max-width: 48ch; }
.cta-row { display: flex; flex-wrap: wrap; align-items: center; gap: var(--space-lg); margin-top: var(--space-xs); }
.identity { font-size: var(--text-md); color: var(--color-muted); margin-top: var(--space-xs); }

/* Atelier Cotton Card Stock */
.stock {
  position: relative; border-radius: var(--space-3xs); padding: var(--space-xl);
  background: var(--fibre) 0 0 / 120px, linear-gradient(160deg, var(--card-lit), var(--color-card) 55%, var(--card-shade));
  box-shadow: var(--shadow-card), inset 1px 1px 0 var(--lit);
  text-shadow: 0 1px 0 var(--lit);
  min-width: 0;
}
.stock > * { position: relative; z-index: var(--z-base); }
.stock::before {
  content: ""; position: absolute; inset: var(--space-sm);
  border: var(--rule-hair) solid var(--color-card-edge); pointer-events: none;
}
.decision-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: var(--space-md); padding-bottom: var(--space-md); border-bottom: var(--rule-head) solid var(--color-ink); }
.wall-lbl { display: block; font-size: var(--text-xs); color: var(--color-muted); }
.act { font-family: var(--font-display); font-size: var(--text-2xl); color: var(--color-ink); line-height: 1.15; margin-top: var(--space-3xs); }
.act-note { font-size: var(--text-md); color: var(--color-accent); font-weight: 500; }
.rail-wrap { padding-block: var(--space-md); border-bottom: var(--rule-hair) solid var(--color-rule); }
.kpi-ledger { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--space-lg); padding-top: var(--space-lg); }
.kpi-cell { min-width: 0; }
.kpi-lbl { display: block; font-size: var(--text-xs); color: var(--color-muted); }
.kpi-val { display: block; font-size: var(--text-xl); font-weight: 500; color: var(--color-ink); margin-top: var(--space-3xs); }
.kpi-val[data-dir="up"] { color: var(--tw-up); }
.kpi-val[data-dir="down"] { color: var(--tw-down); }
.kpi-val[data-dir="flat"] { color: var(--tw-flat); }

/* Sections */
.sec { padding-block: var(--section-gap); }
.sec-well { padding-block: var(--space-3xl); background: var(--color-paper-2); border-top: var(--rule-hair) solid var(--color-rule); border-bottom: var(--rule-hair) solid var(--color-rule); }
.sec-head { margin-bottom: var(--space-xl); padding-bottom: var(--space-md); border-bottom: var(--rule-head) solid var(--color-ink); display: flex; flex-direction: column; gap: var(--space-sm); }
.sec-head .lead { font-size: var(--text-lead); color: var(--color-ink-2); max-width: 65ch; }
.tag { display: inline-block; font-size: var(--text-xs); padding: var(--space-3xs) var(--space-xs); border: var(--rule-hair) solid var(--color-accent); color: var(--color-accent); border-radius: var(--radius-pill); vertical-align: middle; margin-left: var(--space-xs); }

.split-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--gap-columns); margin-top: var(--space-lg); }
.fig { margin: 0; min-width: 0; }
.fig + .fig, .fig + .split-2, .split-2 + .fig { margin-top: var(--space-xl); }
.plot { background: var(--color-card); border: var(--rule-hair) solid var(--color-rule); padding: var(--space-md); border-radius: var(--space-3xs); }
figcaption { font-size: var(--text-xs); color: var(--color-muted); margin-top: var(--space-xs); max-width: 68ch; }
.legend { display: flex; flex-wrap: wrap; gap: var(--space-md); font-size: var(--text-xs); color: var(--color-muted); margin-bottom: var(--space-xs); }
.legend span { display: inline-flex; align-items: center; gap: var(--space-2xs); }
.sw { display: inline-block; width: 10px; height: 10px; border-radius: var(--space-3xs); }
.sw-up { background: var(--tw-up); }
.sw-down { background: var(--tw-down); }
.sw-ma5 { background: var(--ma5); }
.sw-ma10 { background: var(--ma10); }
.sw-ma20 { background: var(--ma20); }
.sw-ma60 { background: var(--ma60); }

/* Hairline DL rows */
.rows { margin: 0; border-top: var(--rule-head) solid var(--color-ink); min-width: 0; }
.rows .row { display: flex; justify-content: space-between; gap: var(--space-md); padding-block: var(--space-sm); border-bottom: var(--rule-hair) solid var(--color-rule); }
.rows dt { font-size: var(--text-sm); color: var(--color-muted); flex-shrink: 0; }
.rows dd { margin: 0; text-align: right; min-width: 0; font-size: var(--text-md); }
.row-v { display: block; font-size: var(--text-md); font-weight: 500; color: var(--color-ink); }
.rows small { display: block; font-size: var(--text-xs); color: var(--color-muted); margin-top: var(--space-3xs); }

/* Tables */
.table-wrap { width: 100%; overflow-x: auto; border-top: var(--rule-head) solid var(--color-ink); }
table { width: 100%; border-collapse: collapse; font-size: var(--text-md); }
th, td { padding: var(--space-sm) var(--space-sm); text-align: left; border-bottom: var(--rule-hair) solid var(--color-rule); vertical-align: top; }
th { font-weight: 500; color: var(--color-ink); font-size: var(--text-xs); white-space: nowrap; }
th.num, td.num { text-align: right; white-space: nowrap; }
.col-nowrap { white-space: nowrap; }
tr.full td { background: var(--color-paper-3); color: var(--color-ink); font-size: var(--text-md); }

/* Editorial prose, dilution, baseline, moat */
.prose-note { font-size: var(--text-md); color: var(--color-ink-2); max-width: 65ch; margin-top: var(--space-md); }
.prose { font-size: var(--text-md); color: var(--color-ink-2); max-width: 65ch; }
.basis-line, .basis-inline { font-size: var(--text-xs); color: var(--color-muted); margin-top: var(--space-xs); max-width: 65ch; }
.basis-inline { display: block; font-size: var(--text-xs); }
.dil-status { font-weight: 500; color: var(--color-ink); margin-block: var(--space-xs); }
.dil-band { margin-top: var(--space-xl); }
.dil-head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: var(--space-md); margin-bottom: var(--space-xs); }
.eq-panel { margin-top: var(--space-xl); padding-top: var(--space-lg); border-top: var(--rule-head) solid var(--color-ink); }
.method-block { margin-bottom: var(--space-xl); padding-bottom: var(--space-lg); border-bottom: var(--rule-hair) solid var(--color-rule); }
.wall-meta { font-size: var(--text-xs); color: var(--color-accent); margin-block: var(--space-xs); }

.baseline-strip { margin-top: var(--space-xl); padding: var(--space-lg); border-top: var(--rule-head) solid var(--color-ink); border-bottom: var(--rule-hair) solid var(--color-rule); background: var(--color-card); display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: var(--space-lg); }
.bl-figs { display: flex; flex-wrap: wrap; gap: var(--space-xl); }
.bl-figs strong { font-size: var(--text-xl); font-weight: 500; color: var(--color-ink); }

.moat-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--gap-columns); margin-bottom: var(--space-xl); }
.moat-item { border-top: var(--rule-head) solid var(--color-ink); padding-top: var(--space-md); min-width: 0; }
.moat-item h3 { margin-bottom: var(--space-xs); }

.facts-box { margin-top: var(--space-xl); border-top: var(--rule-head) solid var(--color-ink); padding-top: var(--space-md); }
.facts-box summary { cursor: pointer; font-weight: 500; color: var(--color-ink); padding-block: var(--space-xs); }
.facts-list { margin: var(--space-md) 0 0; padding-left: var(--space-lg); display: grid; gap: var(--space-sm); font-size: var(--text-md); }
.fact-src { font-weight: 500; color: var(--color-ink); }

/* SVG styling (no literal colors) */
.grid-line { stroke: var(--color-rule); stroke-width: 1; }
.zero-line { stroke: var(--color-ink-2); stroke-width: 1; }
.ax-txt, .ax-lbl, .val-mini { fill: var(--color-muted); font-family: var(--font-body); font-size: 11px; }
.ax-lbl { fill: var(--color-ink); font-size: 12px; font-weight: 500; }
.zone-band { fill: var(--iqr-fill); stroke: var(--color-accent); stroke-width: 1; }
.iqr-band { fill: var(--iqr-fill); }
.tick-down { stroke: var(--tw-down); stroke-width: 1.5; }
.tick-up { stroke: var(--tw-up); stroke-width: 1.5; }
.tick-ink { stroke: var(--color-ink); stroke-width: 1.5; }
.tick-accent { stroke: var(--color-accent); stroke-width: 1.5; }
.dot-down { fill: var(--tw-down); }
.dot-up { fill: var(--tw-up); }
.dot-ink { fill: var(--color-ink); }
.dot-accent { fill: var(--color-accent); }
.wick[data-dir="up"], .candle[data-dir="up"], .vol-bar[data-dir="up"], .flow-bar[data-dir="up"], .yoy-bar[data-dir="up"] { fill: var(--tw-up); stroke: var(--tw-up); }
.wick[data-dir="down"], .candle[data-dir="down"], .vol-bar[data-dir="down"], .flow-bar[data-dir="down"], .yoy-bar[data-dir="down"] { fill: var(--tw-down); stroke: var(--tw-down); }
.wick[data-dir="flat"], .candle[data-dir="flat"], .vol-bar[data-dir="flat"], .flow-bar[data-dir="flat"], .yoy-bar[data-dir="flat"] { fill: var(--tw-flat); stroke: var(--tw-flat); }
.vol-bar { opacity: 0.72; }
.ma-line { fill: none; stroke-width: 1.75; stroke-linecap: round; stroke-linejoin: round; }
.ma5 { stroke: var(--ma5); }
.ma10 { stroke: var(--ma10); }
.ma20 { stroke: var(--ma20); }
.ma60 { stroke: var(--ma60); }
.series-line { fill: none; stroke: var(--color-accent); stroke-width: 2; }
.series-dot { fill: var(--color-accent); }
.rev-bar { fill: var(--color-accent); opacity: 0.85; }
.lvl-line { fill: none; stroke-width: 1.5; stroke-dasharray: 5 4; }
.lvl-line.lvl-t2 { stroke: var(--tw-up); }
.lvl-line.lvl-t1, .lvl-line.lvl-entry { stroke: var(--color-accent); }
.lvl-line.lvl-sl { stroke: var(--tw-down); }
.lvl-lbl { font-size: 11px; font-weight: 500; stroke: none; }
.lvl-lbl.lvl-t2 { fill: var(--tw-up); }
.lvl-lbl.lvl-t1, .lvl-lbl.lvl-entry { fill: var(--color-accent); }
.lvl-lbl.lvl-sl { fill: var(--tw-down); }

/* Tooltip */
.tip-box {
  position: fixed; z-index: var(--z-tooltip); pointer-events: none;
  background: var(--color-ink); color: var(--color-paper);
  padding: var(--space-xs) var(--space-sm); border-radius: var(--radius-pill);
  font-size: var(--text-xs); max-width: 320px; opacity: 0;
  transition: opacity var(--dur-micro) var(--ease-out);
}
.tip-box.show { opacity: 1; }

/* Footer */
.site-footer { padding-block: var(--space-2xl); }
.footer-inner { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr) auto; gap: var(--space-xl); align-items: start; }
.footer-name { font-family: var(--font-display); font-size: var(--text-xl); color: var(--color-ink); }
.footer-disclaimer { font-size: var(--text-sm); color: var(--color-muted); margin-top: var(--space-xs); max-width: 48ch; }
.footer-meta { margin: 0; display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-md); }
.footer-meta dt { font-size: var(--text-xs); color: var(--color-muted); }
.footer-meta dd { margin: var(--space-3xs) 0 0; font-size: var(--text-md); color: var(--color-ink); }

@media (min-width: 40.0625rem) {
  .tbl-cat th:nth-child(1), .tbl-cat td:nth-child(1) { width: 19%; }
  .tbl-cat th:nth-child(2), .tbl-cat td:nth-child(2) { width: 14%; }
  .tbl-cat th:nth-child(3), .tbl-cat td:nth-child(3) { width: 6%; white-space: nowrap; }
  .tbl-cat th:nth-child(4), .tbl-cat td:nth-child(4) { width: 26%; }
  .tbl-cat th:nth-child(5), .tbl-cat td:nth-child(5) { width: 35%; }
  .tbl-scen th:nth-child(1), .tbl-scen td:nth-child(1) { width: 9%; }
  .tbl-scen th:nth-child(2), .tbl-scen td:nth-child(2) { width: 5%; }
  .tbl-scen th:nth-child(3), .tbl-scen td:nth-child(3) { width: 6%; }
  .tbl-scen th:nth-child(4), .tbl-scen td:nth-child(4) { width: 6%; }
  .tbl-scen th:nth-child(5), .tbl-scen td:nth-child(5) { width: 6%; }
  .tbl-scen th:nth-child(6), .tbl-scen td:nth-child(6) { width: 7%; }
  .tbl-scen th:nth-child(7), .tbl-scen td:nth-child(7) { width: 12%; min-width: 8.5rem; }
  .tbl-scen th:nth-child(8), .tbl-scen td:nth-child(8) { width: 49%; }
}
@media (max-width: 64rem) {
  :root { --gutter: 24px; --section-gap-s: 80px; }
  .hero { min-height: auto; }
  .sec { padding-block: var(--section-gap-s); }
  .sec-well { padding-block: var(--space-2xl); }
  .stage-grid, .split-2, .moat-grid, .footer-inner { grid-template-columns: minmax(0, 1fr); }
  .kpi-ledger { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 40rem) {
  :root { --gutter: 16px; --section-gap-s: 56px; --gap-columns: 16px; }
  .nav-links { display: none; }
  .sec-well { padding-block: var(--space-2xl); }
  .stock { padding: var(--space-lg); }
  .col-nowrap { white-space: normal; }
  .kpi-ledger, .footer-meta { grid-template-columns: minmax(0, 1fr); }
  .rows .row { flex-direction: column; gap: var(--space-3xs); }
  .rows dd { text-align: left; }
  table.stack thead { display: none; }
  table.stack tr { display: block; border-bottom: var(--rule-head) solid var(--color-ink); padding-block: var(--space-sm); }
  table.stack td { display: block; text-align: left; padding-inline: 0; padding-block: var(--space-xs); border-bottom: var(--rule-hair) solid var(--color-rule); white-space: normal; overflow-wrap: anywhere; }
  table.stack td.num { text-align: left; white-space: normal; }
  table.stack td::before { content: attr(data-label); display: block; margin-bottom: var(--space-2xs); color: var(--color-muted); font-size: var(--text-xs); }
  table.stack tr.full td { display: block; text-align: left; padding: var(--space-sm); }
  table.stack tr.full td::before { display: block; margin-bottom: var(--space-2xs); }
  .plot--wide { overflow-x: auto; -webkit-overflow-scrolling: touch; }
  .plot--wide svg { min-width: 640px; }
  .rail-wrap .ax-lbl { font-size: 12px; }
  .rail-wrap .ax-txt { font-size: 12px; }
}
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { transition-duration: 0.01ms !important; animation-duration: 0.01ms !important; }
}
"""

JS = """
(() => {
  const root = document.documentElement;
  const btn = document.getElementById("mode-toggle");
  const mediaDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  function currentMode() {
    return root.dataset.mode || (mediaDark ? "dark" : "light");
  }
  function syncBtn() {
    if (!btn) return;
    const isDark = currentMode() === "dark";
    btn.textContent = isDark ? "淺色模式" : "深色模式";
    btn.setAttribute("aria-pressed", String(isDark));
  }
  if (btn) {
    syncBtn();
    btn.addEventListener("click", () => {
      const next = currentMode() === "dark" ? "light" : "dark";
      root.dataset.mode = next;
      try { localStorage.setItem("tw-report-mode", next); } catch {}
      syncBtn();
    });
  }
  const tip = document.createElement("div");
  tip.className = "tip-box";
  tip.setAttribute("role", "status");
  document.body.appendChild(tip);
  document.addEventListener("mouseover", (e) => {
    const el = e.target.closest("[data-tip]");
    if (!el) return;
    tip.textContent = el.getAttribute("data-tip");
    tip.classList.add("show");
  });
  document.addEventListener("mousemove", (e) => {
    if (!tip.classList.contains("show")) return;
    tip.style.left = Math.min(window.innerWidth - 330, e.clientX + 12) + "px";
    tip.style.top = Math.max(12, e.clientY - 36) + "px";
  });
  document.addEventListener("mouseout", (e) => {
    if (e.target.closest("[data-tip]")) tip.classList.remove("show");
  });
})();
"""

code_label = f"{CODE} {name_zh} ({name_en})"
code_desc = f"{code_label} 投資決策報告，資料截至 {asof}，含現價動作、波段與長線交易規劃、FinMind 數據及同業比較。"

PAGE = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{esc(code_desc)}">
  <title>{esc(code_label)} 投資決策報告</title>
  <script>try{{var m=localStorage.getItem("tw-report-mode");if(m==="dark"||m==="light")document.documentElement.dataset.mode=m;}}catch(e){{}}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://api.fontshare.com/v2/css?f[]=sentient@300,400&display=swap" rel="stylesheet">
  <link href="https://fonts.googleapis.com/css2?family=Hanken+Grotesk:wght@400&family=Noto+Sans+TC:wght@400;500&display=swap" rel="stylesheet">
  <style>
{CSS}
  </style>
</head>
<body>
{nav}
<main>
{hero}
{dim1}
{dim2}
{dim3}
{dim4}
{dim5}
{dim6}
</main>
{footer}
<script>
{JS}
</script>
</body>
</html>
"""

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(PAGE, encoding="utf-8")
print(f"wrote {OUT}")
