"""Generate the 3570 Otsuka Information Technology equity report.

Layout and charts only: every number comes from data_3570.json,
analysis_3570.json, or derive.derive(). Run from any directory.
"""

import html
import sys
from datetime import date
from pathlib import Path

WORK = Path(__file__).resolve().parent
ROOT = WORK.parents[2]
sys.path.insert(0, str(ROOT / ".agents/skills/tw-equity-report/scripts"))
import derive as dv  # noqa: E402

CODE = "3570"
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
    """Escape text and turn bare URLs into links."""
    out, i = [], 0
    s = str(text)
    import re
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
    import math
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
    W, PL, PR, PT = 1200, 8, 72, 16
    PH = height - 130
    VT, VH = PT + PH + 26, 70
    n = len(rows)
    first = series.index(rows[0])
    lo = min(r["low"] for r in rows)
    hi = max(r["high"] for r in rows)
    cap = hi * 1.04
    for lv in (levels or []):
        if lv[1] <= cap:
            lo, hi = min(lo, lv[1]), max(hi, lv[1])
    pad = (hi - lo) * 0.06
    lo, hi = lo - pad, hi + pad
    y = scale(lo, hi, PT + PH, PT)
    step = (W - PL - PR) / n
    xc = lambda i: PL + step * (i + 0.5)
    vmax = max(r["volume_lots"] for r in rows)
    vy = scale(0, vmax, VT + VH, VT)
    g = [f'<svg viewBox="0 0 {W} {height}" class="chart chart--k" role="img" aria-label="{E(label)}">']
    for t in nice_ticks(lo, hi):
        g.append(f'<line class="grid" x1="{PL}" x2="{W - PR}" y1="{y(t):.1f}" y2="{y(t):.1f}"/>'
                 f'<text class="ax" x="{W - PR + 8}" y="{y(t) + 4:.1f}">{fp(t)}</text>')
    g.append(f'<line class="grid" x1="{PL}" x2="{W - PR}" y1="{VT + VH}" y2="{VT + VH}"/>')
    g.append(f'<text class="ax" x="{W - PR + 8}" y="{VT + 10}">{vmax:,} 張</text>')
    prev_month = None
    for i, r in enumerate(rows):
        mth = r["date"][:7]
        if mth != prev_month and i > 0:
            g.append(f'<text class="ax" x="{xc(i):.1f}" y="{height - 6}" text-anchor="middle">{mth}</text>')
        prev_month = mth
    bw = max(2.0, step * 0.62)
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
    for key, v, name in (levels or []):
        off = v > hi
        yy = PT if off else y(v)
        label = f"{name} {fp(v)}（高於圖表上緣）" if off else f"{name} {fp(v)}"
        g.append(f'<line class="lvl lvl--{key}{" lvl--off" if off else ""}" data-line="{key}" data-value="{v}" x1="{PL}" x2="{W - PR}" '
                 f'y1="{yy:.1f}" y2="{yy:.1f}" data-tip="{E(name + " " + fp(v))}"/>'
                 f'<text class="lvl-t" x="{PL + 6 if off else W - PR - 6}" y="{yy + (16 if key == "sl" or off else -6):.1f}" text-anchor="{"start" if off else "end"}">{E(label)}</text>')
    g.append("</svg>")
    return "".join(g)


def line_svg(pts, label, refs=(), height=320, fmt=fp, accent_last=True, notes=(), W=1200, ref_x=None, ticks=True, PR=72):
    """Single accent series with labelled horizontal references."""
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
                     f'<text class="ax" x="{W - PR + 8}" y="{y(t) + 4:.1f}">{fmt(t)}</text>')
    for name, v in refs:
        g.append(f'<line class="ref" x1="{PL}" x2="{W - PR}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>')
        if ref_x is None:
            g.append(f'<text class="ax ax--ref" x="{W - PR + 8}" y="{y(v) + 4:.1f}">{E(name)}</text>')
        else:
            g.append(f'<text class="ref-t" x="{PL + (W - PL - PR) * ref_x:.1f}" y="{y(v) - 7:.1f}">{E(name)}</text>')
    if n <= 40:
        for i in range(0, n, 5):
            g.append(f'<text class="ax" x="{xs(i):.1f}" y="{height - 8}" text-anchor="{"start" if i == 0 else "middle"}">{pts[i][0][5:]}</text>')
    prev = None
    for i, (dt, _) in enumerate(pts):
        if n <= 40:
            break
        key = dt[:4] if n > 150 else dt[:7]
        if key != prev and i > 0:
            g.append(f'<text class="ax" x="{xs(i):.1f}" y="{height - 8}" text-anchor="middle">{key}</text>')
        prev = key
    path = " ".join(f"{xs(i):.1f},{y(v):.1f}" for i, (_, v) in enumerate(pts) if v is not None)
    g.append(f'<polyline class="series" points="{path}"/>')
    tips = ";".join(f"{dt} {fmt(v)}" if v is not None else f"{dt} 無資料" for dt, v in pts)
    g.append(f'<rect class="hit" x="{PL}" y="{PT}" width="{W - PL - PR}" height="{height - PB - PT}" '
             f'data-tips="{E(tips)}" data-tip="{E(pts[-1][0] + " " + fmt(pts[-1][1]))}"/>')
    for i, text in notes:
        dt, v = pts[i]
        g.append(f'<circle class="mark" cx="{xs(i):.1f}" cy="{y(v):.1f}" r="5"/>'
                 f'<text class="note" x="{xs(i) - 10:.1f}" y="{y(v) + 5:.1f}" text-anchor="end">{E(text)}</text>')
    if accent_last:
        dt, v = pts[-1]
        g.append(f'<circle class="mark" cx="{xs(n - 1):.1f}" cy="{y(v):.1f}" r="5"/>')
    g.append("</svg>")
    return "".join(g)


def flow_svg(key, name):
    rows = inst["daily"]
    W, H, PL, PR = 1200, 150, 8, 96
    vals = [r[key] for r in rows]
    mx = max(1, max(abs(v) for v in vals))
    y = scale(-mx, mx, H - 14, 14)
    step = (W - PL - PR) / len(rows)
    bw = step * 0.6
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
                 f'<text class="ax" x="{W - PR + 8}" y="{y(t) + 4:.1f}">{t / 1e8:.1f} 億</text>')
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


def band_svg(metric):
    b = val[metric]
    pts = [(p["date"], p["v"]) for p in b["series"]]
    refs = [(f"P{k} {fmult(b['p' + str(k)])}", b["p" + str(k)]) for k in (10, 25, 50, 75, 90)]
    return line_svg(pts, f"{metric} 五年區間", refs=refs, height=440, fmt=fmult, W=640, ticks=False, PR=118)


