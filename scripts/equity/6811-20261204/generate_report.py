#!/usr/bin/env python3
"""Generate the 6811 Acer e-Enabling equity report (Hallmark theme: Editorial).

Layout and charts only: every number comes from data_6811.json,
analysis_6811.json, or derive.derive(). Run from anywhere:

  python -X utf8 scripts/equity/6811-20261204/generate_report.py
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

CODE = "6811"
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
    "opm_nonpositive": "近 4 季有營益率不大於 0 的季度",
    "yoy_gt_50pct": "近 6 個月營收年增率中位數絕對值逾 50%",
}
URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#@!$&*+=%]+")
TAG_RE = re.compile(r"<[^>]+>")


def esc(s):
    return html.escape(str(s), quote=True)


def clean_copy(s):
    """Copy carries no en or em dash (Hallmark gate 19)."""
    return str(s).replace("—", "，").replace("–", "至")


def linkify(text):
    """Escape text and turn each URL into a link labelled with its host."""
    text = clean_copy(text)
    out, pos = [], 0
    for mt in URL_RE.finditer(text):
        url = mt.group(0).rstrip(".:!?")
        out.append(esc(text[pos:mt.start()]))
        host = re.sub(r"^www[.]|^ww2[.]", "", url.split("/")[2])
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
    """Push label coordinates at least gap apart inside [lo, hi], keeping order."""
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
    raw = span / max(1, count - 1)
    mag = 10 ** math.floor(math.log10(raw))
    norm = raw / mag
    step = (1 if norm <= 1.2 else 2 if norm <= 2.5 else 5 if norm <= 5.5 else 10) * mag
    cur, ticks = math.ceil(lo / step) * step, []
    while cur <= hi + step * 1e-6:
        ticks.append(round(cur, 4))
        cur += step
    return ticks or [round(lo, 2), round(hi, 2)]


def svg_wrap(w, h, label, body):
    return (f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{esc(label)}" '
            f'preserveAspectRatio="xMidYMid meet">{body}</svg>')


def gap_rail_svg():
    """Signature: one price rail from Bear to Bull, the close set far above the entry zone."""
    W, H = 640, 330
    x0, x1, xb = 28, 612, 540
    lo = bear["target"] * 0.97
    hi = max(x["t2"], base["target"], x["trigger"]) * 1.04

    def px(v):
        if v > hi:
            return x1 - 10
        return x0 + (v - lo) / (hi - lo) * (xb - x0)

    zl, zh, cl = px(x["zone_low"]), px(x["zone_high"]), px(x["close"])
    yr = 190
    gap = fpct((x["close"] / x["entry"] - 1) * 100)
    parts = [
        f'<text class="gap-lbl num" x="{x0}" y="36">收盤高於進場價 {gap}，差 {fp(x["close"] - x["entry"])} 元</text>',
        f'<line class="rail" x1="{x0}" y1="{yr}" x2="{xb + 8}" y2="{yr}"/>',
        f'<line class="rail" x1="{xb + 24}" y1="{yr}" x2="{x1}" y2="{yr}"/>',
        f'<line class="rail-break" x1="{xb + 6}" y1="{yr + 10}" x2="{xb + 14}" y2="{yr - 10}"/>',
        f'<line class="rail-break" x1="{xb + 18}" y1="{yr + 10}" x2="{xb + 26}" y2="{yr - 10}"/>',
        f'<rect class="gap-span" data-tip="{esc("收盤 " + fp(x["close"]) + " 高於進場價 " + fp(x["entry"]) + "，差距 " + gap)}" '
        f'x="{zh:.1f}" y="{yr - 9}" width="{cl - zh:.1f}" height="18"/>',
        f'<rect class="zone-mark" data-tip="{esc("拉回進場區 " + fp(x["zone_low"]) + " 至 " + fp(x["zone_high"]))}" '
        f'x="{zl - 3:.1f}" y="{yr - 20}" width="{max(6.0, zh - zl + 6):.1f}" height="40"/>',
    ]
    above = [("收盤", x["close"], "ink"), ("突破 T1", x["trigger"], "accent"), ("Base", base["target"], "ink"),
             ("Bull", bull["target"], "muted")]
    below = [("Bear", bear["target"], "muted"), ("停損", x["hard_stop"], "muted"),
             ("進場", x["entry"], "accent"), ("波段 T2", x["t2"], "muted")]
    ya = spread([px(v) for _, v, _ in above], 86, x0 + 34, x1 - 34)
    yb = spread([px(v) for _, v, _ in below], 86, x0 + 34, x1 - 34)
    for (lbl, v, tone), lx in zip(above, ya):
        xp = px(v)
        parts.append(f'<polyline class="tick tick-{tone}" fill="none" points="{xp:.1f},{yr} {xp:.1f},{yr - 26} {lx:.1f},{yr - 40}"/>')
        parts.append(f'<g data-tip="{esc(lbl + " " + fp(v))}"><text class="rail-lbl" x="{lx:.1f}" y="{yr - 82}" text-anchor="middle">{esc(lbl)}</text>'
                     f'<text class="rail-val rail-{tone} num" x="{lx:.1f}" y="{yr - 52}" text-anchor="middle">{fp(v)}</text></g>')
    for (lbl, v, tone), lx in zip(below, yb):
        xp = px(v)
        parts.append(f'<polyline class="tick tick-{tone}" fill="none" points="{xp:.1f},{yr} {xp:.1f},{yr + 26} {lx:.1f},{yr + 40}"/>')
        parts.append(f'<g data-tip="{esc(lbl + " " + fp(v))}"><text class="rail-val rail-{tone} num" x="{lx:.1f}" y="{yr + 70}" text-anchor="middle">{fp(v)}</text>'
                     f'<text class="rail-lbl" x="{lx:.1f}" y="{yr + 96}" text-anchor="middle">{esc(lbl)}</text></g>')
    parts.append(f'<text class="rail-lbl" x="{x1}" y="{yr + 96}" text-anchor="end">Bull 刻度外</text>')
    return svg_wrap(W, H, f"價位刻度：Bear {fp(bear['target'])} 至 Bull {fp(bull['target'])}，收盤 {fp(x['close'])}，進場區 {fp(x['zone_low'])} 至 {fp(x['zone_high'])}", "".join(parts))


def rail_list():
    """Phone version of the rail: the same levels as a ruled list, high to low."""
    items = [("Bull 目標價", bull["target"]), ("波段 T2", x["t2"]), ("Base 目標價", base["target"]), ("突破 T1", x["trigger"]),
             ("收盤", x["close"]), ("進場價", x["entry"]), ("停損", x["hard_stop"]), ("Bear 目標價", bear["target"])]
    gap = fpct((x["close"] / x["entry"] - 1) * 100)
    lis = "".join(f'<li{" class=\"is-close\"" if k == "收盤" else ""}><span>{esc(k)}</span><span class="num">{fp(v)}</span></li>' for k, v in items)
    return f'<div class="rail-list"><p class="rail-list-gap num">收盤高於進場價 {gap}</p><ol>{lis}</ol></div>'


def kline_svg(rows, title, levels=None):
    """Candles, MA5/10/20/60 and volume; no literal colours."""
    W, H = 960, 400
    x0, xw = 60, (760 if levels else 872)
    ptop, ph, vtop, vh = 24, 232, 278, 84
    n = len(rows)
    bw = max(2.0, xw / n * 0.62)
    his = [r["high"] for r in rows] + [r[k] for r in rows for k in ("ma5", "ma10", "ma20", "ma60") if r.get(k) is not None]
    los = [r["low"] for r in rows] + [r[k] for r in rows for k in ("ma5", "ma10", "ma20", "ma60") if r.get(k) is not None]
    if levels:
        his += [v for _, v, _ in levels]
        los += [v for _, v, _ in levels]
    pmin, pmax = min(los), max(his)
    pad = (pmax - pmin) * 0.08 or 1.0
    ylo, yhi = pmin - pad, pmax + pad

    def py(v):
        return ptop + ph - (v - ylo) / (yhi - ylo) * ph

    vmax = max(r["volume_lots"] for r in rows) * 1.15 or 1.0

    def vy(v):
        return vtop + vh - v / vmax * vh

    parts = []
    for tk in nice_ticks(ylo, yhi, 4):
        yy = py(tk)
        if ptop + 6 <= yy <= ptop + ph - 6:
            parts.append(f'<line class="grid-line" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
            parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{fp(tk)}</text>')
    parts.append(f'<line class="grid-line" x1="{x0}" y1="{vtop + vh}" x2="{x0 + xw}" y2="{vtop + vh}"/>')
    parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{vtop + 10}" text-anchor="end">{int(vmax):,}張</text>')
    for i, r in enumerate(rows):
        cx = sx(i, n, x0, xw)
        dr = dv.bar_dir(rows, i)
        yo, yc = py(r["open"]), py(r["close"])
        tip = f"{r['date']} 開 {fp(r['open'])} 高 {fp(r['high'])} 低 {fp(r['low'])} 收 {fp(r['close'])} 量 {r['volume_lots']:,} 張"
        parts.append(
            f'<g data-tip="{esc(tip)}"><line class="wick" data-dir="{dr}" x1="{cx:.1f}" y1="{py(r["high"]):.1f}" x2="{cx:.1f}" y2="{py(r["low"]):.1f}"/>'
            f'<rect class="candle" data-date="{r["date"]}" data-dir="{dr}" x="{cx - bw / 2:.1f}" y="{min(yo, yc):.1f}" width="{bw:.1f}" height="{max(1.5, abs(yc - yo)):.1f}"/></g>')
        v_y = vy(r["volume_lots"])
        parts.append(
            f'<rect class="vol-bar" data-date="{r["date"]}" data-dir="{dr}" data-tip="{esc(r["date"] + " 成交 " + format(r["volume_lots"], ",") + " 張")}" '
            f'x="{cx - bw / 2:.1f}" y="{v_y:.1f}" width="{bw:.1f}" height="{max(1.0, vtop + vh - v_y):.1f}"/>')
    for key in ("ma60", "ma20", "ma10", "ma5"):
        pts = [f"{sx(i, n, x0, xw):.1f},{py(r[key]):.1f}" for i, r in enumerate(rows) if r.get(key) is not None]
        if len(pts) >= 2:
            parts.append(f'<polyline class="ma-line {key}" points="{" ".join(pts)}"/>')
    if levels:
        raw = [py(v) for _, v, _ in levels]
        adj = spread(raw, 16, ptop + 10, ptop + ph - 6)
        for (hook, val, label), yy, ly in zip(levels, raw, adj):
            parts.append(f'<line class="lvl-line lvl-{hook}" data-line="{hook}" data-value="{val}" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
            parts.append(f'<text class="lvl-lbl lvl-{hook} num" x="{x0 + xw + 8}" y="{ly + 4:.1f}">{esc(label)} {fp(val)}</text>')
    step = max(1, n // 5)
    for t in sorted(set(list(range(0, n, step)) + [n - 1])):
        if t != n - 1 and n - 1 - t < step / 2:
            continue
        parts.append(f'<text class="ax-txt num" x="{sx(t, n, x0, xw):.1f}" y="{H - 8}" text-anchor="middle">{rows[t]["date"][5:]}</text>')
    return svg_wrap(W, H, title, "".join(parts))


def inst_flow_svg(daily):
    W, H = 960, 270
    x0, xw, ptop, ph = 64, 868, 24, 198
    n = len(daily)
    vals = [abs(r[g]) for r in daily for g in ("foreign", "trust", "dealer") if r.get(g) is not None]
    amax = (max(vals) if vals else 100) * 1.15 or 100.0
    ymid = ptop + ph / 2

    def fy(v):
        return ymid - v / amax * (ph / 2)

    parts = []
    for tk in (-amax * 0.75, 0, amax * 0.75):
        yy = fy(tk)
        parts.append(f'<line class="{"zero-line" if tk == 0 else "grid-line"}" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
        parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{"0" if tk == 0 else format(tk, "+,.0f")}</text>')
    bw = max(2.5, (xw / n - 8) / 3)
    for i, r in enumerate(daily):
        cx = sx(i, n, x0, xw)
        for grp, dx in (("foreign", -bw - 1.5), ("trust", 0.0), ("dealer", bw + 1.5)):
            val = r.get(grp)
            if val is None:
                continue
            yy = fy(val)
            parts.append(
                f'<rect class="flow-bar flow-{grp}" data-flow="{grp}" data-date="{r["date"]}" data-dir="{dv.sign_dir(val)}" '
                f'data-tip="{esc(r["date"] + " " + GROUP_ZH[grp] + " " + lots_signed(val))}" '
                f'x="{cx + dx - bw / 2:.1f}" y="{min(yy, ymid):.1f}" width="{bw:.1f}" height="{max(1.5, abs(yy - ymid)):.1f}"/>')
        if i % 4 == 0 or i == n - 1:
            parts.append(f'<text class="ax-txt num" x="{cx:.1f}" y="{H - 12}" text-anchor="middle">{r["date"][5:]}</text>')
    return svg_wrap(W, H, f"三大法人近 20 日買賣超（張），{daily[0]['date']} 至 {daily[-1]['date']}", "".join(parts))


def line_svg(pts, title, unit_fmt, W=560, H=210):
    """Single-series line with dots carrying exact values."""
    x0, xw, ptop, ph = 58, W - 82, 20, H - 64
    n = len(pts)
    vals = [v for _, v in pts]
    pad = (max(vals) - min(vals)) * 0.2 or 0.5
    ylo, yhi = min(vals) - pad, max(vals) + pad

    def py(v):
        return ptop + ph - (v - ylo) / (yhi - ylo) * ph

    parts = []
    for tk in nice_ticks(ylo, yhi, 4):
        yy = py(tk)
        if ptop <= yy <= ptop + ph:
            parts.append(f'<line class="grid-line" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
            parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{unit_fmt(tk)}</text>')
    parts.append(f'<polyline class="series-line" points="{" ".join(f"{sx(i, n, x0, xw):.1f},{py(v):.1f}" for i, (_, v) in enumerate(pts))}"/>')
    for i, (dt, v) in enumerate(pts):
        cx = sx(i, n, x0, xw)
        parts.append(f'<circle class="series-dot" data-tip="{esc(dt + " " + unit_fmt(v))}" cx="{cx:.1f}" cy="{py(v):.1f}" r="3.5"/>')
        if i in (0, n // 2, n - 1):
            parts.append(f'<text class="ax-txt num" x="{cx:.1f}" y="{H - 10}" text-anchor="middle">{dt[5:]}</text>')
    return svg_wrap(W, H, title, "".join(parts))


def margin_svg(series):
    """Margin balance (lots) per day as bars; short balance in the tip."""
    W, H = 560, 210
    x0, xw, ptop, ph = 58, 478, 20, 146
    n = len(series)
    vmax = max(r["margin"] for r in series if r.get("margin") is not None) * 1.2
    parts = []
    for tk in nice_ticks(0, vmax, 4):
        yy = ptop + ph - tk / vmax * ph
        if ptop <= yy <= ptop + ph:
            parts.append(f'<line class="grid-line" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
            parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{tk:,.0f}</text>')
    bw = xw / n * 0.55
    for i, r in enumerate(series):
        if r.get("margin") is None:
            continue
        cx = sx(i, n, x0, xw)
        hh = r["margin"] / vmax * ph
        parts.append(f'<rect class="neutral-bar" data-tip="{esc(r["date"] + " 融資 " + lots(r["margin"]) + "，融券 " + lots(r["short"]))}" '
                     f'x="{cx - bw / 2:.1f}" y="{ptop + ph - hh:.1f}" width="{bw:.1f}" height="{hh:.1f}"/>')
        if i in (0, n // 2, n - 1):
            parts.append(f'<text class="ax-txt num" x="{cx:.1f}" y="{H - 10}" text-anchor="middle">{r["date"][5:]}</text>')
    return svg_wrap(W, H, f"近 20 日融資餘額（張），{series[0]['date']} 至 {series[-1]['date']}", "".join(parts))


def rev_svg(last12):
    """Two stacked panels: monthly revenue (億元) and YoY (%)."""
    W, H = 960, 334
    x0, xw = 60, 872
    n = len(last12)
    bw = min(24.0, xw / n * 0.55)
    parts = []
    t1, h1 = 28, 112
    revs = [r["revenue"] / 1e8 for r in last12]
    rmax = max(revs) * 1.25
    for tk in nice_ticks(0, rmax, 3):
        yy = t1 + h1 - tk / rmax * h1
        if t1 - 4 <= yy <= t1 + h1 + 2:
            parts.append(f'<line class="grid-line" x1="{x0}" y1="{yy:.1f}" x2="{x0 + xw}" y2="{yy:.1f}"/>')
            parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yy + 4:.1f}" text-anchor="end">{tk:.0f}億</text>')
    for i, r in enumerate(last12):
        cx = sx(i, n, x0, xw)
        rv = r["revenue"] / 1e8
        ry = t1 + h1 - rv / rmax * h1
        tip = f"{r['period']} 營收 {rv:.2f} 億，月增 {fpct(r['mom_pct'])}，年增 {fpct(r['yoy_pct'])}"
        parts.append(f'<rect class="rev-bar" data-tip="{esc(tip)}" x="{cx - bw / 2:.1f}" y="{ry:.1f}" width="{bw:.1f}" height="{max(1.5, t1 + h1 - ry):.1f}"/>')
        parts.append(f'<text class="val-mini num" x="{cx:.1f}" y="{ry - 6:.1f}" text-anchor="middle">{rv:.2f}</text>')
    t2, h2 = 182, 104
    yoys = [r["yoy_pct"] for r in last12 if r["yoy_pct"] is not None]
    ymin, ymax = min(0.0, min(yoys) * 1.3), max(10.0, max(yoys) * 1.2)

    def yp(v):
        return t2 + h2 - (v - ymin) / (ymax - ymin) * h2

    yz = yp(0)
    parts.append(f'<line class="zero-line" x1="{x0}" y1="{yz:.1f}" x2="{x0 + xw}" y2="{yz:.1f}"/>')
    parts.append(f'<text class="ax-txt num" x="{x0 - 8}" y="{yz + 4:.1f}" text-anchor="end">0%</text>')
    for i, r in enumerate(last12):
        cx = sx(i, n, x0, xw)
        yv = r["yoy_pct"]
        if yv is not None:
            top = min(yp(yv), yz)
            bh = max(1.5, abs(yp(yv) - yz))
            parts.append(f'<rect class="yoy-bar" data-dir="{dv.sign_dir(yv)}" data-tip="{esc(r["period"] + " 年增 " + fpct(yv))}" '
                         f'x="{cx - bw / 2:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{bh:.1f}"/>')
            ly = top - 5 if yv >= 0 else top + bh + 12
            parts.append(f'<text class="val-mini num" x="{cx:.1f}" y="{ly:.1f}" text-anchor="middle">{yv:+.1f}%</text>')
        parts.append(f'<text class="ax-txt num" x="{cx:.1f}" y="{H - 6}" text-anchor="middle">{r["period"][2:]}</text>')
    return svg_wrap(W, H, f"近 12 個月營收（億元）與年增率，{last12[0]['period']} 至 {last12[-1]['period']}", "".join(parts))


def band_svg(band, title):
    W, H = 560, 268
    x0, xw, ptop, ph = 48, 408, 22, 204
    pts = band["series"]
    n = len(pts)
    vals = [p["v"] for p in pts] + [band["p10"], band["p90"], band["current"]]
    ylo, yhi = min(vals) * 0.9, max(vals) * 1.06

    def py(v):
        return ptop + ph - (v - ylo) / (yhi - ylo) * ph

    parts = [f'<rect class="iqr-band" x="{x0}" y="{py(band["p75"]):.1f}" width="{xw}" height="{max(1.0, py(band["p25"]) - py(band["p75"])):.1f}"/>']
    keys = [("P90", band["p90"]), ("P75", band["p75"]), ("P50", band["p50"]), ("P25", band["p25"]), ("P10", band["p10"])]
    adj = spread([py(v) for _, v in keys], 18, ptop + 8, ptop + ph - 6)
    for (k, v), ly in zip(keys, adj):
        parts.append(f'<line class="grid-line" x1="{x0}" y1="{py(v):.1f}" x2="{x0 + xw}" y2="{py(v):.1f}"/>')
        parts.append(f'<text class="ax-txt num" x="{x0 + xw + 8}" y="{ly + 4:.1f}">{k} {fmult(v)}</text>')
    parts.append(f'<polyline class="series-line" points="{" ".join(f"{sx(i, n, x0, xw):.1f},{py(p["v"]):.1f}" for i, p in enumerate(pts))}"/>')
    for i, p in enumerate(pts):
        if i % max(1, n // 24) == 0 or i == n - 1:
            parts.append(f'<circle class="series-dot" data-tip="{esc(p["date"] + " " + fmult(p["v"]))}" cx="{sx(i, n, x0, xw):.1f}" cy="{py(p["v"]):.1f}" r="2.5"/>')
    parts.append(f'<circle class="dot-now" data-tip="{esc(d["asof"] + " 現值 " + fmult(band["current"]))}" cx="{x0 + xw:.1f}" cy="{py(band["current"]):.1f}" r="5"/>')
    for t in (0, n // 2, n - 1):
        parts.append(f'<text class="ax-txt num" x="{sx(t, n, x0, xw):.1f}" y="{H - 8}" text-anchor="middle">{pts[t]["date"][:7]}</text>')
    return svg_wrap(W, H, title, "".join(parts))


# ---------------------------------------------------------------- layout builders

def figure(svg, caption, extra="", wide=False):
    hint = '<p class="scroll-hint">圖表停在最新日期，向右滑看較早資料</p>' if wide else ""
    return (f'<figure class="fig">{extra}{hint}<div class="plot{" plot--wide" if wide else ""}">{svg}</div>'
            f'<figcaption>{caption}</figcaption></figure>')


def N(v):
    return (v,)


def table_fig(head, rows, caption, cls=""):
    labels = [esc(TAG_RE.sub("", h).strip()) for h in head]
    numcols = {k for r in rows if not (isinstance(r, tuple) and r[0] == "FULL") for k, c in enumerate(r) if isinstance(c, tuple)}
    th = "".join(f'<th scope="col"{" class=\"num\"" if k in numcols else ""}>{h}</th>' for k, h in enumerate(head))
    body = []
    for r in rows:
        if isinstance(r, tuple) and r[0] == "FULL":
            body.append(f'<tr class="full"><td colspan="{len(head)}" data-label="{esc(r[2])}">{r[1]}</td></tr>')
            continue
        body.append("<tr>" + "".join(
            f'<td{" class=\"num\"" if isinstance(c, tuple) else ""} data-label="{labels[k]}">{c[0] if isinstance(c, tuple) else c}</td>'
            for k, c in enumerate(r)) + "</tr>")
    return (f'<figure class="fig"><div class="table-wrap"><table class="stack {cls}"><thead><tr>{th}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div><figcaption>{caption}</figcaption></figure>')


def rows_dl(items):
    return '<dl class="rows">' + "".join(
        f'<div class="row"><dt>{esc(k)}</dt><dd><span class="row-v num">{v}</span>{f"<small>{nt}</small>" if nt else ""}</dd></div>'
        for k, v, nt in items) + "</dl>"


def sec_head(i, title):
    v = verdicts.get(f"dim{i}")
    lead = f'<p class="standfirst">{esc(clean_copy(v))}</p><p class="judg">{judg}</p>' if v else ""
    return f'<header class="sec-head"><h2 id="h{i}x">{esc(title)}</h2>{lead}</header>'


def ma_legend():
    return ('<div class="legend" aria-label="K 線與均線圖例">'
            '<span><i class="sw sw-up"></i>收紅（收 &gt; 開）</span>'
            '<span><i class="sw sw-down"></i>收綠（收 &lt; 開）</span>'
            '<span>十字線依前一日收盤決定</span>'
            '<span><i class="sw sw-ma5"></i>5 日線</span><span><i class="sw sw-ma10"></i>10 日線</span>'
            '<span><i class="sw sw-ma20"></i>20 日線</span><span><i class="sw sw-ma60"></i>60 日線</span></div>')


# ---------------------------------------------------------------- content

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
gen = a["generation"]


def kpi(label, key, value, sign=None):
    dd = f' data-dir="{dv.sign_dir(sign)}"' if sign is not None else ""
    return f'<div class="kpi"><span class="kpi-lbl">{label}</span><span class="kpi-val num" data-kpi="{key}"{dd}>{esc(value)}</span></div>'


nav = f"""
<header class="site-nav">
  <div class="container nav-inner">
    <a class="wordmark" href="#top">{esc(name_zh)} {CODE}</a>
    <nav class="nav-links" aria-label="報告章節">
      <a href="#dim1">價量</a><a href="#dim2">籌碼</a><a href="#dim3">財務</a>
      <a href="#dim4">估值</a><a href="#dim5">風險</a><a href="#dim6">交易</a>
    </nav>
    <button type="button" id="mode-toggle" class="btn btn--secondary btn--sm" aria-pressed="false">深色模式</button>
  </div>
