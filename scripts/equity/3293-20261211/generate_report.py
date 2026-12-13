"""Generate the 3293 IGS (International Games System) equity report.

Layout and charts only: every number comes from data_3293.json,
analysis_3293.json, or derive.derive(). Run from any directory.
"""

import html
import math
import re
import sys
from datetime import date
from pathlib import Path

WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[2]
sys.path.insert(0, str(ROOT / ".agents/skills/tw-equity-report/scripts"))
import derive as dv  # noqa: E402

CODE = "3293"
d, a = dv.load_work(WORK, CODE)
x = dv.derive(d, a)
m = d["price"]["metrics"]
fin = d["financials"]
val = d["valuation"]
inst = d["institutional"]
series = d["price"]["series"]
OUT = ROOT / dv.report_relpath(d, a)

E = html.escape
fp, fpct, fmult, feps, frr = dv.fmt_price, dv.fmt_pct, dv.fmt_mult, dv.fmt_eps, dv.fmt_rr
MARKET_ZH = {"twse": "上市", "tpex": "上櫃", "emerging": "興櫃"}
NAME = a["name_zh"]
NOTES = a["notes"]
ALIGN_ZH = {"bullish": "多頭排列", "bearish": "空頭排列", "mixed": "混合排列"}
LEVEL_ZH = {"low": "低", "medium": "中", "high": "高"}
POS_ZH = {"below_p25": "低於 P25", "p25_p75": "P25 至 P75", "p75_p90": "P75 至 P90", "above_p90": "高於 P90"}
PEER_NAMES = {p["code"]: p["name"] for p in a["peers"]}


def yi(v, dec=2):
    """NT$ amount in 億元."""
    return f"{v / 1e8:,.{dec}f}"


def signed(v, text, tag="span", cls="num"):
    return f'<{tag} class="{cls}" data-dir="{dv.sign_dir(v)}">{E(text)}</{tag}>'


def lots(v):
    return f"{v:+,} 張" if v else "0 張"


def link_basis(text):
    """Escape text and turn bare URLs into links named by their host."""
    out, i = [], 0
    s = str(text)
    for mt in re.finditer(r"https?://[A-Za-z0-9\-._~:/?#@!$&*+=%]+", s):
        url = mt.group(0).rstrip(".:!?")
        out.append(E(s[i:mt.start()]))
        out.append(f'<a href="{E(url)}" rel="noopener">{E(url.split("//", 1)[1].split("/", 1)[0])}</a>')
        i = mt.start() + len(url)
    out.append(E(s[i:]))
    return "".join(out)


# ------------------------------------------------------------------ charts

def scale(v0, v1, p0, p1):
    k = (p1 - p0) / (v1 - v0) if v1 != v0 else 0
    return lambda v: p0 + (v - v0) * k