# ------------------------------------------------------------------ figures and tables

def figure(body, caption, wide=False):
    cls = ' class="fig--scroll"' if wide else ""
    return f'<figure{cls}><div class="fig-body">{body}</div><figcaption>{caption}</figcaption></figure>'


def table(head, rows=(), num_cols=(), stack=False, nowrap=()):
    th = "".join(f'<th{" class=\"num\"" if i in num_cols else ""}>{h}</th>' for i, h in enumerate(head))
    trs = []
    for r in rows:
        cells = r[0] if isinstance(r, tuple) else r
        cls = f' class="{r[1]}"' if isinstance(r, tuple) else ""
        tds = []
        for i, c in enumerate(cells):
            cl = " ".join(k for k, on in (("num", i in num_cols), ("nw", i in nowrap)) if on)
            lab = f' data-label="{E(head[i])}"' if stack else ""
            body = f'<span class="cv">{c}</span>' if stack else c
            tds.append(f'<td{f" class={chr(34)}{cl}{chr(34)}" if cl else ""}{lab}>{body}</td>')
        trs.append(f"<tr{cls}>" + "".join(tds) + "</tr>")
    return f'<div class="tbl{" tbl--stack" if stack else ""}"><table><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table></div>'


def kv(items):
    return '<dl class="kv">' + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in items) + "</dl>"


# ------------------------------------------------------------------ sections

asof = d["asof"]
W20 = f'{m["w20_start"]} 至 {asof}'
base, bull, bear = (next(s for s in x["scenarios"] if s["name"] == n) for n in ("Base", "Bull", "Bear"))
qs = fin["quarters"]
cb = fin["core_baseline"]
judg = '<span class="tag">分析師判斷</span>'


def section(i, title, body):
    return (f'<section id="dim{i}" class="dim container"><header class="dim-head">'
            f'<h2>{E(title)}</h2><p class="verdict">{E(a["verdicts"]["dim" + str(i)])}</p></header>{body}</section>')


# hero
hero_pts = [(r["date"], r["close"]) for r in series]
i_max = max(range(len(series)), key=lambda i: series[i]["close"])
i_hi = max(range(len(series)), key=lambda i: series[i]["high"])
hero_chart = line_svg(
    hero_pts, "近 120 個交易日收盤價",
    refs=[(f"Base 目標 {fp(base['target'])}", base["target"]), (f"合理買進價 {fp(x['fair_buy'])}", x["fair_buy"])],
    height=560, W=720, ref_x=0.36,
    notes=[(i_max, f'{series[i_max]["date"][5:]} 收 {fp(series[i_max]["close"])}')])

kpis = [
    ("收盤", f'<span class="num" data-kpi="close">{fp(x["close"])}</span>'),
    ("評等", f'<span data-kpi="rating">{x["rating_zh"]}</span>'),
    ("Base 目標", f'<span class="num" data-kpi="target">{fp(base["target"])}</span>'),
    ("Base 上漲空間", f'<span class="num" data-kpi="upside" data-dir="{dv.sign_dir(base["upside_pct"])}">{fpct(base["upside_pct"])}</span>'),
    ("拉回 R:R", f'<span class="num" data-kpi="rr">{frr(x["rr_pullback"])}</span>'),
    ("資料日", f'<span class="num" data-kpi="asof">{asof}</span>'),
]
hero = f"""
<section class="hero container" aria-labelledby="hero-h">
  <div class="hero-text">
    <h1 id="hero-h"><span class="h-co">{E(a['name_zh'])} {CODE}</span><span class="h-act" data-kpi="action">{x['action_zh']}</span></h1>
    <p class="cond">{E(x['action_note'])}</p>
    <p class="hero-act"><a class="btn btn--primary" href="#dim6">看交易計畫</a></p>
    <p class="who">{E(a['name_en'])}，{MARKET_ZH[a['market']]}，{E(a['industry'])}，資料日 {asof}</p>
  </div>
  <figure class="hero-fig sheet">
    <div class="fig-body">{hero_chart}</div>
    <figcaption>收盤價，FinMind TaiwanStockPrice，{series[0]['date']} 至 {asof}；{series[i_hi]['date']} 盤中最高 {fp(series[i_hi]['high'])}、收 {fp(series[i_hi]['close'])}；參考線為 Base 目標與合理買進價（分析師判斷）</figcaption>
  </figure>
  <dl class="kpis">{''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k, v in kpis)}</dl>
</section>"""

# dim1
k_rows = series[-80:]
fs = m["float_settling"]
dim1 = section(1, "價量與均線", f"""
{figure(candle_svg(k_rows, "近 80 日 K 線與均線"),
        f'K 線、MA5／10／20／60 與成交量，FinMind TaiwanStockPrice，{k_rows[0]["date"]} 至 {asof}。'
        f'<span class="legend"><i class="sw sw--up"></i>收紅（收 &gt; 開）<i class="sw sw--down"></i>收綠（收 &lt; 開）'
        f'，開收相同時依前一日收盤判斷；<i class="sw sw--ma5"></i>MA5<i class="sw sw--ma10"></i>MA10'
        f'<i class="sw sw--ma20"></i>MA20<i class="sw sw--ma60"></i>MA60</span>', wide=True)}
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
    ("爆量日", "、".join(dt[5:] for dt in m["spike_days"]) + f'（量 &gt; 均量 1.5 倍）'),
    ("量縮日", f'{len(m["dryup_days"])} 天：' + "、".join(dt[5:] for dt in m["dryup_days"])),
    ("浮額沉澱", f'{"成立" if fs["signal"] else "不成立"}：融資 W20 變動 {signed(fs["margin_change"], lots(fs["margin_change"]))}，量縮 {fs["dryup_count"]} 天'),
])}
</div>""")