</header>
"""

hero = f"""
<section id="top" class="hero" aria-labelledby="hero-h">
  <div class="container">
    <div class="hero-grid">
      <div class="hero-copy">
        <h1 id="hero-h" data-kpi="action">{esc(x['action_zh'])}</h1>
        <p class="standfirst hero-sf">{esc(x['action_note'])}</p>
        <div class="cta-row">
          <a class="btn btn--primary" href="#dim6">看交易計畫</a>
          <a class="btn btn--secondary" href="#dim4">看估值模型</a>
        </div>
        <p class="byline">{esc(name_zh)} {CODE} 的當前動作。{esc(name_en)}，{MARKET_ZH.get(a['market'], a['market'])}，{esc(a['industry'])}，資料截至 {asof}。</p>
      </div>
      <figure class="rail-fig">
        <div class="rail-wrap">{gap_rail_svg()}</div>
        {rail_list()}
        <figcaption>{esc(clean_copy(a['hero_line']))} 價位來自 FinMind {src['price']['dataset']}（{rng('price')}）與情境模型。</figcaption>
      </figure>
    </div>
  </div>
  <div class="ink-band">
    <div class="container kpi-row">
      {kpi("收盤價", "close", fp(x["close"]))}
      {kpi("投資評等", "rating", x["rating_zh"])}
      {kpi("Base 目標價", "target", fp(base["target"]))}
      {kpi("Base 潛在漲幅", "upside", fpct(base["upside_pct"]), sign=base["upside_pct"])}
      {kpi("拉回風報比", "rr", frr(x["rr_pullback"]))}
      {kpi("基準日", "asof", asof)}
    </div>
  </div>