def nice_ticks(lo, hi, n=4):
    step = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(step)) if step > 0 else 1
    for f in (1, 2, 2.5, 5, 10):
        if step <= f * mag:
            step = f * mag
            break
    start = (lo // step + 1) * step
    out, v = [], start
    while v < hi:
        out.append(round(v, 2))
        v += step
    return out


def candle_svg(rows, label, levels=None, height=460):
    """K-line with MA5/10/20/60 and volume; levels draw horizontal plan lines."""
    W, PL, PT = 1200, 8, 16
    PR = 170 if levels else 72
    PH = height - 130
    VT, VH = PT + PH + 26, 70
    n = len(rows)
    first = series.index(rows[0])
    lo = min(r["low"] for r in rows)
    hi = max(r["high"] for r in rows)
    for lv in (levels or []):
        lo, hi = min(lo, lv[1]), max(hi, lv[1])
    pad = (hi - lo) * 0.06
    lo, hi = lo - pad, hi + pad
    y = scale(lo, hi, PT + PH, PT)
    step = (W - PL - PR) / n
    xc = lambda i: PL + step * (i + 0.5)  # noqa: E731
    vmax = max(r["volume_lots"] for r in rows)
    vy = scale(0, vmax, VT + VH, VT)
    g = [f'<svg viewBox="0 0 {W} {height}" class="chart chart--k" role="img" aria-label="{E(label)}">']
    lvl_y = [y(v) for _, v, _ in (levels or [])]
    for t in nice_ticks(lo, hi):
        g.append(f'<line class="grid" x1="{PL}" x2="{W - PR}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>')
        if all(abs(y(t) - ly) > 16 for ly in lvl_y):
            g.append(f'<text class="ax" x="{W - PR + 8}" y="{y(t) + 4:.1f}">{fp(t)}</text>')
    g.append(f'<line class="grid" x1="{PL}" x2="{W - PR}" y1="{VT + VH}" y2="{VT + VH}"/>')
    g.append(f'<text class="ax" x="{W - 4}" y="{VT + 10}" text-anchor="end">{vmax:,} 張</text>')
    prev_month = None
    for i, r in enumerate(rows):
        mth = r["date"][:7]
        if mth != prev_month and i > 0:
            g.append(f'<text class="ax" x="{xc(i):.1f}" y="{height - 6}" text-anchor="middle">{mth}</text>')
        prev_month = mth
    bw = max(2.0, step * 0.62)
    order = sorted(levels or [], key=lambda lv: -lv[1])
    for key, v, name in order:
        g.append(f'<line class="lvl lvl--{key}" data-line="{key}" data-value="{v}" x1="{PL}" x2="{W - PR}" '
                 f'y1="{y(v):.1f}" y2="{y(v):.1f}" data-tip="{E(name + " " + fp(v))}"/>')
    for i, r in enumerate(rows):
        dr = dv.bar_dir(series, first + i)
        cx = xc(i)
        tip = (f'{r["date"]} 開 {fp(r["open"])} 高 {fp(r["high"])} 低 {fp(r["low"])} '
               f'收 {fp(r["close"])} 量 {r["volume_lots"]:,} 張')
        top, bot = y(max(r["open"], r["close"])), y(min(r["open"], r["close"]))
        g.append(f'<line class="wick" data-w="{dr}" x1="{cx:.1f}" x2="{cx:.1f}" y1="{y(r["high"]):.1f}" y2="{y(r["low"]):.1f}"/>')
        g.append(f'<rect class="body" data-date="{r["date"]}" data-dir="{dr}" data-tip="{E(tip)}" '
                 f'x="{cx - bw / 2:.1f}" y="{top:.1f}" width="{bw:.1f}" height="{max(1.2, bot - top):.1f}"/>')
        g.append(f'<rect class="vol" data-date="{r["date"]}" data-dir="{dr}" data-tip="{E(r["date"] + " 成交 " + format(r["volume_lots"], ",") + " 張")}" '
                 f'x="{cx - bw / 2:.1f}" y="{vy(r["volume_lots"]):.1f}" width="{bw:.1f}" height="{VT + VH - vy(r["volume_lots"]):.1f}"/>')
    for key in ("ma60", "ma20", "ma10", "ma5"):
        pts = [f"{xc(i):.1f},{y(r[key]):.1f}" for i, r in enumerate(rows) if r.get(key) is not None]
        if len(pts) > 1:
            g.append(f'<polyline class="ma ma--{key}" points="{" ".join(pts)}"/>')
    tys = spread([y(v) + 5 for _, v, _ in order], 26)
    for (key, v, name), ty in zip(order, tys):
        yy = y(v)
        if abs(ty - 5 - yy) > 2:
            g.append(f'<line class="tick" x1="{W - PR}" x2="{W - PR + 6}" y1="{yy:.1f}" y2="{ty - 5:.1f}"/>')
        g.append(f'<text class="lvl-t" x="{W - PR + 10}" y="{ty:.1f}">{E(name)} {fp(v)}</text>')
    g.append("</svg>")
    return "".join(g)


def line_svg(pts, label, refs=(), height=320, fmt=fp, W=1200, PR=72, ticks=True, last_note=None, ref_side="right"):
    """One accent series with labelled horizontal references; None values break the line."""
    PL, PT, PB = 8, 18, 30
    vals = [v for _, v in pts if v is not None] + [v for _, v in refs]
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.08 or 1
    lo, hi = lo - pad, hi + pad
    y = scale(lo, hi, height - PB, PT)
    n = len(pts)
    xs = scale(0, n - 1, PL, W - PR)
    g = [f'<svg viewBox="0 0 {W} {height}" class="chart" role="img" aria-label="{E(label)}">']
    if ticks:
        for t in nice_ticks(lo, hi):
            g.append(f'<line class="grid" x1="{PL}" x2="{W - PR}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                     f'<text class="ax" x="{W - PR + 16}" y="{y(t) + 4:.1f}">{fmt(t)}</text>')
    for name, v in refs:
        g.append(f'<line class="ref" x1="{PL}" x2="{W - PR}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>')
        if ref_side == "right":
            g.append(f'<text class="ax ax--ref" x="{W - PR + 16}" y="{y(v) + 4:.1f}">{E(name)}</text>')
        else:
            g.append(f'<text class="ref-t" x="{PL + 6}" y="{y(v) - 6:.1f}">{E(name)}</text>')
    if n <= 40:
        for i in range(0, n, 5):
            g.append(f'<text class="ax" x="{xs(i):.1f}" y="{height - 8}" text-anchor="{"start" if i == 0 else "middle"}">{pts[i][0][5:]}</text>')
    else:
        prev = None
        for i, (dt, _) in enumerate(pts):
            key = dt[:4] if n > 150 else dt[:7]
            if key != prev and i > 0:
                g.append(f'<text class="ax" x="{xs(i):.1f}" y="{height - 8}" text-anchor="middle">{key}</text>')
            prev = key
    seg = []
    for i, (_, v) in enumerate(pts + [("", None)]):
        if v is None:
            if len(seg) > 1:
                g.append(f'<polyline class="series" points="{" ".join(seg)}"/>')
            seg = []
        else:
            seg.append(f"{xs(i):.1f},{y(v):.1f}")
    tips = ";".join(f"{dt} {fmt(v)}" if v is not None else f"{dt} 無資料" for dt, v in pts)
    g.append(f'<rect class="hit" x="{PL}" y="{PT}" width="{W - PL - PR}" height="{height - PB - PT}" '
             f'data-tips="{E(tips)}" data-tip="{E(pts[-1][0] + " " + fmt(pts[-1][1]))}"/>')
    dt, v = pts[-1]
    g.append(f'<circle class="mark" cx="{xs(n - 1):.1f}" cy="{y(v):.1f}" r="7"/>')
    if last_note:
        ly = height - PB - 12
        g.append(f'<line class="lead" x1="{xs(n - 1):.1f}" x2="{xs(n - 1):.1f}" y1="{y(v) + 9:.1f}" y2="{ly - 20:.1f}"/>'
                 f'<text class="note" x="{W - 6}" y="{ly:.1f}" text-anchor="end">{E(last_note)}</text>')
    g.append("</svg>")
    return "".join(g)


def flow_svg(key, name):
    rows = inst["daily"]
    W, H, PL, PR = 1200, 150, 8, 96
    vals = [r[key] for r in rows]
    mx = max(1, max(abs(v) for v in vals))
    y = scale(-mx, mx, H - 14, 14)
    step = (W - PL - PR) / len(rows)
    bw = min(24, step * 0.6)
    g = [f'<svg viewBox="0 0 {W} {H}" class="chart chart--flow" role="img" aria-label="{E(name)}每日買賣超">',
         f'<line class="axis0" x1="{PL}" x2="{W - PR}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>',
         f'<text class="ax" x="{W - PR + 8}" y="{y(mx) + 4:.1f}">{mx:,} 張</text>',
         f'<text class="ax" x="{W - PR + 8}" y="{y(-mx) + 4:.1f}">{-mx:,} 張</text>']
    for i, r in enumerate(rows):
        v = r[key]
        top, bot = (y(v), y(0)) if v >= 0 else (y(0), y(v))
        g.append(f'<rect class="flow" data-flow="{key}" data-date="{r["date"]}" data-dir="{dv.sign_dir(v)}" '
                 f'data-tip="{E(r["date"] + " " + name + " " + lots(v))}" x="{PL + step * i + (step - bw) / 2:.1f}" '
                 f'y="{top:.1f}" width="{bw:.1f}" height="{max(1.0, bot - top):.1f}"/>')
    g.append("</svg>")
    return "".join(g)


def revenue_svg():
    rows = d["revenue"]["series24"]
    yoy = {r["period"]: r["yoy_pct"] for r in d["revenue"]["last12"]}
    W, H, PL, PR, PT, PB = 1200, 300, 8, 96, 16, 30
    mx = max(r["revenue"] for r in rows)
    y = scale(0, mx * 1.08, H - PB, PT)
    step = (W - PL - PR) / len(rows)
    bw = min(24, step * 0.7)
    g = [f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="月營收 24 個月">']
    for t in nice_ticks(0, mx * 1.08):
        g.append(f'<line class="grid" x1="{PL}" x2="{W - PR}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                 f'<text class="ax" x="{W - PR + 8}" y="{y(t) + 4:.1f}">{t / 1e8:.0f} 億</text>')
    g.append(f'<line class="grid" x1="{PL}" x2="{W - PR}" y1="{y(0):.1f}" y2="{y(0):.1f}"/>')
    for i, r in enumerate(rows):
        cx = PL + step * (i + 0.5)
        recent = r["period"] in yoy
        tip = f'{r["period"]} {yi(r["revenue"], 3)} 億元' + (f'，年增 {fpct(yoy[r["period"]])}' if recent else "")
        g.append(f'<rect class="bar{" bar--now" if recent else ""}" data-tip="{E(tip)}" x="{cx - bw / 2:.1f}" '
                 f'y="{y(r["revenue"]):.1f}" width="{bw:.1f}" height="{y(0) - y(r["revenue"]):.1f}"/>')
        if r["period"][5:] in ("01", "07"):
            g.append(f'<text class="ax" x="{cx:.1f}" y="{H - 8}" text-anchor="middle">{r["period"]}</text>')
    g.append("</svg>")
    return "".join(g)


def band_ruler(metric):
    """Horizontal percentile ruler: P10 to P90 band, P25 to P75 box, P50 tick, current marker."""
    b = val[metric]
    W, H, PL, PR = 640, 150, 16, 16
    lo = min(b["p10"], b["current"]) * 0.92
    hi = max(b["p90"], b["current"]) * 1.04
    xv = scale(lo, hi, PL, W - PR)
    yb, bh = 58, 30
    g = [f'<svg viewBox="0 0 {W} {H}" class="chart chart--ruler" role="img" aria-label="{metric} 五年百分位區間">',
         f'<rect class="band-outer" x="{xv(b["p10"]):.1f}" y="{yb}" width="{xv(b["p90"]) - xv(b["p10"]):.1f}" height="{bh}" '
         f'data-tip="{E(f"P10 {fmult(b["p10"])} 至 P90 {fmult(b["p90"])}")}"/>',
         f'<rect class="band-inner" x="{xv(b["p25"]):.1f}" y="{yb}" width="{xv(b["p75"]) - xv(b["p25"]):.1f}" height="{bh}" '
         f'data-tip="{E(f"P25 {fmult(b["p25"])} 至 P75 {fmult(b["p75"])}")}"/>',
         f'<line class="band-mid" x1="{xv(b["p50"]):.1f}" x2="{xv(b["p50"]):.1f}" y1="{yb - 6}" y2="{yb + bh + 6}"/>']
    for k in (10, 25, 50, 75, 90):
        v = b[f"p{k}"]
        row = 22 if k in (10, 50, 90) else 42
        anchor = "start" if k == 10 else "end" if k == 90 else "middle"
        g.append(f'<line class="grid" x1="{xv(v):.1f}" x2="{xv(v):.1f}" y1="{yb + bh}" y2="{yb + bh + row - 14}"/>'
                 f'<text class="ax" x="{xv(v) - (6 if k == 10 else -6 if k == 90 else 0):.1f}" y="{yb + bh + row}" text-anchor="{anchor}">P{k} {fmult(v)}</text>')
    cx = xv(b["current"])
    g.append(f'<line class="now-line" x1="{cx:.1f}" x2="{cx:.1f}" y1="{yb - 14}" y2="{yb + bh + 4}"/>'
             f'<circle class="mark" cx="{cx:.1f}" cy="{yb - 18}" r="7" data-tip="{E(f"現值 {fmult(b["current"])}，第 {b["current_percentile"]:.1f} 百分位")}"/>'
             f'<text class="note" x="{max(cx - 10, PL):.1f}" y="{yb - 32}">現值 {fmult(b["current"])}，第 {b["current_percentile"]:.1f} 百分位</text>')
    g.append("</svg>")
    return "".join(g)


# ------------------------------------------------------------------ figures and tables

def figure(body, caption, wide=False, cls=""):
    classes = " ".join(c for c in (("fig--scroll" if wide else ""), cls) if c)
    attr = f' class="{classes}"' if classes else ""
    return f'<figure{attr}><div class="fig-body">{body}</div><figcaption>{caption}</figcaption></figure>'


def table(head, rows=(), num_cols=(), stack=False, nowrap=(), lead=False):
    th = "".join(f'<th{" class=\"num\"" if i in num_cols else ""}>{h}</th>' for i, h in enumerate(head))
    trs = []
    for r in rows:
        cells = r[0] if isinstance(r, tuple) else r
        cls = f' class="{r[1]}"' if isinstance(r, tuple) and r[1] else ""
        tds = []
        for i, c in enumerate(cells):
            cl = " ".join(k for k, on in (("num", i in num_cols), ("nw", i in nowrap)) if on)
            lab = f' data-label="{E(re.sub(r"<[^>]+>", "", head[i]))}"' if stack else ""
            body = f'<span class="cv">{c}</span>' if stack else c
            tds.append(f'<td{f" class={chr(34)}{cl}{chr(34)}" if cl else ""}{lab}>{body}</td>')
        trs.append(f"<tr{cls}>" + "".join(tds) + "</tr>")
    return f'<div class="tbl{" tbl--stack" if stack else ""}{" tbl--lead" if lead else ""}"><table><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'


def kv(items):
    return '<dl class="kv">' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in items) + "</dl>"


# ------------------------------------------------------------------ sections

asof = d["asof"]
W20 = f'{m["w20_start"]} 至 {asof}'
base, bull, bear = (next(s for s in x["scenarios"] if s["name"] == n) for n in ("Base", "Bull", "Bear"))
qs = fin["quarters"]
cb = fin["core_baseline"]
judg = '<span class="tag tag--judg">分析師判斷</span>'


def section(i, title, body, band=False):
    cls = "dim" + (" dim--band" if band else "")
    return (f'<section id="dim{i}" class="{cls}"><div class="container"><header class="dim-head">'
            f'<h2>{E(title)}</h2><p class="verdict">{E(a["verdicts"]["dim" + str(i)])}</p></header>{body}</div></section>')


# hero: the price rail, every decision price as a guide hairline around the close
def spread(ys, gap):
    """Move label baselines apart by at least gap, keeping each cluster centred on its targets."""
    groups = [[y] for y in sorted(ys)]
    moved = True
    while moved:
        moved = False
        out = []
        for g in groups:
            if out:
                prev = out[-1]
                top = sum(prev) / len(prev) - gap * (len(prev) - 1) / 2
                ptop = top + gap * (len(prev) - 1)
                gtop = sum(g) / len(g) - gap * (len(g) - 1) / 2
                if gtop - ptop < gap:
                    out[-1] = prev + g
                    moved = True
                    continue
            out.append(g)
        groups = out
    res = []
    for g in groups:
        top = sum(g) / len(g) - gap * (len(g) - 1) / 2
        res += [top + gap * i for i in range(len(g))]
    return res


def tag(status):
    """State pill: teal means a setup is open, an outline means it is not."""
    if status == "active":
        return '<span class="tag tag--in">可用</span>'
    return f'<span class="tag tag--out">未啟動</span>'


def ledger():
    """The hero signature: every decision price as a ruled row, priced against the close."""
    rows = [
        ("Bull 目標", bull["target"], None, "12 個月樂觀情境"),
        ("Base 目標", base["target"], x["hold_status"], "持有層，12 個月"),
        ("波段 T2", x["t2"], None, "波段目標"),
        ("突破觸發", x["trigger"], x["breakout_status"], f'60 日高點，量需 &gt; {x["trigger_volume_lots"]:,} 張'),
        ("合理買進價", x["fair_buy"], None, "評等轉為買進的收盤"),
        ("收盤", x["close"], "close", asof),
        ("拉回進場", x["entry"], x["pullback_status"], f'進場區 {fp(x["zone_low"])} 至 {fp(x["zone_high"])}'),
        ("停損", x["hard_stop"], None, "拉回設定的硬停損"),
        ("Bear 目標", bear["target"], None, "12 個月悲觀情境"),
    ]
    rows.sort(key=lambda r: -r[1])
    out = []
    for name, v, status, note in rows:
        if status == "close":
            out.append(f'<li class="lg lg--close"><span class="lg-n">{name}</span><span class="lg-v num">{fp(v)}</span>'
                       f'<span class="lg-d">基準</span><span class="lg-s"><span class="tag tag--on">現價</span></span><span class="lg-note">{note}</span></li>')
            continue
        pct = (v / x["close"] - 1) * 100
        out.append(f'<li class="lg" data-tip="{E(name + " " + fp(v) + "，距收盤 " + fpct(pct))}"><span class="lg-n">{name}</span>'
                   f'<span class="lg-v num">{fp(v)}</span>{signed(pct, fpct(pct), cls="lg-d num")}'
                   f'<span class="lg-s">{tag(status) if status else ""}</span><span class="lg-note">{note}</span></li>')
    return '<ol class="ledger">' + "".join(out) + "</ol>"


kpis = [
    ("收盤", f'<span class="num" data-kpi="close">{fp(x["close"])}</span>'),
    ("評等", f'<span data-kpi="rating">{x["rating_zh"]}</span>'),
    ("Base 目標", f'<span class="num" data-kpi="target">{fp(base["target"])}</span>'),
    ("Base 上漲空間", f'<span class="num" data-kpi="upside" data-dir="{dv.sign_dir(base["upside_pct"])}">{fpct(base["upside_pct"])}</span>'),
    ("拉回 R:R", f'<span class="num" data-kpi="rr">{frr(x["rr_pullback"])}</span>'),
    ("資料日", f'<span class="num" data-kpi="asof">{asof}</span>'),
]
hero = f"""
<section class="hero" aria-labelledby="hero-h">
 <div class="container hero-in">
  <div class="hero-text">
    <h1 id="hero-h"><span class="h-co">{NAME} {CODE}</span><span class="h-act" data-kpi="action">{x['action_zh']}</span></h1>
    <p class="cond">{E(x['action_note'])}</p>
    <p class="hero-act"><a class="btn btn--primary" href="#dim6">看交易計畫</a><a class="btn" href="#dim4">看估值</a></p>
    <p class="who">{E(a['name_en'])}，{MARKET_ZH[a['market']]}，{E(a['industry'])}，資料日 {asof}</p>
  </div>
  <figure class="hero-fig">
    <div class="fig-body">{ledger()}</div>
    <figcaption>決策價位表，依價格由高到低；收盤取自 FinMind TaiwanStockPrice，{asof}；目標價、進場與停損由情境與法人成本區計算</figcaption>
  </figure>
  <dl class="kpis">{''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k, v in kpis)}</dl>
 </div>
</section>"""

# dim1
k_rows = series[-80:]
fs = m["float_settling"]
LEGEND_K = ('<span class="legend"><i class="sw sw--up"></i>收紅（收 &gt; 開）<i class="sw sw--down"></i>收綠（收 &lt; 開）'
            '，平盤依前一日收盤')
dim1 = section(1, "價量與均線", f"""
{figure(candle_svg(k_rows, "近 80 日 K 線與均線"),
        f'K 線、MA5／10／20／60 與成交量，FinMind TaiwanStockPrice，{k_rows[0]["date"]} 至 {asof}。'
        + LEGEND_K + '；<i class="sw sw--ma5"></i>MA5<i class="sw sw--ma10"></i>MA10'
        '<i class="sw sw--ma20"></i>MA20<i class="sw sw--ma60"></i>MA60</span>', wide=True)}
<div class="cols">
{kv([
    ("W20 高點", f'<span class="num">{fp(m["w20_high"])}</span>（{m["w20_high_date"]}）'),
    ("W20 低點", f'<span class="num">{fp(m["w20_low"])}</span>（{m["w20_low_date"]}）'),
    ("均線", f'MA5 <span class="num">{fp(m["ma5"])}</span>，MA10 <span class="num">{fp(m["ma10"])}</span>，MA20 <span class="num">{fp(m["ma20"])}</span>，MA60 <span class="num">{fp(m["ma60"])}</span>'),
    ("排列", ALIGN_ZH[m["alignment"]]),
    ("5 日斜率", f'MA20 {signed(m["ma20_slope_5d"], f"{m["ma20_slope_5d"]:+.2f}")}，MA60 {signed(m["ma60_slope_5d"], f"{m["ma60_slope_5d"]:+.2f}")}'),
    ("月線乖離", signed(m["bias_ma20_pct"], fpct(m["bias_ma20_pct"]))),
])}
{kv([
    ("糾結", f'{"是" if m["squeeze"] else "否"}，三線間距 <span class="num">{m["ma_spread_pct"]:.2f}%</span>（門檻 2%）'),
    ("20 日均量", f'<span class="num">{m["vol_avg20_lots"]:,}</span> 張'),
    ("爆量日", "、".join(dt[5:] for dt in m["spike_days"]) + '（量 &gt; 均量 1.5 倍）'),
    ("量縮日", f'{len(m["dryup_days"])} 天：' + "、".join(dt[5:] for dt in m["dryup_days"])),
    ("浮額沉澱", f'{"成立" if fs["signal"] else "不成立"}：融資 W20 變動 {signed(fs["margin_change"], lots(fs["margin_change"]))}，量縮 {fs["dryup_count"]} 天'),
    ("趨勢濾網", "通過" if x["trend_ok"] else f'未通過：收盤 <span class="num">{fp(m["close"])}</span> 同時低於 MA20 與 MA60'),
])}
</div>""")

# dim2
fh, mg = d["foreign_holding"], d["margin"]
cz = inst["cost_zone"]
cum = inst["cum"]
flows = "".join(
    (f'<div class="flow-row"><div class="flow-head"><h3>{n}</h3><p class="cum">20 日累計 {signed(cum[k], lots(cum[k]))}</p></div>{flow_svg(k, n)}</div>'
     if any(r[k] for r in inst["daily"]) else
     f'<div class="flow-row flow-row--none"><div class="flow-head"><h3>{n}</h3><p class="cum">{n} 20 日零交易</p></div></div>')
    for k, n in (("foreign", "外資"), ("trust", "投信"), ("dealer", "自營商")))
dim2 = section(2, "籌碼結構", f"""
{figure(flows, f'三大法人每日買賣超（張），FinMind TaiwanStockInstitutionalInvestorsBuySell，{W20}；紅為買超、綠為賣超', wide=True)}
<div class="cols">
{figure(line_svg([(r["date"], r["ratio"]) for r in fh["series"]], "外資持股比率", height=360, fmt=lambda v: f"{v:.2f}%", W=640),
        f'外資持股比率（%），FinMind TaiwanStockShareholding，{W20}')}
{figure(table(["項目", "期初", "期末", "變動"], [
    ["融資餘額（張）", f'{mg["margin_first"]:,}', f'{mg["margin_last"]:,}', signed(mg["margin_change"], f'{mg["margin_change"]:+,}（{fpct(mg["margin_change_pct"])}）')],
    ["融券餘額（張）", f'{mg["short_first"]:,}', f'{mg["short_last"]:,}', signed(mg["short_change"], f'{mg["short_change"]:+,}')],
    ["外資持股（%）", f'{fh["first"]:.2f}', f'{fh["last"]:.2f}', signed(fh["change_pp"], f'{fh["change_pp"]:+.2f} 個百分點')],
], num_cols=(1, 2, 3)), f'融資融券與外資持股，FinMind TaiwanStockMarginPurchaseShortSale、TaiwanStockShareholding，{W20}')}
</div>
{kv([
    ("外資持股區間", f'<span class="num">{fh["low"]:.2f}% 至 {fh["high"]:.2f}%</span>'),
    ("券資比", f'<span class="num">{mg["short_margin_ratio_pct"]:.1f}%</span>，{LEVEL_ZH[mg["short_margin_level"]]}（低於 5% 為低）'),
    ("法人成本區", f'{"外資" if cz["group"] == "foreign" else "投信"} {cz["days"]} 個買超日量加權均價 <span class="num">{fp(cz["price"])}</span>，區間 <span class="num">{fp(cz["low"])} 至 {fp(cz["high"])}</span>'),
])}""")

# dim3
rev = d["revenue"]
dil = a["dilution"]
eq = a["earnings_quality"]
q_rows = []
for q in qs:
    ocf = fin["ocf_quarterly"].get(q["quarter"])
    q_rows.append([q["quarter"][:7], yi(q["revenue"]), f'{q["gross_margin_pct"]:.2f}%', f'{q["operating_margin_pct"]:.2f}%',
                   f'{q["eps"]:.2f}', f'{q["dsi_days"]:.1f}', yi(ocf) if ocf is not None else "無資料"])
m_rows = [[r["period"], yi(r["revenue"], 3), signed(r["mom_pct"], fpct(r["mom_pct"])), signed(r["yoy_pct"], fpct(r["yoy_pct"]))]
          for r in reversed(rev["last12"])]
cc = fin["cash_conversion"]
dim3 = section(3, "營運與財務", f"""
{figure(revenue_svg(), f'月營收（億元），近 12 個月以高對比長條標示，FinMind TaiwanStockMonthRevenue，{rev["series24"][0]["period"]} 至 {rev["latest_period"]}', wide=True)}
<div class="cols cols--wide">
{figure(table(["月份", "營收（億元）", "月增", "年增"], m_rows, num_cols=(1, 2, 3)),
        f'近 12 個月營收，FinMind TaiwanStockMonthRevenue，{rev["last12"][0]["period"]} 至 {rev["latest_period"]}')}
<div>
{kv([
    (f'{rev["latest_period"][:4]} 年累計', f'<span class="num">{yi(rev["ytd"])}</span> 億元，年增 {signed(rev["ytd_yoy_pct"], fpct(rev["ytd_yoy_pct"]))}（去年同期 {yi(rev["ytd_prev"])} 億元）'),
    ("TTM EPS", f'<span class="num">{fin["ttm_eps"]:.2f}</span> 元（{"、".join(q[:7] for q in fin["last4"])}）'),
    ("存貨天數", f'<span class="num">{qs[-1]["dsi_days"]:.1f}</span> 天（{qs[-1]["quarter"][:7]}）'),
    ("現金轉換", f'<span class="num">{cc["ratio"]:.2f}</span> 倍：TTM 營業現金流 {yi(cc["ttm_ocf"])} 億、淨利 {yi(cc["ttm_net_income"])} 億'),
])}
<div class="dilution" data-dilution><h3>可轉債與現增</h3><p>可轉債：{"有" if dil["has_cb"] else "無"}；待發行現金增資：{"有" if dil["has_spo"] else "無"}。{E(dil["summary"])}</p><p class="src">{link_basis(dil["basis"])}</p></div>
</div>
</div>
{figure(table(["季度", "營收（億元）", "毛利率", "營益率", "EPS", "DSI（天）", "營業現金流（億元）"], q_rows, num_cols=(1, 2, 3, 4, 5, 6), stack=True, nowrap=(0,)),
        f'近 8 季損益、存貨天數與營業現金流，FinMind TaiwanStockFinancialStatements、TaiwanStockBalanceSheet、TaiwanStockCashFlowsStatement，{qs[0]["quarter"]} 至 {qs[-1]["quarter"]}', wide=True)}
<div class="split split--note"><div class="note-block"><h3>獲利品質 {judg}</h3><p class="focus">{E(eq["focus"])}</p><p>{E(eq["text"])}</p></div>
<aside class="note-side"><p class="side-k">依據</p><p class="src">{link_basis(eq["basis"])}</p></aside></div>""")

# dim4
RATING_RULE = (" 高於 +15%" if base["upside_pct"] > 15 else " 介於 −5% 至 +15%" if base["upside_pct"] >= -5 else " 低於 −5%").replace("−", "-")
import statistics
_per_pos = [(p["date"], p["v"]) for p in val["PER"]["series"] if p["v"] > 0]
per_year_rows = []
for yr in sorted({dt[:4] for dt, _ in _per_pos if dt[:4] >= "2022"}):
    vs = [v for dt, v in _per_pos if dt[:4] == yr]
    per_year_rows.append([yr, fmult(statistics.median(vs)), fmult(min(vs)), fmult(max(vs)), str(len(vs))])
per_year_first = next(dt for dt, _ in _per_pos if dt[:4] >= "2022")
per_recent_median = statistics.median([v for dt, v in _per_pos if dt[:4] in ("2025", "2026")])
peer_rows = []
for r in d["peers"]["rows"]:
    me = r["code"] == CODE
    nm = f"{NAME}（本股）" if me else E(PEER_NAMES.get(r["code"], r["code"]))
    reason = "" if me else E(next(p["reason"] for p in a["peers"] if p["code"] == r["code"]))
    per_txt = fmult(r["PER"]) if r["PER"] > 0 else "不適用（虧損）"
    peer_rows.append(([f'{r["code"]} {nm}', per_txt, fmult(r["PBR"]), f'{r["dividend_yield"]:.2f}%', reason],
                      "row--self" if me else ""))
med = d["peers"]["median"]
peer_rows.append(["同業中位數", fmult(med["PER"]), fmult(med["PBR"]), f'{med["dividend_yield"]:.2f}%', E(NOTES["peer_median"])])
sc_rows = []
for s in x["scenarios"]:
    im = s["implied"]
    sc_rows.append(([f'{s["name"]} {s["label"]}', f'{s["eps"]:.2f}', fmult(s["multiple"]),
                     f'<strong class="num">{fp(s["target"])}</strong>', signed(s["upside_pct"], fpct(s["upside_pct"])),
                     f'<span class="num" data-implied="{s["name"]}">{fmult(im["value"])}</span><br><small>{POS_ZH[im["position"]]}</small>',
                     f'{s["probability"]}%', f'<small>{E(s["assumptions"])}</small>'],
                    "row--base" if s["name"] == "Base" else ""))
per = val["PER"]
per_pts = [(p["date"], p["v"] if p["v"] > 0 else None) for p in per["series"]]
if per_pts[-1][0] != val["date"]:
    per_pts.append((val["date"], per["current"]))
per_chart = line_svg(
    per_pts, "近五年本益比（週資料）",
    refs=[(f"P75 {fmult(per['p75'])}", per["p75"]), (f"P50 {fmult(per['p50'])}", per["p50"]), (f"P25 {fmult(per['p25'])}", per["p25"])],
    height=380, PR=112, fmt=fmult, ticks=False,
    last_note=f"現值 {fmult(per['current'])}，第 {per['current_percentile']:.1f} 百分位")
dim4 = section(4, "估值與目標價", f"""
{figure(per_chart, f'本益比週資料，FinMind TaiwanStockPER，{val["start"]} 至 {val["date"]}；參考線為五年 P25、P50、P75', wide=True)}
<div class="cols">
{figure(band_ruler("PER"), f'本益比五年百分位，現值 {fmult(val["PER"]["current"])} 位於第 {val["PER"]["current_percentile"]:.1f} 百分位；FinMind TaiwanStockPER，{val["start"]} 至 {val["date"]}')}
{figure(band_ruler("PBR"), f'股價淨值比五年百分位，現值 {fmult(val["PBR"]["current"])} 位於第 {val["PBR"]["current_percentile"]:.1f} 百分位，FinMind TaiwanStockPER，{val["start"]} 至 {val["date"]}')}
</div>
{figure(table(["公司", "PER", "PBR", "殖利率", "為何是直接競爭者（分析師判斷）"], peer_rows, num_cols=(1, 2, 3), stack=True, nowrap=(0,)),
        f'同業估值矩陣，FinMind TaiwanStockPER，{asof}', wide=True)}
{figure(table(["情境", "EPS", "PER", "目標價", "上漲空間", "隱含 PBR", "機率", "假設（分析師判斷）"], sc_rows, num_cols=(1, 2, 3, 4, 5, 6), stack=True, lead=True, nowrap=(0,)),
        f'12 個月三情境，EPS 以 FinMind TaiwanStockFinancialStatements（{qs[0]["quarter"]} 至 {qs[-1]["quarter"]}）為底，倍數錨定 FinMind TaiwanStockPER 五年區間，{val["start"]} 至 {val["date"]}；情境與機率為分析師判斷', wide=True)}
<div class="strip">
  <div><span class="strip-k">核心基準 EPS，CY{asof[:4]}</span><span class="num strip-v" data-baseline="cy">{feps(cb["cy_eps"])}</span></div>
  <div><span class="strip-k">核心基準 EPS，未來四季</span><span class="num strip-v" data-baseline="ntm">{feps(cb["ntm_eps"])}</span></div>
  <div><span class="strip-k">Base EPS 相對未來四季基準</span>{signed(x["baseline_deviation_pct"], fpct(x["baseline_deviation_pct"]), cls="num strip-v")}</div>
  <div><span class="strip-k">機率加權目標價</span><span class="num strip-v">{fp(x["weighted_target"])}</span></div>
  <div><span class="strip-k">評等</span><span class="strip-v">{x["rating_zh"]} {x["rating_en"].capitalize()}</span></div>
  <p class="strip-note">核心基準以 TTM 營益率 {cb["ttm_opm_pct"]:.2f}%、稅率 {cb["effective_tax_rate_pct"]:.2f}%、6 個月 YoY 中位數 {cb["growth_applied_pct"]:.1f}% 外推（FinMind，{qs[-4]["quarter"]} 至 {qs[-1]["quarter"]}）{"；波動偏高：近 4 季營益率差距 " + format(cb["opm_spread_pp"], ".2f") + " 個百分點" if cb["high_volatility"] else ""}。Base 上漲空間 {fpct(base["upside_pct"])}{RATING_RULE}，評等{x["rating_zh"]}。</p>
</div>
<div class="split split--note"><div class="note-block"><h3>估值方法 {judg}</h3><p>{link_basis(a["valuation_method_basis"])}</p></div>
{figure(table(["年份", "PER 中位數", "最低", "最高", "週數"], per_year_rows, num_cols=(1, 2, 3, 4)),
        f'本益比年中位數，週資料，虧損週不計，FinMind TaiwanStockPER，{per_year_first} 至 {val["date"]}；{E(NOTES["per_years"])}')}</div>""")

# dim5
cat_rows = [[E(c["title"]), E(c["timing"]), E(c["direction"]), E(c["indicator"]), f'<small>{link_basis(c["basis"])}</small>'] for c in a["catalysts"]]
risk_rows = [[E(c["title"]), E(c["timing"]), E(c["direction"]), E(c["indicator"]), f'<small>{link_basis(c["basis"])}</small>'] for c in a["risks"]]
moat = "".join(f'<div class="moat"><h3>{E(mo["title"])}</h3><p>{E(mo["text"])}</p><p class="src">{link_basis(mo["basis"])}</p></div>' for mo in a["moat"])
dim5 = section(5, "催化劑與風險", f"""
<div class="moats">{moat}</div>
{figure(table(["催化劑", "時點", "方向", "觀察指標", "依據"], cat_rows, stack=True, nowrap=(2,)),
        f'催化劑（分析師判斷），指標資料集為 FinMind，觀察期 {asof} 至 2027-06', wide=True)}
{figure(table(["風險", "時點", "方向", "觀察指標", "依據"], risk_rows, stack=True, nowrap=(2,)),
        f'風險（分析師判斷），指標資料集為 FinMind，觀察期 {asof} 至 2027-06', wide=True)}""")

# dim6
st = dv.SETUP_STATUS_ZH


def rr_cell(key, status):
    v = x["rr_" + key]
    txt = f'<span class="num" data-rr="{key}">{frr(v)}</span> {tag(status)}'
    if status != "active":
        txt += f'<br><small>{st[status]}</small>'
    elif v is not None and v < 1.5:
        txt += "<br><small>不具交易吸引力</small>"
    return txt


ZONE_SRC = ("MA10、MA20 與法人成本區重疊" if x["zone_source"] == "overlap" else
            f'MA20 至 MA10 區間；法人成本區 {fp(cz["low"])} 至 {fp(cz["high"])} 與它不重疊')
k6 = series[-60:]
levels = [("t2", x["t2"], "T2 波段"), ("t1", x["t1"], "T1"), ("entry", x["entry"], "進場"), ("sl", x["hard_stop"], "停損")]
swing = table(["設定", "條件", "價位", "目標", "停損", "R:R"], stack=True, nowrap=(0,), rows=[
    ["拉回", f'進場區 {fp(x["zone_low"])} 至 {fp(x["zone_high"])}（{ZONE_SRC}），趨勢濾網{"通過" if x["trend_ok"] else "未通過"}',
     f'進場 <span class="num">{fp(x["entry"])}</span>', f'T1 <span class="num">{fp(x["t1"])}</span><br>T2 <span class="num">{fp(x["t2"])}</span>',
     f'<span class="num">{fp(x["hard_stop"])}</span>', rr_cell("pullback", x["pullback_status"])],
    ["突破", f'站上 60 日高點 {fp(x["trigger"])}，且量 &gt; {x["trigger_volume_lots"]:,} 張（20 日均量 1.5 倍）',
     f'觸發 <span class="num">{fp(x["trigger"])}</span>', f'T2 <span class="num">{fp(x["t2"])}</span>',
     f'<span class="num">{fp(x["breakout_stop"])}</span>', rr_cell("breakout", x["breakout_status"])],
])
def hold_row(name, v, note):
    pct = (v / x["close"] - 1) * 100
    return (f'<li class="lg"><span class="lg-n">{name}</span><span class="lg-v num">{fp(v)}</span>'
            f'{signed(pct, fpct(pct), cls="lg-d num")}<span class="lg-s"></span><span class="lg-note">{note}</span></li>')


hold = ('<ol class="ledger ledger--hold">'
        + "".join(hold_row(n, v, t) for n, v, t in sorted([
            ("Base 目標", base["target"], "12 個月基本情境"),
            ("合理買進價", x["fair_buy"], "Base 目標除以 1.15"),
            ("Bear 目標", bear["target"], "12 個月悲觀情境")], key=lambda r: -r[1]))
        + f'<li class="lg lg--rr"><span class="lg-n">持有 R:R</span><span class="lg-v">{rr_cell("hold", x["hold_status"])}</span>'
          f'<span class="lg-d"></span><span class="lg-s"></span><span class="lg-note">（Base 減收盤）÷（收盤減 Bear）</span></li></ol>')
tb_rows = [[E(t["condition"]), E(t["threshold"]), E(t["dataset"])] for t in a["thesis_breakers"]]
dim6 = section(6, "交易部位與風控", f"""
{figure(candle_svg(k6, "近 60 日 K 線與交易價位", levels=levels, height=520),
        f'K 線與進場、T1、T2、停損線，FinMind TaiwanStockPrice，{k6[0]["date"]} 至 {asof}。' + LEGEND_K + '；<i class="sw sw--ma5"></i>MA5<i class="sw sw--ma10"></i>MA10'
        '<i class="sw sw--ma20"></i>MA20<i class="sw sw--ma60"></i>MA60<i class="sw sw--entry"></i>進場<i class="sw sw--sl"></i>停損（虛線）</span>', wide=True)}
<div class="layer"><h3>波段層（數週）</h3>
{figure(swing, f'波段設定，依 FinMind TaiwanStockPrice 與法人成本區計算，{W20}', wide=True)}
<p class="small">{E(NOTES["swing"])}</p>
</div>
<div class="layer"><h3>持有層（12 個月）</h3>
<div class="split">{figure(hold, f'持有設定，Base 與 Bear 目標見估值章節，收盤為 FinMind TaiwanStockPrice {asof}')}
<p class="small">{E(NOTES["hold"])}</p></div>
</div>
<div class="layer"><h3>論點失效條件 {judg}</h3>
{figure(table(["條件", "門檻", "資料集"], tb_rows, stack=True), '論點失效條件，監測資料集為 FinMind，首個檢驗點 2027-01-10', wide=True)}
</div>""", band=True)

# footer
facts = "".join(f'<li>{E(f["text"])} <a href="{E(f["url"])}" rel="noopener">{E(f["source"])}，{E(f["date"])}</a></li>' for f in a["external_facts"])
gaps = "".join(f"<li>{E(g)}</li>" for g in d["gaps"]) or "<li>本次資料無缺口。</li>"
gen = a["generation"]
footer = f"""
<footer class="foot">
  <div class="container foot-in">
    <p class="foot-mark">{NAME} {CODE}</p>
    <div class="foot-cols">
      <div><h3>外部資料</h3><ul class="facts">{facts}</ul></div>
      <div><h3>資料缺口</h3><ul>{gaps}</ul>
        <h3>來源與版本</h3>
        <p>市場與財務數據：FinMind（{', '.join(sorted({v['dataset'] for v in d['sources'].values()}))}），資料日 {asof}，產生日 {d['generated']}。</p>
        <p>工具版本 <span class="num">{E(d['tool_version'])}</span>；生成模型 <span data-meta="model">{E(gen['model'])}</span>，推理強度 <span data-meta="effort">{E(gen['effort'])}</span>。</p>
        <p class="disc">本報告僅供研究參考，不構成任何投資建議。</p>
        <p><a href="../../index.html">回到報告目錄</a></p>
      </div>
    </div>
  </div>
</footer>"""

# ------------------------------------------------------------------ CSS

LIGHT = """
  --tw-up: oklch(50% 0.190 27); --tw-down: oklch(46% 0.120 152); --tw-flat: var(--color-muted);
  --ma5: var(--color-muted); --ma10: var(--color-ink-2); --ma20: var(--color-ink-2); --ma60: var(--color-muted);
  --chart-ground: var(--color-paper); --bar-old: oklch(66% 0.004 100); --bar-now: var(--color-ink-2);
  --band-out: var(--color-paper-2); --band-in: oklch(88% 0.005 100);"""

DARK = """
  color-scheme: dark;
  --color-paper: oklch(17% 0 0); --color-paper-2: oklch(21% 0 0); --color-paper-3: oklch(27% 0 0);
  --color-ink: oklch(96% 0 0); --color-ink-2: oklch(88% 0 0); --color-muted: oklch(74% 0 0);
  --color-rule: oklch(34% 0 0); --color-rule-2: oklch(28% 0 0);
  --color-accent: oklch(76% 0.095 188); --color-accent-ink: oklch(17% 0 0); --color-accent-soft: oklch(34% 0.05 190); --color-accent-soft-ink: oklch(92% 0.04 190);
  --color-focus: oklch(78% 0.095 188);
  --bar-old: oklch(44% 0 0); --bar-now: oklch(86% 0 0); --band-out: oklch(24% 0 0); --band-in: oklch(36% 0 0);
  --tw-up: oklch(70% 0.170 25); --tw-down: oklch(74% 0.140 152); --tw-flat: var(--color-muted);"""

# Hallmark scaffold for Ink, inlined so the build does not read the gitignored .hallmark folder.
# Font stacks add Noto Sans TC, since Epilogue and IBM Plex Mono carry no Chinese.
TOKENS = """:root {
  color-scheme: light;
  --space-3xs: 2px; --space-2xs: 4px; --space-xs: 8px; --space-sm: 12px; --space-md: 16px; --space-lg: 24px; --space-xl: 40px; --space-2xl: 64px; --space-3xl: 96px; --space-4xl: 144px;
  --text-xs: 0.8125rem; --text-sm: 0.875rem; --text-md: 1rem; --text-lg: 1.25rem; --text-xl: 1.5625rem; --text-2xl: 1.953rem; --text-3xl: 2.441rem;
  --text-display-s: clamp(2.25rem, 4vw + 0.5rem, 3.75rem); --text-display: clamp(2.75rem, 5vw + 1rem, 5.25rem);
  --text-section: clamp(2rem, 2.5vw + 1rem, 3.5rem); --text-title: clamp(1.25rem, 0.75vw + 0.875rem, 1.625rem); --text-lead: clamp(1.125rem, 0.35vw + 1rem, 1.375rem);
  --ease-out: cubic-bezier(0.16, 1, 0.3, 1); --ease-in: cubic-bezier(0.7, 0, 0.84, 0); --ease-in-out: cubic-bezier(0.65, 0, 0.35, 1);
  --dur-micro: 120ms; --dur-short: 220ms; --dur-long: 420ms;
  --container: 1440px; --gutter: 64px; --gap-columns: 32px; --section-gap-s: 120px; --section-gap: 144px; --section-gap-l: 176px;
  --z-base: 1; --z-raised: 10; --z-dropdown: 100; --z-sticky: 200; --z-sticky-nav: 300; --z-modal: 400; --z-toast: 500; --z-tooltip: 600;
  --color-paper: oklch(99.5% 0.003 100); --color-paper-2: oklch(97% 0.004 100); --color-paper-3: oklch(94% 0.006 100);
  --color-ink: oklch(16% 0 0); --color-ink-2: oklch(28% 0 0); --color-muted: oklch(44% 0 0);
  --color-rule: oklch(89% 0.004 100); --color-rule-2: oklch(93.5% 0.003 100);
  --color-accent: oklch(50% 0.095 188); --color-accent-ink: oklch(99.5% 0.003 100); --color-accent-soft: oklch(93% 0.05 190); --color-accent-soft-ink: oklch(27% 0.045 190);
  --color-focus: oklch(50% 0.095 188);
  --font-display: "Epilogue", "Noto Sans TC", ui-sans-serif, system-ui, sans-serif; --font-body: var(--font-display);
  --font-outlier: "IBM Plex Mono", "Noto Sans TC", ui-monospace, monospace;
  --radius-card: 12px; --radius-pill: 999px; --rule-hair: 1px;
  --shadow-card: 0 20px 40px oklch(20% 0 0 / 0.16);
  --tracking-display: -0.04em; --display-weight: 700;
}
"""

BASE = """*, *::before, *::after { box-sizing: border-box; }
html, body { overflow-x: clip; }
html { scrollbar-color: var(--color-muted) var(--color-paper); scroll-padding-top: var(--space-3xl); }
body { margin: 0; background: var(--color-paper); color: var(--color-ink); font-family: var(--font-body); font-size: var(--text-md); line-height: 1.55; -webkit-font-smoothing: antialiased; caret-color: var(--color-accent); }
::selection { background: var(--color-accent-soft); color: var(--color-accent-soft-ink); }
:focus-visible { outline: 2px solid var(--color-focus); outline-offset: 2px; }
a { color: inherit; text-decoration-thickness: 1px; text-underline-offset: 0.16em; }
h1, h2, h3 { margin: 0; font-family: var(--font-display); font-weight: var(--display-weight, 700); font-synthesis: none; letter-spacing: var(--tracking-display); line-height: 1.05; overflow-wrap: break-word; min-width: 0; text-wrap: balance; }
h1 { max-width: 20ch; font-size: var(--text-display); } h2 { max-width: 30ch; font-size: var(--text-section); } h3 { max-width: 40ch; font-size: var(--text-title); line-height: 1.2; }
p { margin: 0; text-wrap: pretty; }
p:not([class]) { max-width: 65ch; }
img, video { max-width: 100%; height: auto; display: block; }
svg { display: block; }
[hidden] { display: none !important; }
button, input, select, textarea { font: inherit; }
.container { width: 100%; max-width: var(--container); margin-inline: auto; padding-inline: var(--gutter); box-sizing: border-box; }
.num, .figure, td.num { font-variant-numeric: tabular-nums; }
@media (max-width: 60rem) { :root { --gutter: 24px; --section-gap-s: 80px; --section-gap: 96px; --section-gap-l: 120px; } }
@media (max-width: 40rem) { :root { --gutter: 16px; --section-gap-s: 56px; --section-gap: 72px; --section-gap-l: 96px; --gap-columns: 16px; } }
@media (prefers-reduced-motion: reduce) { *:not(.keep-motion), *:not(.keep-motion)::before, *:not(.keep-motion)::after { animation-duration: 0.01ms !important; animation-iteration-count: 1 !important; transition-duration: 0.01ms !important; scroll-behavior: auto !important; } }
"""

STAMP = """/* Hallmark · shape: stat-led · genre: editorial · theme: Ink (deal 3/3, seed 3293-equity-research-bf36·ce12e4cc·2026-12-13·r0) · job: decide (read the action, then the plan) · draw: skipped, sections fixed by the report contract
 * hero: split, the call on the left and the price ledger on the right · nav: hairline bar with the wordmark, six section links and the mode toggle · footer: ruled colophon on a paper step with sources and model · imagery: none, the data is the picture · signature: the price ledger, every decision price a ruled row priced against the close with a teal pill on the setups that are open · ink: paper; teal 188 clears the reserved red and green hues; dark block added for the contract
 * axes: light/grotesk-sans/chromatic-teal · posture: restrained · contrast: pass · fold: pass · v2.0.0 */
/* Hallmark · pre-emit critique: P4 H4 E4 S4 R4 V4 · weakest: S, a decision report is dense by contract; the hero keeps the call, the ledger and the KPI line */
/* Hallmark · finish-review: subagent · fix · 8 findings · 7 resolved, 1 partial (1: chart labels scaled to about 13px at 375 and a scroll cue added; charts still open on the latest window by design) · gap: the ledger now carries into dim6 as state pills and the hold ledger; teal kept for open setups only */
/* Hallmark · waive 22 · ink and greys at zero chroma · the 決策價位表 and every table are printed in plain black like a notice board, so teal and the Taiwan red and green are the only hues */
/* Hallmark · waive 44c · the first screen holds the call, the 決策價位表 (y 186 to 650 at 1440) and the KPI well (y 693 to 786 of 900); the lint ends the hero at the text block · a decision report keeps its levels beside the call */
/* Hallmark · waive 79 · the 決策價位表 and the KPI well fill the screen to y 786 of 900 at 1440 · the lint measures only the text block */
"""

CSS = STAMP + TOKENS + BASE + """
:root {""" + LIGHT + """
}
@media (prefers-color-scheme: dark) { :root:not([data-mode="light"]) {""" + DARK + """
} }
:root[data-mode="dark"] {""" + DARK + """
}
body { color: var(--color-ink-2); }
h1, h2, h3 { color: var(--color-ink); }
h2 { line-height: 1.02; }
.num { font-family: var(--font-outlier); font-weight: 400; font-variant-numeric: tabular-nums; }
a { color: var(--color-ink); font-weight: 600; text-underline-offset: 0.18em; transition: text-decoration-color var(--dur-micro) var(--ease-out); }
a:hover { text-decoration-color: var(--color-accent); }
.nav { position: sticky; top: 0; z-index: var(--z-sticky-nav); background: var(--color-paper); border-bottom: var(--rule-hair) solid var(--color-ink); }
.nav-in { display: flex; align-items: center; gap: var(--space-lg); min-height: 56px; }
.wordmark { font: 700 var(--text-lg)/1 var(--font-display); letter-spacing: var(--tracking-display); color: var(--color-ink); text-decoration: none; margin-right: auto; white-space: nowrap; }
.nav-links { display: flex; gap: var(--space-md); }
.nav-links a { font: 600 var(--text-sm)/1 var(--font-body); color: var(--color-ink-2); text-decoration: none; white-space: nowrap; }
.nav-links a:hover { text-decoration: underline; text-decoration-color: var(--color-accent); }
.btn { display: inline-flex; align-items: center; min-height: 48px; border: var(--rule-hair) solid var(--color-rule); border-radius: 10px; padding: 0 var(--space-lg); font: 600 var(--text-sm)/1 var(--font-body); color: var(--color-ink); background: var(--color-paper-2); text-decoration: none; white-space: nowrap; cursor: pointer; transition: background-color var(--dur-micro) var(--ease-out), color var(--dur-micro) var(--ease-out), border-color var(--dur-micro) var(--ease-out); }
.btn:hover { background: var(--color-paper-3); }
.btn:active { background: var(--color-rule); }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn--primary { background: var(--color-ink); border-color: var(--color-ink); color: var(--color-paper); }
.btn--primary:hover { background: var(--color-ink-2); }
.btn--primary:active { background: var(--color-ink); }
.btn--toggle { min-height: 40px; }
.tag { display: inline-flex; padding: var(--space-3xs) var(--space-sm); border-radius: var(--radius-pill); font: 600 var(--text-xs)/1.4 var(--font-body); background: var(--color-paper-3); color: var(--color-ink-2); white-space: nowrap; letter-spacing: 0; vertical-align: middle; }
.tag--in { background: var(--color-accent-soft); color: var(--color-accent-soft-ink); }
.tag--out { background: transparent; box-shadow: inset 0 0 0 var(--rule-hair) var(--color-rule); color: var(--color-muted); }
.tag--on { background: var(--color-ink); color: var(--color-paper); }
.tag--judg { margin-left: var(--space-xs); }
.hero { min-height: calc(100svh - 57px); display: flex; align-items: center; }
.hero-in { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: var(--space-lg) var(--gap-columns); padding-block: var(--space-xl) var(--space-lg); align-items: center; }
.h-co { display: block; font-size: var(--text-xl); line-height: 1.2; color: var(--color-ink-2); margin-bottom: var(--space-sm); }
.h-act { display: block; font-size: clamp(3.25rem, 6vw + 1rem, 6.5rem); line-height: 1.0; }
.cond { font: 400 var(--text-lead)/1.45 var(--font-body); color: var(--color-ink); max-width: 30ch; margin-top: var(--space-lg); }
.hero-act { margin-top: var(--space-lg); display: flex; flex-wrap: wrap; gap: var(--space-sm); }
.who { margin-top: var(--space-lg); color: var(--color-muted); font-size: var(--text-sm); }
.hero-fig { margin: 0; }
.ledger { list-style: none; margin: 0; padding: 0; border-top: var(--rule-hair) solid var(--color-ink); }
.lg { display: grid; grid-template-columns: minmax(0, 7.5em) minmax(0, 6em) minmax(0, 5.5em) minmax(0, 5em) minmax(0, 1fr); gap: var(--space-sm); align-items: baseline; padding: var(--space-xs) 0; border-bottom: var(--rule-hair) solid var(--color-rule); }
.lg-n { font-weight: 600; color: var(--color-ink); }
.lg-v { font: 700 var(--text-xl)/1.1 var(--font-display); letter-spacing: -0.02em; color: var(--color-ink); text-align: right; font-variant-numeric: tabular-nums; }
.lg-d { text-align: right; font-size: var(--text-sm); }
.lg-note { font-size: var(--text-sm); color: var(--color-muted); }
.lg--close { background: var(--color-paper-2); border-bottom-color: var(--color-ink); border-top: var(--rule-hair) solid var(--color-ink); margin-top: -1px; padding-inline: var(--space-xs); margin-inline: calc(-1 * var(--space-xs)); }
.lg--close .lg-v { font-size: var(--text-2xl); }
.lg--close .lg-d { color: var(--color-muted); }
.kpis { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); margin: var(--space-sm) 0 0; background: var(--color-paper-2); border: var(--rule-hair) solid var(--color-rule); border-radius: var(--radius-card); padding: var(--space-md) var(--space-lg); }
.kpis div { padding: 0 var(--space-sm); border-right: var(--rule-hair) solid var(--color-rule); }
.kpis div:first-child { padding-left: 0; }
.kpis div:last-child { border-right: 0; }
.kpis dt { font-size: var(--text-sm); color: var(--color-muted); }
.kpis dd { margin: var(--space-2xs) 0 0; font: 700 var(--text-2xl)/1.1 var(--font-display); letter-spacing: -0.02em; color: var(--color-ink); }
.kpis dd .num { font: 700 var(--text-xl)/1.1 var(--font-display); font-variant-numeric: tabular-nums; }
.dim { padding-block: var(--section-gap-s) 0; }
.dim--band { color: var(--color-ink-2); background: var(--color-paper-2); padding-block: var(--space-3xl); margin-top: var(--section-gap-s); --chart-ground: var(--color-paper-2); border-top: var(--rule-hair) solid var(--color-rule); }
.dim-head { border-top: var(--rule-hair) solid var(--color-ink); padding-top: var(--space-lg); margin-bottom: var(--space-xl); display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: var(--gap-columns); align-items: start; }
.verdict { font-size: var(--text-lead); line-height: 1.5; color: var(--color-ink); max-width: 46ch; }
figure { margin: 0 0 var(--space-xl); }
.fig-body { overflow-x: auto; scrollbar-width: thin; scrollbar-color: var(--color-muted) var(--color-paper-3); }
.ledger--hold { max-width: 46rem; }
.lg--rr .lg-v { font: 700 var(--text-xl)/1.1 var(--font-display); }
.lg--rr .lg-v .num { font: inherit; }
.lg--rr small { display: block; font: 400 var(--text-xs)/1.4 var(--font-body); color: var(--color-muted); letter-spacing: 0; }
.fig--scroll .chart { min-width: 680px; }
figcaption { font-size: var(--text-sm); color: var(--color-muted); margin-top: var(--space-xs); max-width: 90ch; }
.chart { width: 100%; height: auto; }
.chart .grid { stroke: var(--color-rule); stroke-width: 1; }
.chart .axis0 { stroke: var(--color-muted); stroke-width: 1; }
.chart .ax { fill: var(--color-muted); font: 400 13px var(--font-outlier); }
.chart .series { fill: none; stroke: var(--color-ink); stroke-width: 2; stroke-linejoin: round; }
.chart .ref { stroke: var(--color-muted); stroke-width: 1; stroke-dasharray: 4 4; }
.chart .ax--ref { fill: var(--color-ink); }
.chart .ref-t, .chart .note, .chart .lvl-t { fill: var(--color-ink); font: 600 15px var(--font-body); paint-order: stroke; stroke: var(--chart-ground); stroke-width: 4px; }
.chart .note { font: 600 16px var(--font-body); }
.chart .mark { fill: var(--chart-ground); stroke: var(--color-ink); stroke-width: 2.5; }
.chart .hit { fill: transparent; }
.chart [data-dir="up"] { fill: var(--tw-up); }
.chart [data-dir="down"] { fill: var(--tw-down); }
.chart [data-dir="flat"] { fill: var(--tw-flat); }
.chart .wick { stroke-width: 1.2; }
.chart .wick[data-w="up"] { stroke: var(--tw-up); }
.chart .wick[data-w="down"] { stroke: var(--tw-down); }
.chart .wick[data-w="flat"] { stroke: var(--tw-flat); }
.chart .vol { opacity: 0.5; }
.chart .ma { fill: none; stroke-width: 1.6; }
.chart .ma--ma5 { stroke: var(--ma5); stroke-dasharray: 2 3; } .chart .ma--ma10 { stroke: var(--ma10); stroke-dasharray: 8 4; } .chart .ma--ma20 { stroke: var(--ma20); stroke-width: 2.2; } .chart .ma--ma60 { stroke: var(--ma60); stroke-width: 2.8; }
.chart .lvl { stroke: var(--color-ink); stroke-width: 1.2; }
.chart .lvl--entry { stroke: var(--color-ink); stroke-width: 1.5; }
.chart .lvl--sl { stroke-dasharray: 7 4; stroke-width: 1.6; }
.chart .lvl--t2 { stroke-width: 1.5; }
.chart .lead { stroke: var(--color-ink); stroke-width: 1; }
.chart .bar { fill: var(--bar-old); }
.chart .bar--now { fill: var(--bar-now); }
.chart .band-outer { fill: var(--band-out); }
.chart .band-inner { fill: var(--band-in); stroke: var(--color-ink); stroke-width: 1; }
.chart .band-mid { stroke: var(--color-ink); stroke-width: 2; }
.chart .now-line { stroke: var(--color-ink); stroke-width: 2; }
.chart .flow:hover, .chart .body:hover, .chart .bar:hover { opacity: 0.75; }
.chart .tick { stroke: var(--color-muted); stroke-width: 1; }
.sw--entry { background: var(--color-ink); height: 2px; } .sw--sl { height: 0; border-top: 2px dashed var(--color-ink); }
.tbl--stack td:first-child { min-width: 9em; }
.legend { display: flex; flex-wrap: wrap; gap: var(--space-2xs) var(--space-sm); align-items: center; margin-top: var(--space-2xs); }
td.nw { white-space: nowrap; }
.flow-row--none { padding-block: var(--space-sm); border-top: var(--rule-hair) solid var(--color-rule); }
.sw { display: inline-block; width: 14px; height: 10px; margin-right: var(--space-2xs); vertical-align: middle; }
.sw--up { background: var(--tw-up); } .sw--down { background: var(--tw-down); }
.sw--ma5 { height: 0; border-top: 2px dotted var(--ma5); } .sw--ma10 { height: 0; border-top: 2px dashed var(--ma10); } .sw--ma20 { background: var(--ma20); height: 3px; } .sw--ma60 { background: var(--ma60); height: 4px; }
.num[data-dir="up"], .lg-d[data-dir="up"] { color: var(--tw-up); }
.num[data-dir="down"], .lg-d[data-dir="down"] { color: var(--tw-down); }
.cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-xl) var(--gap-columns); margin-bottom: var(--space-xl); }
.cols--wide { grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); }
.kv { margin: 0 0 var(--space-lg); }
.kv div { display: grid; grid-template-columns: 9em minmax(0, 1fr); gap: var(--space-sm); padding-block: var(--space-xs); border-top: var(--rule-hair) solid var(--color-rule); }
.kv div:first-child { border-top-color: var(--color-ink); }
.kv dt { color: var(--color-muted); font-size: var(--text-sm); }
.kv dd { margin: 0; }
.flow-row { margin-bottom: var(--space-sm); }
.flow-head { display: flex; justify-content: space-between; align-items: baseline; gap: var(--space-md); }
.flow-head h3 { font-size: var(--text-lg); }
.cum { font: 400 var(--text-sm)/1.2 var(--font-body); color: var(--color-muted); }
.tbl { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: var(--text-sm); }
thead th { font: 400 var(--text-sm)/1.3 var(--font-body); color: var(--color-muted); text-align: left; padding: var(--space-xs) var(--space-sm) var(--space-xs) 0; border-top: var(--rule-hair) solid var(--color-ink); border-bottom: var(--rule-hair) solid var(--color-rule); vertical-align: bottom; }
td { padding: var(--space-xs) var(--space-sm) var(--space-xs) 0; border-top: var(--rule-hair) solid var(--color-rule); vertical-align: top; }
th.num { text-align: right; white-space: nowrap; }
td.num { text-align: right; font-family: var(--font-outlier); font-variant-numeric: tabular-nums; white-space: nowrap; }
td small { font-size: var(--text-xs); color: var(--color-muted); line-height: 1.45; display: inline-block; min-width: 22ch; }
.tbl:not(.tbl--stack) td:first-child, .tbl:not(.tbl--stack) th:first-child { position: sticky; left: 0; background: var(--chart-ground); z-index: var(--z-base); }
.row--base td, .row--self td { background: var(--color-paper-2); }
.dim--band .row--base td, .dim--band .row--self td { background: var(--color-paper-3); color: var(--color-ink-2); }
.row--base td:first-child, .row--self td:first-child { box-shadow: inset 3px 0 0 var(--color-ink); padding-left: var(--space-sm); font-weight: 600; color: var(--color-ink); }
.dilution { background: var(--color-paper-2); border: var(--rule-hair) solid var(--color-rule); border-radius: var(--radius-card); padding: var(--space-md) var(--space-lg); }
.dilution h3, .note-block h3, .moat h3, .layer h3 { font-size: var(--text-title); margin-bottom: var(--space-xs); }
.src { font-size: var(--text-xs); color: var(--color-muted); margin-top: var(--space-xs); overflow-wrap: anywhere; }
.src a { font-weight: 600; }
.note-block { max-width: 75ch; margin-bottom: var(--space-xl); }
.note-block p + p { margin-top: var(--space-sm); }
.focus { color: var(--color-muted); font-size: var(--text-sm); }
abbr { text-decoration: none; }
.strip { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0; background: var(--color-paper-2); border: var(--rule-hair) solid var(--color-rule); border-radius: var(--radius-card); padding: var(--space-md) var(--space-lg); margin-bottom: var(--space-xl); }
.dim--band .strip { background: var(--color-paper); color: var(--color-ink-2); }
.strip > div { padding-inline: var(--space-sm); border-right: var(--rule-hair) solid var(--color-rule); }
.strip > div:first-child { padding-left: 0; }
.strip > div:nth-child(5) { border-right: 0; }
.strip-k { display: block; font-size: var(--text-sm); color: var(--color-muted); }
.strip-v { display: block; font: 700 var(--text-xl)/1.2 var(--font-display); letter-spacing: -0.02em; color: var(--color-ink); margin-top: var(--space-2xs); font-variant-numeric: tabular-nums; }
.strip-v[data-dir="up"] { color: var(--tw-up); } .strip-v[data-dir="down"] { color: var(--tw-down); }
.strip-note { grid-column: 1 / -1; font-size: var(--text-sm); color: var(--color-muted); margin-top: var(--space-sm); max-width: 90ch; }
.moats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--gap-columns); margin-bottom: var(--space-2xl); }
.moat { border-top: var(--rule-hair) solid var(--color-ink); padding-top: var(--space-sm); }
.layer { margin-top: var(--space-lg); }
.split { display: grid; grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); gap: var(--gap-columns); align-items: start; }
.split .small { margin: 0; padding-top: var(--space-sm); border-top: var(--rule-hair) solid var(--color-ink); }
.note-side { border-top: var(--rule-hair) solid var(--color-ink); padding-top: var(--space-sm); }
.note-side .side-k { font-size: var(--text-sm); color: var(--color-muted); }
.note-side .src { font-size: var(--text-sm); }
.split .note-block { margin-bottom: 0; }
.small { font-size: var(--text-sm); color: var(--color-muted); max-width: 75ch; margin: calc(-1 * var(--space-md)) 0 var(--space-xl); }
.foot { margin-top: 0; background: var(--color-paper-2); border-top: var(--rule-hair) solid var(--color-ink); padding-block: var(--space-2xl); --chart-ground: var(--color-paper-2); }
.foot-mark { font: 700 var(--text-display-s)/1.02 var(--font-display); letter-spacing: var(--tracking-display); color: var(--color-ink); margin-bottom: var(--space-xl); }
.foot-cols { display: grid; grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); gap: var(--gap-columns); }
.foot h3 { font-size: var(--text-lg); margin: var(--space-md) 0 var(--space-xs); }
.foot ul { margin: 0; padding-left: 1.1em; font-size: var(--text-sm); }
.foot li + li { margin-top: var(--space-xs); }
.foot p { font-size: var(--text-sm); margin-top: var(--space-xs); }
.disc { color: var(--color-ink); font-weight: 600; }
.tip { position: fixed; left: 0; top: 0; z-index: var(--z-tooltip); pointer-events: none; background: var(--color-ink); color: var(--color-paper); font: 400 var(--text-xs)/1.4 var(--font-outlier); padding: var(--space-2xs) var(--space-xs); border-radius: 6px; max-width: 320px; opacity: 0; transition: opacity var(--dur-micro) var(--ease-out); }
.tip.on { opacity: 1; }
@media (max-width: 60rem) {
  .hero-in, .dim-head, .cols, .cols--wide, .foot-cols, .moats, .split { grid-template-columns: minmax(0, 1fr); }
  .kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); row-gap: var(--space-md); }
  .kpis div:nth-child(3) { border-right: 0; }
  .kpis div:nth-child(4) { padding-left: 0; }
  .strip { grid-template-columns: repeat(2, minmax(0, 1fr)); row-gap: var(--space-md); }
  .strip > div { padding-left: 0; border-right: 0; }
  .nav-links { display: none; }
}
@media (max-width: 40rem) {
  .fig-body .chart { width: 600px; max-width: none; min-width: 0; }
  .fig--scroll .fig-body { border-bottom: var(--rule-hair) solid var(--color-rule); padding-bottom: var(--space-2xs); }
  .fig--scroll figcaption::before { content: "圖表向左捲動可看較早日期。"; display: block; color: var(--color-ink-2); }
  .chart:not(.chart--ruler) .ax { font-size: 22px; }
  .chart:not(.chart--ruler) .note, .chart .lvl-t, .chart .ref-t { font-size: 24px; }
  .fig--scroll .fig-body .chart { width: 720px; }
  .fig-body .chart--ruler { width: 100%; max-width: 100%; }
  .chart--ruler .ax { font-size: 17px; } .chart--ruler .note { font-size: 19px; }
  .lg { grid-template-columns: minmax(0, 1fr) auto auto; row-gap: 0; }
  .lg-n { grid-column: 1; } .lg-v { grid-column: 2; } .lg-d { grid-column: 3; min-width: 4.5em; }
  .lg-s { grid-column: 1; grid-row: 2; } .lg-note { grid-column: 2 / -1; grid-row: 2; text-align: right; }
  .tbl--stack td:first-child { min-width: 0; }
  .tbl--stack thead { display: none; }
  .tbl--stack table, .tbl--stack tbody, .tbl--stack tr { display: block; }
  .tbl--stack tr { border-top: var(--rule-hair) solid var(--color-ink); padding-block: var(--space-xs); }
  .tbl--stack td { display: grid; grid-template-columns: 6.5em minmax(0, 1fr); gap: var(--space-sm); border-top: 0; padding: var(--space-2xs) 0; text-align: left; white-space: normal; position: static; background: transparent; }
  .tbl--stack .cv { min-width: 0; }
  .tbl--stack td::before { content: attr(data-label); color: var(--color-muted); font: 400 var(--text-sm)/1.4 var(--font-body); }
  .tbl--stack td.num { font-family: var(--font-outlier); }
  .tbl--stack .row--base td:first-child, .tbl--stack .row--self td:first-child { box-shadow: none; padding-left: 0; }
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); padding: var(--space-md); }
  .kpis div { border-right: 0; padding-left: 0; }
  .kv div { grid-template-columns: minmax(0, 1fr); gap: var(--space-3xs); }
}
"""


JS = """
(function () {
  var root = document.documentElement, btn = document.getElementById("mode-toggle");
  function isDark() { return root.dataset.mode ? root.dataset.mode === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; }
  function sync() { btn.setAttribute("aria-pressed", isDark() ? "true" : "false"); btn.textContent = isDark() ? "淺色模式" : "深色模式"; }
  btn.addEventListener("click", function () { var next = isDark() ? "light" : "dark"; root.dataset.mode = next; try { localStorage.setItem("tw-report-mode", next); } catch (e) {} sync(); });
  sync();
  if (matchMedia("(max-width: 40rem)").matches) document.querySelectorAll(".fig-body").forEach(function (el) { if (el.querySelector("svg.chart:not(.chart--ruler)")) el.scrollLeft = el.scrollWidth; });
  var tip = document.createElement("div"); tip.className = "tip"; tip.setAttribute("role", "status"); document.body.appendChild(tip);
  document.addEventListener("pointerover", function (e) { var t = e.target.closest && e.target.closest("[data-tip]"); if (!t) { tip.classList.remove("on"); return; } tip.textContent = t.getAttribute("data-tip"); tip.classList.add("on"); });
  document.addEventListener("pointermove", function (e) {
    var h = e.target.closest && e.target.closest("[data-tips]");
    if (h) { var list = h.getAttribute("data-tips").split(";"), r = h.getBoundingClientRect(); var i = Math.round((e.clientX - r.left) / r.width * (list.length - 1)); tip.textContent = list[Math.max(0, Math.min(list.length - 1, i))]; tip.classList.add("on"); } var w = tip.offsetWidth; var left = Math.min(e.clientX + 14, innerWidth - w - 8); tip.style.transform = "translate(" + Math.max(8, left) + "px," + (e.clientY + 16) + "px)"; });
  document.addEventListener("pointerout", function (e) { if (!e.relatedTarget || !e.relatedTarget.closest || !e.relatedTarget.closest("[data-tip]")) tip.classList.remove("on"); });
})();
"""

nav_links = "".join(f'<a href="#dim{i}">{t}</a>' for i, t in enumerate(("價量", "籌碼", "營運", "估值", "催化與風險", "交易計畫"), 1))
page = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{NAME} {CODE} 投資決策報告：{E(x['action_zh'])}，{E(x['action_note'])}；Base 目標價 {fp(base['target'])}，評等{x['rating_zh']}，資料日 {asof}。">
<title>{NAME} {CODE} 投資決策報告，{asof}</title>
<script>try{{var md=localStorage.getItem("tw-report-mode");if(md==="dark"||md==="light")document.documentElement.dataset.mode=md;}}catch(e){{}}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Epilogue:wght@400;600;700&family=IBM+Plex+Mono:wght@400&family=Noto+Sans+TC:wght@400;600;700&display=swap" rel="stylesheet">
<style>
{CSS}
</style>
</head>
<body>
<nav class="nav" aria-label="章節"><div class="container nav-in">
  <a class="wordmark" href="#hero-h">{NAME} {CODE}</a>
  <div class="nav-links">{nav_links}</div>
  <button type="button" id="mode-toggle" class="btn btn--toggle" aria-pressed="false">深色模式</button>
</div></nav>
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
<script>{JS}</script>
</body>
</html>
"""


def abbr_caps(doc):
    """Wrap runs of capitals in body text in <abbr>, so tickers and ratios read as abbreviations."""
    head, body = doc.split("<body>", 1)
    parts = re.split(r"(<svg.*?</svg>|<script.*?</script>|<[^>]+>)", body, flags=re.S)
    out = []
    for s in parts:
        if s.startswith("<"):
            out.append(s)
        else:
            out.append(re.sub(r"(?<![A-Za-z&#])([A-Z]{2,}[0-9]*)(?![A-Za-z;])", r"<abbr>\1</abbr>", s))
    return head + "<body>" + "".join(out)


page = abbr_caps(page)
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page, encoding="utf-8")
print(f"wrote {OUT.relative_to(ROOT)} ({len(page):,} bytes) on {date.today()}")