# dim2
fh, mg = d["foreign_holding"], d["margin"]
cz = inst["cost_zone"]
cum = inst["cum"]
dim2 = section(2, "籌碼結構", f"""
{figure(''.join((f'<div class="flow-row"><div class="flow-head"><h3>{n}</h3><p class="cum">20 日累計 {signed(cum[k], lots(cum[k]))}</p></div>{flow_svg(k, n)}</div>'
                 if any(r[k] for r in inst["daily"]) else
                 f'<div class="flow-row flow-row--none"><div class="flow-head"><h3>{n}</h3><p class="cum">{n} 20 日零交易</p></div></div>')
                for k, n in (("foreign", "外資"), ("trust", "投信"), ("dealer", "自營商"))),
        f'三大法人每日買賣超（張），FinMind TaiwanStockInstitutionalInvestorsBuySell，{W20}；紅為買超、綠為賣超', wide=True)}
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
    q_rows.append([q["quarter"][:7], yi(q["revenue"]), f'{q["gross_margin_pct"]:.2f}%', f'{q["operating_margin_pct"]:.2f}%',
                   f'{q["eps"]:.2f}', f'{q["dsi_days"]:.1f}', yi(fin["ocf_quarterly"].get(q["quarter"], 0)) if q["quarter"] in fin["ocf_quarterly"] else "無資料"])
m_rows = [[r["period"], yi(r["revenue"], 3), signed(r["mom_pct"], fpct(r["mom_pct"])), signed(r["yoy_pct"], fpct(r["yoy_pct"]))]
          for r in reversed(rev["last12"])]
cc = fin["cash_conversion"]
dim3 = section(3, "營運與財務", f"""
{figure(revenue_svg(), f'月營收（億元），近 12 個月以深色標示，FinMind TaiwanStockMonthRevenue，{rev["series24"][0]["period"]} 至 {rev["latest_period"]}', wide=True)}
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
<div class="dilution" data-dilution><h3>可轉債與現增</h3><p>可轉債：{"有" if dil["has_cb"] else "無"}；現金增資：{"有" if dil["has_spo"] else "無"}。{E(dil["summary"])}</p><p class="src">{link_basis(dil["basis"])}</p></div>
</div>
</div>
{figure(table(["季度", "營收（億元）", "毛利率", "營益率", "EPS", "DSI（天）", "營業現金流（億元）"], q_rows, num_cols=(1, 2, 3, 4, 5, 6)),
        f'近 8 季損益、存貨天數與營業現金流，FinMind TaiwanStockFinancialStatements、TaiwanStockBalanceSheet、TaiwanStockCashFlowsStatement，{qs[0]["quarter"]} 至 {qs[-1]["quarter"]}', wide=True)}
<div class="note-block"><h3>獲利品質 {judg}</h3><p class="focus">{E(eq["focus"])}</p><p>{E(eq["text"])}</p><p class="src">{link_basis(eq["basis"])}</p></div>""")

# dim4
peer_rows = []
for r in d["peers"]["rows"]:
    nm = "大塚（本股）" if r["code"] == CODE else E(PEER_NAMES.get(r["code"], r["code"]))
    reason = "" if r["code"] == CODE else E(next(p["reason"] for p in a["peers"] if p["code"] == r["code"]))
    peer_rows.append(([f'{r["code"]} {nm}', fmult(r["PER"]), fmult(r["PBR"]), f'{r["dividend_yield"]:.2f}%', reason],
                      "row--self" if r["code"] == CODE else ""))
med = d["peers"]["median"]
peer_rows.append(["同業中位數", fmult(med["PER"]), fmult(med["PBR"]), f'{med["dividend_yield"]:.2f}%', ""])
sc_rows = []
for s in x["scenarios"]:
    im = s["implied"]
    sc_rows.append(([f'{s["name"]} {s["label"]}', f'{s["eps"]:.2f}', fmult(s["multiple"]),
                     f'<strong class="num">{fp(s["target"])}</strong>', signed(s["upside_pct"], fpct(s["upside_pct"])),
                     f'<span class="num" data-implied="{s["name"]}">{fmult(im["value"])}</span><br><small>{POS_ZH[im["position"]]}</small>',
                     f'{s["probability"]}%', f'<small>{E(s["assumptions"])}</small>'],
                    "row--base" if s["name"] == "Base" else ""))
dim4 = section(4, "估值與目標價", f"""
<div class="cols">
{figure(band_svg("PER"), f'本益比五年區間，現值 {fmult(val["PER"]["current"])} 位於第 {val["PER"]["current_percentile"]:.1f} 百分位，FinMind TaiwanStockPER，{val["start"]} 至 {val["date"]}')}
{figure(band_svg("PBR"), f'股價淨值比五年區間，現值 {fmult(val["PBR"]["current"])} 位於第 {val["PBR"]["current_percentile"]:.1f} 百分位，FinMind TaiwanStockPER，{val["start"]} 至 {val["date"]}')}
</div>
{figure(table(["公司", "PER", "PBR", "殖利率", "為何是直接競爭者（分析師判斷）"], peer_rows, num_cols=(1, 2, 3), stack=True, nowrap=(0,)),
        f'同業估值矩陣，FinMind TaiwanStockPER，{asof}。實威是唯一直接競爭者；邁達特與精誠只是商業模式代理，同業中位數 PER 被它們拉高，不作估值錨', wide=True)}
{figure(table(["情境", "EPS", "PER", "目標價", "上漲空間", "隱含 PBR", "機率", "假設（分析師判斷）"], sc_rows, num_cols=(1, 2, 3, 4, 5, 6), stack=True),
        f'12 個月三情境，EPS 以 FinMind TaiwanStockFinancialStatements（{qs[0]["quarter"]} 至 {qs[-1]["quarter"]}）為底，倍數錨定 FinMind TaiwanStockPER 五年區間，{val["start"]} 至 {val["date"]}；情境與機率為分析師判斷', wide=True)}
<div class="strip">
  <div><span class="strip-k">核心基準 EPS，CY{asof[:4]}</span><span class="num strip-v" data-baseline="cy">{feps(cb["cy_eps"])}</span></div>
  <div><span class="strip-k">核心基準 EPS，未來四季</span><span class="num strip-v" data-baseline="ntm">{feps(cb["ntm_eps"])}</span></div>
  <div><span class="strip-k">Base EPS 相對未來四季基準</span>{signed(x["baseline_deviation_pct"], fpct(x["baseline_deviation_pct"]), cls="num strip-v")}</div>
  <div><span class="strip-k">機率加權目標價</span><span class="num strip-v">{fp(x["weighted_target"])}</span></div>
  <div><span class="strip-k">評等</span><span class="strip-v">{x["rating_zh"]} {x["rating_en"].capitalize()}</span></div>
  <p class="strip-note">核心基準以 TTM 營益率 {cb["ttm_opm_pct"]:.2f}%、稅率 {cb["effective_tax_rate_pct"]:.2f}%、6 個月 YoY 中位數 {cb["growth_applied_pct"]:.1f}% 外推（FinMind，{qs[-4]["quarter"]} 至 {qs[-1]["quarter"]}）{"；波動偏高" if cb["high_volatility"] else ""}。Base 上漲空間 {fpct(base["upside_pct"])} 介於 -5% 與 +15% 之間，評等{x["rating_zh"]}。</p>
</div>
<div class="note-block"><h3>估值方法 {judg}</h3><p>{link_basis(a["valuation_method_basis"])}</p></div>""")

# dim5
cat_rows = [[E(c["title"]), E(c["timing"]), E(c["direction"]), E(c["indicator"]), f'<small>{link_basis(c["basis"])}</small>'] for c in a["catalysts"]]
risk_rows = [[E(c["title"]), E(c["timing"]), E(c["direction"]), E(c["indicator"]), f'<small>{link_basis(c["basis"])}</small>'] for c in a["risks"]]
moat = "".join(f'<div class="moat"><h3>{E(mo["title"])}</h3><p>{E(mo["text"])}</p><p class="src">{link_basis(mo["basis"])}</p></div>' for mo in a["moat"])
dim5 = section(5, "催化劑與風險", f"""
<div class="moats">{moat}</div>
{figure(table(["催化劑", "時點", "方向", "觀察指標", "依據"], cat_rows, stack=True, nowrap=(2,)),
        f'催化劑（分析師判斷），指標資料集為 FinMind，觀察期 {asof} 至 2027-03', wide=True)}
{figure(table(["風險", "時點", "方向", "觀察指標", "依據"], risk_rows, stack=True, nowrap=(2,)),
        f'風險（分析師判斷），指標資料集為 FinMind，觀察期 {asof} 至 2027-06', wide=True)}""")

# dim6
st = dv.SETUP_STATUS_ZH


def rr_cell(key, status):
    v = x["rr_" + key]
    txt = f'<span class="num" data-rr="{key}">{frr(v)}</span>'
    if status != "active":
        txt += f'<br><small>{st[status]}</small>'
    elif v is not None and v < 1.5:
        txt += "<br><small>不具交易吸引力</small>"
    return txt


k6 = series[-60:]
levels = [("t2", x["t2"], "T2 波段"), ("t1", x["t1"], "T1"), ("entry", x["entry"], "進場"), ("sl", x["hard_stop"], "停損")]
swing = table(["設定", "條件", "價位", "目標", "停損", "R:R"], stack=True, nowrap=(0,), rows=[
    ["拉回", f'進場區 {fp(x["zone_low"])} 至 {fp(x["zone_high"])}（MA10、MA20 與法人成本區重疊），趨勢濾網{"通過" if x["trend_ok"] else "未通過"}',
     f'進場 <span class="num">{fp(x["entry"])}</span>', f'T1 <span class="num">{fp(x["t1"])}</span><br>T2 <span class="num">{fp(x["t2"])}</span>',
     f'<span class="num">{fp(x["hard_stop"])}</span>', rr_cell("pullback", x["pullback_status"])],
    ["突破", f'站上 60 日高點 {fp(x["trigger"])}，且量 &gt; {x["trigger_volume_lots"]:,} 張（20 日均量 1.5 倍）',
     f'觸發 <span class="num">{fp(x["trigger"])}</span>', f'T2 <span class="num">{fp(x["t2"])}</span>',
     f'<span class="num">{fp(x["breakout_stop"])}</span>', rr_cell("breakout", x["breakout_status"])],
])
hold = table(["合理買進價", "Base 目標", "Bear 目標", "持有 R:R"], [[
    f'<span class="num">{fp(x["fair_buy"])}</span>', f'<span class="num">{fp(base["target"])}</span>',
    f'<span class="num">{fp(bear["target"])}</span>', rr_cell("hold", x["hold_status"])]], num_cols=(0, 1, 2, 3), stack=True)
tb_rows = [[E(t["condition"]), E(t["threshold"]), E(t["dataset"])] for t in a["thesis_breakers"]]
dim6 = section(6, "交易部位與風控", f"""
{figure(candle_svg(k6, "近 60 日 K 線與交易價位", levels=levels, height=520),
        f'K 線與 Entry、T1、T2、停損線，FinMind TaiwanStockPrice，{k6[0]["date"]} 至 {asof}。'
        f'<span class="legend"><i class="sw sw--up"></i>收紅（收 &gt; 開）<i class="sw sw--down"></i>收綠（收 &lt; 開），開收相同時依前一日收盤判斷</span>', wide=True)}
<div class="layer"><h3>波段層（數週）</h3>
{figure(swing, f'波段設定，依 FinMind TaiwanStockPrice 與法人成本區計算，{W20}', wide=True)}
<p class="small">拉回 R:R 偏高是因為進場區只有 {fp(x["zone_low"])} 至 {fp(x["zone_high"])}、停損 {fp(x["hard_stop"])} 貼近進場價；收盤 {fp(x["close"])} 仍在進場區之上，必須先回檔才成立。評等中立，所以波段設定只供參考。</p>
</div>
<div class="layer"><h3>持有層（12 個月）</h3>
{figure(hold, f'持有設定，Base 與 Bear 目標見估值章節，收盤為 FinMind TaiwanStockPrice {asof}', wide=True)}
</div>
<div class="layer"><h3>論點失效條件 {judg}</h3>
{figure(table(["條件", "門檻", "資料集"], tb_rows, stack=True), f'論點失效條件，監測資料集為 FinMind，首個檢驗點 2026-12-10', wide=True)}
</div>""")

# footer
facts = "".join(f'<li>{E(f["text"])} <a href="{E(f["url"])}" rel="noopener">{E(f["source"])}，{E(f["date"])}</a></li>' for f in a["external_facts"])
gaps = "".join(f"<li>{E(g)}</li>" for g in d["gaps"]) or "<li>本次資料無缺口。</li>"
gen = a["generation"]
footer = f"""
<footer class="foot">
  <div class="container foot-in">
    <p class="foot-mark">大塚 {CODE}</p>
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
  --color-accent: oklch(46% 0.110 75); --color-accent-2: oklch(39% 0.100 75); --color-accent-3: oklch(62% 0.090 75); --color-accent-ink: oklch(97% 0.006 245); --color-focus: oklch(42% 0.120 75);
  --tw-up: oklch(50% 0.190 27); --tw-down: oklch(47% 0.130 150); --tw-flat: var(--color-muted);
  --ma5: var(--color-accent); --ma10: var(--color-accent-3); --ma20: var(--color-ink); --ma60: oklch(52% 0.016 245);"""
DARK = """
  color-scheme: dark;
  --color-paper: oklch(21% 0.016 245); --color-paper-2: oklch(24% 0.016 245); --color-paper-3: oklch(28% 0.016 245);
  --color-ink: oklch(94% 0.008 245); --color-ink-2: oklch(87% 0.010 245); --color-muted: oklch(74% 0.012 245);
  --color-rule: oklch(35% 0.014 240); --color-rule-2: oklch(72% 0.014 240);
  --color-sheet: oklch(25.5% 0.016 245);
  --color-accent: oklch(78% 0.120 80); --color-accent-2: oklch(84% 0.100 80); --color-accent-3: oklch(64% 0.090 80); --color-accent-ink: oklch(18% 0.016 245); --color-focus: oklch(80% 0.120 80);
  --tw-up: oklch(70% 0.170 25); --tw-down: oklch(73% 0.140 150); --tw-flat: var(--color-muted);
  --ma60: oklch(62% 0.014 245);"""

# Hallmark scaffold for Almanac, inlined so the build does not read the gitignored .hallmark folder.
# The theme's magenta accent and focus line is left out: LIGHT and DARK set them off the reserved hues.
TOKENS = ''':root {
  color-scheme: light;
  --space-3xs: 2px; --space-2xs: 4px; --space-xs: 8px; --space-sm: 12px; --space-md: 16px; --space-lg: 24px; --space-xl: 40px; --space-2xl: 64px; --space-3xl: 96px; --space-4xl: 144px;
  --text-xs: 0.8125rem; --text-sm: 0.875rem; --text-md: 1rem; --text-lg: 1.25rem; --text-xl: 1.5625rem; --text-2xl: 1.953rem; --text-3xl: 2.441rem;
  --text-display-s: clamp(2.25rem, 4vw + 0.5rem, 3.75rem); --text-display: clamp(2.75rem, 5vw + 1rem, 5.25rem);
  --text-section: clamp(2rem, 2.5vw + 1rem, 3.5rem); --text-title: clamp(1.25rem, 0.75vw + 0.875rem, 1.625rem); --text-lead: clamp(1.125rem, 0.35vw + 1rem, 1.375rem);
  --ease-out: cubic-bezier(0.16, 1, 0.3, 1); --ease-in: cubic-bezier(0.7, 0, 0.84, 0); --ease-in-out: cubic-bezier(0.65, 0, 0.35, 1);
  --dur-micro: 120ms; --dur-short: 220ms; --dur-long: 420ms;
  --color-error: oklch(52% 0.19 27); --color-success: oklch(50% 0.12 150);
  --container: 1440px; --gutter: 64px; --gap-columns: 32px; --section-gap-s: 120px; --section-gap: 144px; --section-gap-l: 176px;
  --z-base: 1; --z-raised: 10; --z-dropdown: 100; --z-sticky: 200; --z-sticky-nav: 300; --z-modal: 400; --z-toast: 500; --z-tooltip: 600;
  --color-paper: oklch(84% 0.012 245); --color-paper-2: oklch(81% 0.012 245); --color-paper-3: oklch(77% 0.012 245);
  --color-ink: oklch(16% 0.020 245); --color-ink-2: oklch(24% 0.018 245); --color-muted: oklch(38% 0.016 245);
  --color-rule: oklch(73% 0.013 240); --color-rule-2: oklch(32% 0.018 240);
  --color-sheet: oklch(93.5% 0.008 245);
  --font-display: "Hanken Grotesk", ui-sans-serif, system-ui, sans-serif;
  --font-body: "Newsreader", ui-serif, Georgia, serif;
  --font-outlier: "IBM Plex Mono", ui-monospace, monospace;
  --radius-card: 0; --radius-pill: 2px; --rule-hair: 1px; --rule-bar: 2px; --shadow-card: none;
  --tracking-display: -0.02em; --display-weight: 600;
}
'''

BASE = '''*, *::before, *::after { box-sizing: border-box; }
html, body { overflow-x: clip; }
html { scrollbar-color: var(--color-muted) var(--color-paper); scroll-padding-top: var(--space-3xl); }
body { margin: 0; background: var(--color-paper); color: var(--color-ink); font-family: var(--font-body); font-size: var(--text-md); line-height: 1.55; -webkit-font-smoothing: antialiased; caret-color: var(--color-accent); }
::selection { background: color-mix(in oklab, var(--color-accent) 22%, transparent); color: var(--color-ink); }
:focus-visible { outline: 2px solid var(--color-focus); outline-offset: 2px; }
a { color: inherit; text-decoration-thickness: 1px; text-underline-offset: 0.16em; }
h1, h2, h3 { margin: 0; font-family: var(--font-display); font-weight: var(--display-weight, 700); font-synthesis: none; letter-spacing: var(--tracking-display); line-height: 1.05; overflow-wrap: break-word; min-width: 0; text-wrap: balance; }
h1 { max-width: 20ch; font-size: var(--text-display); } h2 { max-width: 30ch; font-size: var(--text-section); } h3 { max-width: 40ch; font-size: var(--text-title); line-height: 1.2; }
.lead { font-size: var(--text-lead); line-height: 1.45; max-width: 52ch; }
p { margin: 0; text-wrap: pretty; }
p:not([class]) { max-width: 65ch; }
img, video { max-width: 100%; height: auto; display: block; }
svg { display: block; }
[hidden] { display: none !important; }
button, input, select, textarea { font: inherit; }
.container { width: 100%; max-width: var(--container); margin-inline: auto; padding-inline: var(--gutter); box-sizing: border-box; }
.num, .figure, td.num { font-variant-numeric: tabular-nums; }
.visually-hidden { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
[data-slot] { position: relative; overflow: hidden; background: linear-gradient(160deg, var(--color-paper-2, var(--color-paper)), var(--color-paper-3, var(--color-paper))); }
[data-slot] > img { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; z-index: 1; }
[data-slot]:has(> img) > :not(img):not([data-keep]) { display: none !important; }
@media (max-width: 60rem) { :root { --gutter: 24px; --section-gap-s: 80px; --section-gap: 96px; --section-gap-l: 120px; } }
@media (max-width: 40rem) { :root { --gutter: 16px; --section-gap-s: 56px; --section-gap: 72px; --section-gap-l: 96px; --gap-columns: 16px; } }
@media (prefers-reduced-motion: reduce) { *:not(.keep-motion), *:not(.keep-motion)::before, *:not(.keep-motion)::after { animation-duration: 0.01ms !important; animation-iteration-count: 1 !important; transition-duration: 0.01ms !important; scroll-behavior: auto !important; } }
/* photographs: muted */
[data-slot] > img { filter: saturate(0.65) contrast(0.97); }
'''

CSS = """/* Hallmark · shape: stat-led · genre: editorial · theme: Almanac (deal 1/3, seed 3570-equity-research-5ab9·ce12e4cc·2026-12-06·r0) · job: decide (read the action, then the plan) · draw: skipped, sections fixed by the report contract
 * hero: stage · nav: edge-aligned wordmark, six section links, mode toggle · footer: colophon with sources and model · imagery: none, the data is the picture · signature: the 120-day close set large on the printed sheet, the November spike to 224 labelled above the fair-buy line it must return under
 * axes: mid/grotesk-sans/chromatic-ochre (theme magenta moved off hue 350, reserved for Taiwan up-red) · posture: restrained · contrast: pass · fold: pass · v2.0.0 */
/* Hallmark · pre-emit critique: P4 H4 E4 S4 R4 V4 · weakest: S, a stat-led report could fit any ticker; the hero chart carries this stock's own unexplained spike and the line it must return under */
/* Hallmark · finish-review: subagent · fix · 8 findings · 8 resolved · gap: none */
/* Hallmark · waive 44c · the hero chart sits on a sheet and the KPI rule follows it in the same screen · a decision report keeps its figures beside the call */
/* Hallmark · answered F25 · the quarterly table pins its first column (sticky) and scrolls inside its own container on a phone */
/* Hallmark · dismissed 58 · the 995 words are the six fixed report sections; each screen holds one section head, its figure and a short verdict */
/* Hallmark · waive 79 · the KPI rule below the hero chart fills the fold on purpose · the report reads the call, then the six figures */
""" + TOKENS + BASE + """
:root {""" + LIGHT + """
}
@media (prefers-color-scheme: dark) { :root:not([data-mode="light"]) {""" + DARK + """
} }
:root[data-mode="dark"] {""" + DARK + """
}
body { color: var(--color-ink-2); }
h1, h2, h3 { color: var(--color-ink); }
.num { font-family: var(--font-outlier); font-variant-numeric: tabular-nums; }
a { color: var(--color-ink); text-decoration-color: var(--color-accent); }
a:hover { text-decoration-thickness: 2px; }
.nav { position: sticky; top: 0; z-index: var(--z-sticky-nav); background: var(--color-paper); border-bottom: var(--rule-bar) solid var(--color-rule-2); }
.nav-in { display: flex; align-items: center; gap: var(--space-lg); min-height: 56px; }
.wordmark { font: 600 var(--text-lg)/1 var(--font-display); color: var(--color-ink); text-decoration: none; margin-right: auto; white-space: nowrap; }
.nav-links { display: flex; gap: var(--space-md); }
.nav-links a { font: 500 var(--text-sm)/1 var(--font-body); color: var(--color-muted); text-decoration: none; white-space: nowrap; }
.nav-links a:hover { color: var(--color-ink); }
.btn { display: inline-flex; align-items: center; min-height: 44px; border: var(--rule-hair) solid var(--color-ink); border-radius: var(--radius-pill); padding: var(--space-sm) var(--space-lg); font: 500 var(--text-sm)/1 var(--font-display); color: var(--color-ink); background: transparent; text-decoration: none; white-space: nowrap; cursor: pointer; transition: background-color var(--dur-micro) var(--ease-out), color var(--dur-micro) var(--ease-out); }
.btn:hover { background: var(--color-paper-2); }
.btn:active { background: var(--color-paper-3); }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn--primary { background: var(--color-accent); border-color: var(--color-accent); color: var(--color-accent-ink); }
.btn--primary:hover { background: var(--color-accent-2); }
.btn--primary:active { background: var(--color-accent-2); }
.hero { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: var(--space-lg) var(--gap-columns); padding-block: var(--space-xl) var(--space-lg); align-items: center; }
.who { color: var(--color-muted); font-size: var(--text-sm); }
.hero h1 { font-size: var(--text-display); letter-spacing: -0.035em; line-height: 0.98; margin-block: 0 var(--space-md); }
.h-co { display: block; font-size: var(--text-2xl); letter-spacing: -0.02em; line-height: 1.2; color: var(--color-muted); }
.h-act { display: block; }
.who { margin-top: var(--space-lg); }
.cond { font: 500 var(--text-lg)/1.35 var(--font-body); color: var(--color-ink); max-width: 30ch; }
.hero .lead { margin-top: var(--space-md); }
.hero-act { margin-top: var(--space-lg); }
.sheet { background: var(--color-sheet); border-top: var(--rule-bar) solid var(--color-ink); padding: var(--space-md); }
.hero-fig { margin: 0; }
.kpis { grid-column: 1 / -1; display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); margin: 0; border-top: var(--rule-bar) solid var(--color-rule-2); }
.kpis div { padding: var(--space-sm) var(--space-sm) 0 0; border-right: var(--rule-hair) solid var(--color-rule); }
.kpis div:last-child { border-right: 0; }
.kpis dt { font-size: var(--text-sm); color: var(--color-muted); }
.kpis dd { margin: var(--space-2xs) 0 0; font: 500 var(--text-xl)/1.1 var(--font-display); color: var(--color-ink); }
.kpis dd .num { font-family: var(--font-outlier); }
.dim { padding-block: var(--section-gap-s) 0; }
.dim:nth-of-type(2n) { --dim-paper: var(--color-paper-2); }
.dim-head { display: grid; grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); gap: var(--gap-columns); align-items: end; padding-bottom: var(--space-md); border-bottom: var(--rule-bar) solid var(--color-rule-2); margin-bottom: var(--space-xl); }
.verdict { font-size: var(--text-lead); line-height: 1.45; color: var(--color-ink); max-width: 46ch; }
figure { margin: 0 0 var(--space-xl); }
.fig-body { overflow-x: auto; }
.fig--scroll .chart { min-width: 680px; }
figcaption { font-size: var(--text-sm); color: var(--color-muted); margin-top: var(--space-xs); max-width: 90ch; }
.chart { width: 100%; height: auto; }
.chart .grid { stroke: var(--color-rule); stroke-width: 1; }
.chart .axis0 { stroke: var(--color-rule-2); stroke-width: 1; }
.chart .ax { fill: var(--color-muted); font: 400 13px var(--font-outlier); }
.chart .series { fill: none; stroke: var(--color-accent); stroke-width: 2.5; stroke-linejoin: round; }
.chart .ref { stroke: var(--color-ink-2); stroke-width: 1; }
.chart .ref-t, .chart .note, .chart .lvl-t { fill: var(--color-ink); font: 500 15px var(--font-body); paint-order: stroke; stroke: var(--color-sheet); stroke-width: 4px; }
.chart .mark { fill: var(--color-accent); stroke: var(--color-sheet); stroke-width: 2; }
.chart .hit { fill: transparent; }
.chart [data-dir="up"] { fill: var(--tw-up); }
.chart [data-dir="down"] { fill: var(--tw-down); }
.chart [data-dir="flat"] { fill: var(--tw-flat); }
.chart .wick { stroke-width: 1.2; }
.chart .wick[data-w="up"] { stroke: var(--tw-up); }
.chart .wick[data-w="down"] { stroke: var(--tw-down); }
.chart .wick[data-w="flat"] { stroke: var(--tw-flat); }
.chart .vol { opacity: 0.55; }
.chart .ma { fill: none; stroke-width: 1.6; }
.chart .ma--ma5 { stroke: var(--ma5); } .chart .ma--ma10 { stroke: var(--ma10); } .chart .ma--ma20 { stroke: var(--ma20); } .chart .ma--ma60 { stroke: var(--ma60); }
.chart .lvl { stroke: var(--color-ink); stroke-width: 1.2; }
.chart .lvl--entry { stroke: var(--color-accent); stroke-width: 2; }
.chart .lvl--off { stroke-width: 2; }
.chart .bar { fill: var(--color-accent-3); }
.chart .bar--now { fill: var(--color-accent); }
.chart .flow:hover, .chart .body:hover, .chart .bar:hover { opacity: 0.75; }
.legend { display: flex; flex-wrap: wrap; gap: var(--space-2xs) var(--space-sm); align-items: center; margin-top: var(--space-2xs); }
td.nw { white-space: nowrap; }
.chart .ax--ref { fill: var(--color-ink); }
.flow-row--none { padding-block: var(--space-sm); border-top: var(--rule-hair) solid var(--color-rule); }
.sw { display: inline-block; width: 14px; height: 10px; margin-right: var(--space-2xs); vertical-align: middle; }
.sw--up { background: var(--tw-up); } .sw--down { background: var(--tw-down); }
.sw--ma5 { background: var(--ma5); height: 3px; } .sw--ma10 { background: var(--ma10); height: 3px; } .sw--ma20 { background: var(--ma20); height: 3px; } .sw--ma60 { background: var(--ma60); height: 3px; }
.num[data-dir="up"] { color: var(--tw-up); }
.num[data-dir="down"] { color: var(--tw-down); }
.cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: var(--space-xl) var(--gap-columns); margin-bottom: var(--space-xl); }
.cols--wide { grid-template-columns: minmax(0, 5fr) minmax(0, 7fr); }
.kv { margin: 0 0 var(--space-lg); }
.kv div { display: grid; grid-template-columns: 9em minmax(0, 1fr); gap: var(--space-sm); padding-block: var(--space-xs); border-top: var(--rule-hair) solid var(--color-rule); }
.kv dt { color: var(--color-muted); font-size: var(--text-sm); }
.kv dd { margin: 0; }
.flow-row { margin-bottom: var(--space-sm); }
.flow-head { display: flex; justify-content: space-between; align-items: baseline; gap: var(--space-md); }
.flow-head h3 { font-size: var(--text-lg); }
.cum { font: 400 var(--text-sm)/1.2 var(--font-body); color: var(--color-muted); }
.tbl { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: var(--text-sm); }
thead th { font: 500 var(--text-sm)/1.3 var(--font-body); color: var(--color-muted); text-align: left; padding: var(--space-xs) var(--space-sm) var(--space-xs) 0; border-bottom: var(--rule-bar) solid var(--color-rule-2); vertical-align: bottom; }
td { padding: var(--space-xs) var(--space-sm) var(--space-xs) 0; border-top: var(--rule-hair) solid var(--color-rule); vertical-align: top; }
th.num, td.num { text-align: right; font-family: var(--font-outlier); font-variant-numeric: tabular-nums; white-space: nowrap; }
td small { font-size: var(--text-xs); color: var(--color-muted); line-height: 1.45; display: inline-block; min-width: 22ch; }
.tbl:not(.tbl--stack) td:first-child, .tbl:not(.tbl--stack) th:first-child { position: sticky; left: 0; background: var(--color-paper); z-index: var(--z-base); }
.row--base td, .row--self td { background: var(--color-paper-2); }
.row--base td:first-child, .row--self td:first-child { box-shadow: inset 3px 0 0 var(--color-accent); padding-left: var(--space-sm); }
.dilution { border-top: var(--rule-bar) solid var(--color-rule-2); padding-top: var(--space-sm); }
.dilution h3, .note-block h3, .moat h3, .layer h3 { font-size: var(--text-title); margin-bottom: var(--space-xs); }
.src { font-size: var(--text-xs); color: var(--color-muted); margin-top: var(--space-xs); overflow-wrap: anywhere; }
.note-block { max-width: 75ch; margin-bottom: var(--space-xl); }
.note-block p + p { margin-top: var(--space-sm); }
.focus { color: var(--color-muted); font-size: var(--text-sm); }
abbr { text-decoration: none; }
.tag { font: 500 var(--text-xs)/1 var(--font-body); color: var(--color-muted); border: var(--rule-hair) solid var(--color-rule-2); padding: var(--space-3xs) var(--space-2xs); vertical-align: middle; margin-left: var(--space-xs); letter-spacing: 0; }
.strip { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 0; background: var(--color-sheet); border-top: var(--rule-bar) solid var(--color-ink); padding: var(--space-md); margin-bottom: var(--space-xl); }
.strip > div { padding-right: var(--space-sm); border-right: var(--rule-hair) solid var(--color-rule); padding-left: var(--space-sm); }
.strip > div:first-child { padding-left: 0; }
.strip > div:nth-child(5) { border-right: 0; }
.strip-k { display: block; font-size: var(--text-sm); color: var(--color-muted); }
.strip-v { display: block; font: 500 var(--text-xl)/1.2 var(--font-outlier); color: var(--color-ink); margin-top: var(--space-2xs); }
.strip-v[data-dir="up"] { color: var(--tw-up); } .strip-v[data-dir="down"] { color: var(--tw-down); }
.strip-note { grid-column: 1 / -1; font-size: var(--text-sm); color: var(--color-muted); margin-top: var(--space-sm); max-width: 90ch; }
.moats { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: var(--gap-columns); margin-bottom: var(--space-xl); }
.moat { border-top: var(--rule-bar) solid var(--color-rule-2); padding-top: var(--space-sm); }
.moat p { font-size: var(--text-md); }
.layer { margin-top: var(--space-lg); }
.small { font-size: var(--text-sm); color: var(--color-muted); max-width: 75ch; margin: calc(-1 * var(--space-md)) 0 var(--space-xl); }
.foot { margin-top: var(--section-gap); background: var(--color-paper-2); border-top: var(--rule-bar) solid var(--color-rule-2); padding-block: var(--space-2xl); }
.foot-mark { font: 600 var(--text-display-s)/1 var(--font-display); color: var(--color-ink); letter-spacing: -0.03em; margin-bottom: var(--space-xl); }
.foot-cols { display: grid; grid-template-columns: minmax(0, 7fr) minmax(0, 5fr); gap: var(--gap-columns); }
.foot h3 { font-size: var(--text-lg); margin: var(--space-md) 0 var(--space-xs); }
.foot ul { margin: 0; padding-left: 1.1em; font-size: var(--text-sm); }
.foot li + li { margin-top: var(--space-xs); }
.foot p { font-size: var(--text-sm); margin-top: var(--space-xs); }
.disc { color: var(--color-ink); font-weight: 500; }
.tip { position: fixed; z-index: var(--z-tooltip); pointer-events: none; background: var(--color-ink); color: var(--color-paper); font: 400 var(--text-xs)/1.4 var(--font-outlier); padding: var(--space-2xs) var(--space-xs); max-width: 320px; opacity: 0; transition: opacity var(--dur-micro) var(--ease-out); }
.tip.on { opacity: 1; }
@media (max-width: 60rem) {
  .hero, .dim-head, .cols, .cols--wide, .foot-cols { grid-template-columns: minmax(0, 1fr); }
  .kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .kpis div:nth-child(3) { border-right: 0; }
  .strip { grid-template-columns: repeat(2, minmax(0, 1fr)); row-gap: var(--space-md); }
  .strip > div { padding-left: 0; border-right: 0; }
  .moats { grid-template-columns: minmax(0, 1fr); }
  .nav-links { display: none; }
}
@media (max-width: 40rem) {
  .fig-body .chart { width: 600px; max-width: none; min-width: 0; }
  .fig--scroll .fig-body .chart, .hero-fig .fig-body .chart { width: 720px; }
  .tbl--stack thead { display: none; }
  .tbl--stack table, .tbl--stack tbody, .tbl--stack tr { display: block; }
  .tbl--stack tr { border-top: var(--rule-bar) solid var(--color-rule-2); padding-block: var(--space-xs); }
  .tbl--stack td { display: grid; grid-template-columns: 6.5em minmax(0, 1fr); gap: var(--space-sm); border-top: 0; padding: var(--space-2xs) 0; text-align: left; white-space: normal; position: static; background: transparent; }
  .tbl--stack .cv { min-width: 0; }
  .tbl--stack td::before { content: attr(data-label); color: var(--color-muted); font: 500 var(--text-sm)/1.4 var(--font-body); }
  .tbl--stack td.num { font-family: var(--font-outlier); }
  .tbl--stack .row--base td:first-child, .tbl--stack .row--self td:first-child { box-shadow: none; padding-left: 0; }
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .kpis div { border-right: 0; }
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
  if (matchMedia("(max-width: 40rem)").matches) document.querySelectorAll(".fig--scroll .fig-body, .hero-fig .fig-body").forEach(function (el) { el.scrollLeft = el.scrollWidth; });
  var tip = document.createElement("div"); tip.className = "tip"; tip.setAttribute("role", "status"); document.body.appendChild(tip);
  document.addEventListener("pointerover", function (e) { var t = e.target.closest && e.target.closest("[data-tip]"); if (!t) { tip.classList.remove("on"); return; } tip.textContent = t.getAttribute("data-tip"); tip.classList.add("on"); });
  document.addEventListener("pointermove", function (e) {
    var h = e.target.closest && e.target.closest("[data-tips]");
    if (h) { var list = h.getAttribute("data-tips").split(";"), r = h.getBoundingClientRect(); var i = Math.round((e.clientX - r.left) / r.width * (list.length - 1)); tip.textContent = list[Math.max(0, Math.min(list.length - 1, i))]; tip.classList.add("on"); } var w = tip.offsetWidth; var left = Math.min(e.clientX + 14, innerWidth - w - 8); tip.style.transform = "translate(" + Math.max(8, left) + "px," + (e.clientY + 16) + "px)"; });
  document.addEventListener("pointerout", function (e) { if (!e.relatedTarget || !e.relatedTarget.closest || !e.relatedTarget.closest("[data-tip]")) tip.classList.remove("on"); });
})();
"""
CSS = CSS.replace(".tip { position: fixed;", ".tip { position: fixed; left: 0; top: 0;")

nav_links = "".join(f'<a href="#dim{i}">{t}</a>' for i, t in enumerate(("價量", "籌碼", "營運", "估值", "催化與風險", "交易計畫"), 1))
page = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{E(a['name_zh'])} {CODE} 投資決策報告：{E(x['action_zh'])}，{E(x['action_note'])}；Base 目標價 {fp(base['target'])}，評等{x['rating_zh']}，資料日 {asof}。">
<title>{E(a['name_zh'])} {CODE} 投資決策報告，{asof}</title>
<script>try{{var md=localStorage.getItem("tw-report-mode");if(md==="dark"||md==="light")document.documentElement.dataset.mode=md;}}catch(e){{}}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Hanken+Grotesk:wght@500;600&family=Newsreader:ital,opsz,wght@0,6..72,400;0,6..72,500;1,6..72,400&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
{CSS}
</style>
</head>
<body>
<nav class="nav" aria-label="章節"><div class="container nav-in">
  <a class="wordmark" href="#hero-h">大塚 {CODE}</a>
  <div class="nav-links">{nav_links}</div>
  <button type="button" id="mode-toggle" class="btn" aria-pressed="false">深色模式</button>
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
import re as _re


def abbr_caps(doc):
    head, body = doc.split("<body>", 1)
    parts = _re.split(r"(<svg.*?</svg>|<script.*?</script>|<[^>]+>)", body, flags=_re.S)
    out = []
    for s in parts:
        if s.startswith("<"):
            out.append(s)
        else:
            out.append(_re.sub(r"(?<![A-Za-z&#])([A-Z]{2,}[0-9]*)(?![A-Za-z;])", r"<abbr>\1</abbr>", s))
    return head + "<body>" + "".join(out)


page = abbr_caps(page)
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(page, encoding="utf-8")
print(f"wrote {OUT.relative_to(ROOT)} ({len(page):,} bytes) on {date.today()}")