</section>
"""

# --- dim1
last = series[-1]
fs = m["float_settling"]
dim1 = f"""
<section id="dim1" class="sec" aria-labelledby="h1x">
  <div class="container">
    {sec_head(1, "價量與均線")}
    {figure(kline_svg(series, f"{name_zh} 近 120 日 K 線與均線，{rng('price')}"), f"日 K 線、5、10、20、60 日均線與成交量（張），價格軸不從零起。來源：FinMind {src['price']['dataset']}，{rng('price')}。", ma_legend(), wide=True)}
    <div class="split-2">
      {rows_dl([
          ("均線排列", ALIGN_ZH[m["alignment"]], f"5 日 {fp(m['ma5'])}，10 日 {fp(m['ma10'])}，20 日 {fp(m['ma20'])}，60 日 {fp(m['ma60'])}"),
          ("5 日均線斜率", f"20 日 {dspan(format(m['ma20_slope_5d'], '+,.2f'), m['ma20_slope_5d'])}，60 日 {dspan(format(m['ma60_slope_5d'], '+,.2f'), m['ma60_slope_5d'])}", f"趨勢濾網{'通過' if x['trend_ok'] else '未通過'}：收盤站上走平或上揚的 20 日或 60 日線"),
          ("均線糾結", "是" if m["squeeze"] else "否", f"5、10、20 日線價差 {pct_plain(m['ma_spread_pct'])}，門檻 2%"),
          ("月線乖離", dspan(fpct(m["bias_ma20_pct"]), m["bias_ma20_pct"]), f"收盤 {fp(m['close'])} 對 20 日線 {fp(m['ma20'])}"),
      ])}
      {rows_dl([
          ("近 20 日高低", f"{fp(m['w20_high'])} 與 {fp(m['w20_low'])}", f"高點 {m['w20_high_date']}，低點 {m['w20_low_date']}"),
          ("20 日均量", f"{m['vol_avg20_lots']:,} 張", f"{asof} 成交 {last['volume_lots']:,} 張"),
          ("爆量與量縮", f"爆量 {len(m['spike_days'])} 天，量縮 {len(m['dryup_days'])} 天", f"爆量日（大於 1.5 倍均量）：{'、'.join(m['spike_days']) or '無'}"),
          ("浮額沉澱", "成立" if fs["signal"] else "未成立", f"融資增減 {dspan(lots_signed(fs['margin_change']), fs['margin_change'])}，量縮日 {fs['dryup_count']} 天（需融資減少且量縮日至少 5 天）"),
      ])}
    </div>
    <p class="note">量縮日（小於 0.6 倍均量）：{'、'.join(m['dryup_days']) or '無'}。近 60 日高點 {fp(m['high60'])}（{m['high60_date']}），低點 {fp(m['low60'])}（{m['low60_date']}）。</p>
  </div>
</section>
"""

# --- dim2
inst = d["institutional"]
cum = inst["cum"]
fh = d["foreign_holding"]
mg = d["margin"]
cz = inst["cost_zone"]
cz_txt = f"{fp(cz['low'])} 至 {fp(cz['high'])}（{GROUP_ZH.get(cz['group'], cz['group'])}買超 {cz['days']} 日量價加權 {fp(cz['price'])}）" if cz else "無資料"
flow_leg = ('<div class="legend" aria-label="法人買賣超圖例"><span><i class="sw sw-up"></i>買超</span>'
            '<span><i class="sw sw-down"></i>賣超</span><span>每日三根，左至右：外資、投信、自營商</span></div>')
dim2 = f"""
<section id="dim2" class="sec sec-well" aria-labelledby="h2x">
  <div class="container">
    {sec_head(2, "籌碼結構")}
    {figure(inst_flow_svg(inst["daily"]), f"三大法人每日買賣超（張），基準線為 0。來源：FinMind {src['institutional']['dataset']}，{rng('institutional')}。", flow_leg, wide=True)}
    <div class="split-2">
      {figure(line_svg([(r["date"], r["ratio"]) for r in fh["series"] if r.get("ratio") is not None], f"外資持股比率，{rng('foreign_holding')}", lambda v: f"{v:.2f}%"), f"外資持股比率（%）。來源：FinMind {src['foreign_holding']['dataset']}，{rng('foreign_holding')}。")}
      {figure(margin_svg(mg["series"]), f"融資餘額（張），提示含當日融券。來源：FinMind {src['margin']['dataset']}，{rng('margin')}。")}
    </div>
    <div class="split-2">
      {rows_dl([
          ("外資 20 日累計", dspan(lots_signed(cum["foreign"]), cum["foreign"]), f"外資成本區 {cz_txt}"),
          ("投信 20 日累計", dspan(lots_signed(cum["trust"]), cum["trust"]), "20 日合計"),
          ("自營商 20 日累計", dspan(lots_signed(cum["dealer"]), cum["dealer"]), "20 日合計"),
      ])}
      {rows_dl([
          ("外資持股比率", pct_plain(fh["last"], 2), f"區間 {pct_plain(fh['low'], 2)} 至 {pct_plain(fh['high'], 2)}，變動 {dspan(fpct(fh['change_pp'], 2, ' 個百分點'), fh['change_pp'])}"),
          ("融資餘額", lots(mg["margin_last"]), f"20 日 {dspan(lots_signed(mg['margin_change']), mg['margin_change'])}（{dspan(fpct(mg['margin_change_pct']), mg['margin_change_pct'])}）"),
          ("融券與券資比", f"{lots(mg['short_last'])}，{pct_plain(mg['short_margin_ratio_pct'], 2)}", f"券資比水準：{LEVEL_ZH[mg['short_margin_level']]}"),
      ])}
    </div>
  </div>
</section>
"""

# --- dim3
rev = d["revenue"]
q_rows = [[qlabel(q["quarter"]), N(f"{q['revenue'] / 1e8:,.2f}"), N(feps(q["eps"])), N(pct_plain(q["gross_margin_pct"], 2)),
           N(pct_plain(q["operating_margin_pct"], 2)), N(f"{q['dsi_days']:.1f}" if q.get("dsi_days") is not None else "無資料"),
           N(yi(q["non_operating"])), N(pct_plain(q["tax"] / q["pretax_income"] * 100) if q.get("pretax_income") else "無資料")]
          for q in fin["quarters"][-4:]]
cc = fin["cash_conversion"]
q_rows.append(("FULL", f"近四季 EPS 合計 {feps(fin['ttm_eps'])} 元，每股淨值 {fp(fin['bvps_latest'])} 元；營業現金流 {yi(cc['ttm_ocf'])}，淨利 {yi(cc['ttm_net_income'])}，現金轉換率 {dspan(format(cc['ratio'], '+.2f') + ' 倍', cc['ratio'])}。", "近四季合計"))
ocf_rows = [[qlabel(k), N(dspan(yi(v), v))] for k, v in list(fin["ocf_quarterly"].items())[-8:]]
dil = a["dilution"]
eq = a["earnings_quality"]
dim3 = f"""
<section id="dim3" class="sec" aria-labelledby="h3x">
  <div class="container">
    {sec_head(3, "營運與財務")}
    {figure(rev_svg(rev["last12"]), f"近 12 個月營收（上，億元）與年增率（下，%）。1 至 11 月累計 {yi(rev['ytd'])}，年增 {dspan(fpct(rev['ytd_yoy_pct']), rev['ytd_yoy_pct'])}。來源：FinMind {src['revenue']['dataset']}，{rng('revenue')}。", wide=True)}
    {table_fig(["季度", "營收（億）", "EPS（元）", "毛利率", "營益率", "存貨天數", "業外損益", "有效稅率"], q_rows, f"近 4 季營運指標。來源：FinMind {src['financials']['dataset']}，{rng('financials')}。")}
    <div class="split-2 split-2--wide-left">
      <div class="eq">
        <h3>獲利品質：成長是真的，現金還沒進來</h3>
        <p class="eq-focus">產業焦點：{esc(clean_copy(eq["focus"]))}</p>
        <p class="eq-text">{esc(clean_copy(eq["text"]))}</p>
        <p class="basis">依據：{linkify(eq["basis"])}（分析師判斷）</p>
      </div>
      {table_fig(["季度", "營業現金流"], ocf_rows, f"近 8 季營業現金流。來源：FinMind TaiwanStockCashFlowsStatement，{list(fin['ocf_quarterly'])[-8]} 至 {fin['latest_quarter']}。")}
    </div>
    <div class="well dil" data-dilution>
      <h3>股本稀釋查核</h3>
      <p class="dil-status">未轉換可轉債：{"有" if dil["has_cb"] else "無"}。已公告現增或私募：{"有" if dil["has_spo"] else "無"}。</p>
      <p>{esc(clean_copy(dil["summary"]))}</p>
      <p class="basis">依據：{linkify(dil["basis"])}</p>
    </div>
  </div>
</section>
"""

# --- dim4
val = d["valuation"]
peer_by = {p["code"]: p for p in a["peers"]}
p_rows = []
for pr in d["peers"]["rows"]:
    tgt = pr["code"] == CODE
    p = peer_by.get(pr["code"], {})
    p_rows.append([f"{name_zh} {CODE}" if tgt else f"{esc(p.get('name', pr['code']))} {pr['code']}", N(fmult(pr["PER"])), N(fmult(pr["PBR"])),
                   N(pct_plain(pr["dividend_yield"], 2)), "研究標的" if tgt else f"{esc(clean_copy(p['reason']))}<span class=\"basis\">依據：{linkify(p['basis'])}</span>"])
med = d["peers"]["median"]
p_rows.append(("FULL", f"同業中位數：本益比 {fmult(med['PER'])}，股價淨值比 {fmult(med['PBR'])}，殖利率 {pct_plain(med['dividend_yield'], 2)}。", "同業中位數"))

sc_rows = []
for s in x["scenarios"]:
    im = s["implied"]
    im_html = (f'<span class="num" data-implied="{s["name"]}">{fmult(im["value"])}</span><small>{POS_ZH[im["position"]]}</small>'
               if im else f'<span data-implied="{s["name"]}">無資料</span>')
    sc_rows.append([f'<span class="nowrap">{s["name"]} {s["label"]}</span>', N(f"{s['probability']}%"), N(feps(s["eps"])), N(fmult(s["multiple"])),
                    N(fp(s["target"])), N(dspan(fpct(s["upside_pct"]), s["upside_pct"])), im_html,
                    f"{esc(clean_copy(s['assumptions']))}<span class=\"basis\">依據：{linkify(s['basis'])}</span>"])
sc_rows.append(("FULL", f"機率加權目標價 {fp(x['weighted_target'])}（{dspan(fpct(x['weighted_upside_pct']), x['weighted_upside_pct'])}）；Base 潛在漲幅決定評等：{x['rating_zh']}（{x['rating_en']}）。", "加權結論"))

bl_ok = cb.get("applicable") and method != "PBR"
bl_note = (f"核心基準：近四季營益率 {pct_plain(cb['ttm_opm_pct'], 2)}、有效稅率 {pct_plain(cb['effective_tax_rate_pct'], 1)}"
           f"{'（排除離群季 ' + cb['tax_excluded_quarter'] + '）' if cb.get('tax_excluded_quarter') else ''}、"
           f"近 6 月營收年增中位數 {fpct(cb['yoy6_median_pct'])}，套用增速上限 {fpct(cb['growth_applied_pct'])}。"
           f"Base EPS 較未來四季核心基準 {fpct(x['baseline_deviation_pct'])}。"
           + (f"高波動提示：{'、'.join(VOL_ZH.get(r, r) for r in cb.get('volatility_reasons', []))}，核心基準僅供對照。" if cb.get("high_volatility") else ""))

dim4 = f"""
<section id="dim4" class="sec sec-well" aria-labelledby="h4x">
  <div class="container">
    {sec_head(4, "估值與目標價")}
    <div class="method">
      <h3>估值方法：{esc(method)}</h3>
      <p>{linkify(a["valuation_method_basis"])}</p>
    </div>
    <div class="split-2">
      {figure(band_svg(val["PER"], f"5 年本益比區間，{rng('valuation')}"), f"5 年本益比，現值 {fmult(val['PER']['current'])}，第 {val['PER']['current_percentile']:.1f} 百分位；色帶為 P25 至 P75。來源：FinMind {src['valuation']['dataset']}，{rng('valuation')}。")}
      {figure(band_svg(val["PBR"], f"5 年股價淨值比區間，{rng('valuation')}"), f"5 年股價淨值比，現值 {fmult(val['PBR']['current'])}，第 {val['PBR']['current_percentile']:.1f} 百分位。來源：FinMind {src['valuation']['dataset']}，{rng('valuation')}。")}
    </div>
    {table_fig(["公司", "本益比", "淨值比", "殖利率", "直接競爭理由"], p_rows, f"目標公司與 3 家直接競爭同業，同業理由屬分析師判斷。來源：FinMind TaiwanStockPER，{asof}。", "tbl-peer")}
    {table_fig(["情境", "機率", "未來四季 EPS", "本益比", "目標價", "潛在漲跌", f"隱含 {imp_metric}", "假設與依據"], sc_rows, f"12 個月情境模型（分析師判斷）。基準數據：FinMind，{rng('financials')} 財報與 {rng('valuation')} 估值。", "tbl-scen")}
    <div class="baseline">
      <div class="bl-figs">
        <div><span class="kpi-lbl">今年度核心基準 EPS</span><strong class="num" data-baseline="cy">{feps(cb.get("cy_eps") if bl_ok else None)}</strong></div>
        <div><span class="kpi-lbl">未來四季核心基準 EPS</span><strong class="num" data-baseline="ntm">{feps(cb.get("ntm_eps") if bl_ok else None)}</strong></div>
      </div>
      <p>{esc(bl_note)}</p>
    </div>
  </div>
</section>
"""

# --- dim5
moat_html = "".join(
    f'<div class="moat-item"><h3>{esc(clean_copy(it["title"]))}</h3><p>{esc(clean_copy(it["text"]))}</p><p class="basis">依據：{linkify(it["basis"])}</p></div>'
    for it in a["moat"])
cat_rows = [[esc(clean_copy(c["title"])), esc(clean_copy(c["timing"])), dspan(c["direction"], 1), esc(clean_copy(c["indicator"])), f'<span class="basis">{linkify(c["basis"])}</span>'] for c in a["catalysts"]]
risk_rows = [[esc(clean_copy(r["title"])), esc(clean_copy(r["timing"])), dspan(r["direction"], -1), esc(clean_copy(r["indicator"])), f'<span class="basis">{linkify(r["basis"])}</span>'] for r in a["risks"]]
facts_html = "".join(
    f'<li><span class="fact-src">{esc(f["source"])}，{esc(f["date"])}</span> {esc(clean_copy(f["text"]))} <a class="nowrap" href="{esc(f["url"])}" rel="noopener" target="_blank">原文</a></li>'
    for f in a["external_facts"])
dim5 = f"""
<section id="dim5" class="sec" aria-labelledby="h5x">
  <div class="container">
    {sec_head(5, "催化劑與風險")}
    <div class="moat-grid">{moat_html}</div>
    <details class="facts">
      <summary>報告引用的外部事實（{len(a['external_facts'])} 則，含來源與日期）</summary>
      <ol>{facts_html}</ol>
    </details>
    {table_fig(["催化劑", "時程", "方向", "觀察指標", "依據"], cat_rows, f"正向催化劑（分析師判斷），指標對應 FinMind 資料集，基準日 {asof}。", "tbl-cat")}
    {table_fig(["風險", "時程", "方向", "觀察指標", "依據"], risk_rows, f"下檔風險（分析師判斷），指標對應 FinMind 資料集，基準日 {asof}。", "tbl-cat")}
  </div>
</section>
"""

# --- dim6
def status_note(key, rr):
    if x[key] != "active":
        return f"不適用：{dv.SETUP_STATUS_ZH[x[key]]}"
    return "不具交易吸引力（低於 1.50）" if rr < 1.5 else "成立"


stop_txt = ("近 20 日最大量日低點 " + fp(m["w20_maxvol_low"]) + " 與 20 日線九七折 " + fp(dv.round_tick(m["ma20"] * 0.97))
            + " 中，取低於進場區且最接近者" if x["hard_stop_source"] == "candidate" else "兩個候選都不低於進場區，取進場區下緣九五折")
tb_rows = [[esc(clean_copy(t["condition"])), esc(clean_copy(t["threshold"])), esc(t["dataset"])] for t in a["thesis_breakers"]]
levels = [("t2", x["t2"], "T2"), ("t1", x["t1"], "T1"), ("entry", x["entry"], "進場"), ("sl", x["hard_stop"], "停損")]
s60 = series[-60:]
dim6 = f"""
<section id="dim6" class="sec" aria-labelledby="h6x">
  <div class="container">
    {sec_head(6, "交易部位與風控")}
    <div class="split-2">
      <div class="layer">
        <h3>波段層（數週）</h3>
        {rows_dl([
            ("拉回進場區", f"{fp(x['zone_low'])} 至 {fp(x['zone_high'])}", f"進場價 {fp(x['entry'])}；{'10 日與 20 日均線帶（外資成本區 ' + fp(cz['low']) + ' 至 ' + fp(cz['high']) + ' 未重疊）' if x['zone_source'] == 'ma_band' else '均線帶與法人成本區重疊段'}"),
            ("硬停損", fp(x["hard_stop"]), stop_txt),
            ("T1 與 T2", f"{fp(x['t1'])} 與 {fp(x['t2'])}", "T1 為 60 日高點；T2 取費氏 1.618 延伸與 Bull 目標價較低者"),
            ("拉回風報比", f'<span data-rr="pullback">{frr(x["rr_pullback"])}</span>', status_note("pullback_status", x["rr_pullback"])),
            ("突破觸發", fp(x["trigger"]), f"60 日高點，當日量需大於 {x['trigger_volume_lots']:,} 張（1.5 倍 20 日均量）；突破停損 {fp(x['breakout_stop'])}"),
            ("突破風報比", f'<span data-rr="breakout">{frr(x["rr_breakout"])}</span>', status_note("breakout_status", x["rr_breakout"])),
        ])}
      </div>
      <div class="layer">
        <h3>持有層（12 個月）</h3>
        {rows_dl([
            ("合理買進價", fp(x["fair_buy"]), "Base 目標價除以 1.15，收盤低於此價評等為買進"),
            ("Base 目標價", fp(base["target"]), f"較收盤 {dspan(fpct(base['upside_pct']), base['upside_pct'])}"),
            ("Bear 目標價", fp(bear["target"]), f"較收盤 {dspan(fpct(bear['upside_pct']), bear['upside_pct'])}"),
            ("持有風報比", f'<span data-rr="hold">{frr(x["rr_hold"])}</span>', status_note("hold_status", x["rr_hold"])),
        ])}
        <p class="note">拉回風報比偏高，是因為進場區只有 {fp(x['zone_low'])} 至 {fp(x['zone_high'])} 一個檔距，停損又貼近 20 日線；它的前提是股價先回到進場區，不是現價可追的訊號（分析師判斷）。</p>
      </div>
    </div>
    {table_fig(["論點破壞條件", "觸發門檻", "資料集"], tb_rows, f"論點破壞條件，含 2027-01-10 前公告的 12 月營收門檻。基準日 {asof}，對應 FinMind 資料集。")}
    {figure(kline_svg(s60, f"{name_zh} 近 60 日 K 線與交易價位，{s60[0]['date']} 至 {asof}", levels=levels), f"近 60 日 K 線與進場、T1、T2、停損線，價格軸不從零起。來源：FinMind {src['price']['dataset']}，{s60[0]['date']} 至 {asof}。", ma_legend(), wide=True)}
  </div>
</section>
"""

footer = f"""
<footer class="site-footer">
  <div class="container footer-inner">
    <div>
      <p class="footer-name">{esc(name_zh)} {CODE}</p>
      <p class="footer-disclaimer">本報告僅供研究參考，不構成任何投資建議。</p>
      <a class="text-link" href="../../index.html">回到報告總覽</a>
    </div>
    <dl class="footer-meta">
      <div><dt>資料來源</dt><dd>FinMind，截至 {esc(asof)}</dd></div>
      <div><dt>產出日期</dt><dd>{date.today().isoformat()}，工具版本 {esc(d['tool_version'])}</dd></div>
      <div><dt>資料缺口</dt><dd>{gaps_txt}</dd></div>
      <div><dt>生成模型</dt><dd><span data-meta="model">{esc(gen['model'])}</span>，推理強度 <span data-meta="effort">{esc(gen['effort'])}</span></dd></div>
    </dl>
  </div>
</footer>
"""

CSS = (WORK / "report.css").read_text(encoding="utf-8")

JS = """
(() => {
  const root = document.documentElement;
  const btn = document.getElementById("mode-toggle");
  const dark = () => (root.dataset.mode || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")) === "dark";
  const sync = () => { if (!btn) return; btn.textContent = dark() ? "淺色模式" : "深色模式"; btn.setAttribute("aria-pressed", String(dark())); };
  if (btn) {
    sync();
    btn.addEventListener("click", () => {
      const next = dark() ? "light" : "dark";
      root.dataset.mode = next;
      try { localStorage.setItem("tw-report-mode", next); } catch (e) {}
      sync();
    });
  }
  document.querySelectorAll(".plot").forEach((p) => { p.scrollLeft = p.scrollWidth; });
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.setAttribute("role", "status");
  document.body.appendChild(tip);
  const show = (el, x, y) => {
    tip.textContent = el.getAttribute("data-tip");
    tip.classList.add("show");
    tip.style.left = Math.max(8, Math.min(innerWidth - 300, x + 12)) + "px";
    tip.style.top = Math.max(8, y - 40) + "px";
  };
  document.addEventListener("pointermove", (e) => {
    const el = e.target.closest && e.target.closest("[data-tip]");
    if (el) show(el, e.clientX, e.clientY); else tip.classList.remove("show");
  });
  document.addEventListener("pointerdown", (e) => {
    const el = e.target.closest && e.target.closest("[data-tip]");
    if (el) show(el, e.clientX, e.clientY);
  });
})();
"""

label = f"{CODE} {name_zh}（{name_en}）"
desc = f"{label} 投資決策報告，資料截至 {asof}：當前動作、波段與 12 個月持有計畫、FinMind 數據與同業比較。"

PAGE = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="description" content="{esc(desc)}">
  <title>{esc(label)} 投資決策報告</title>
  <script>try{{var md=localStorage.getItem("tw-report-mode");if(md==="dark"||md==="light")document.documentElement.dataset.mode=md;}}catch(e){{}}</script>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wdth,wght@12..96,75..100,500..800&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;1,8..60,400&family=Noto+Sans+TC:wght@500;800&family=Noto+Serif+TC:wght@400&display=swap" rel="stylesheet">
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
