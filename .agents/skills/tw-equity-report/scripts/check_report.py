#!/usr/bin/env python3
"""Check one equity report against report-contract.md section 7.

Usage:
  python check_report.py <work-folder> [--root <repo-root>]

The work folder holds data_{code}.json, analysis_{code}.json,
research_{code}.md, and judgment_review_{code}.md. The repo root
(default: the nearest parent of the work folder that has index.html) holds the
report, index.html, and README.md. Exit code 1 means at least one check failed.
"""

import argparse
import html
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlparse

import derive as dv

DISCLAIMER = "本報告僅供研究參考，不構成任何投資建議。"


class Check:
    def __init__(self):
        self.failures = []
        self.count = 0

    def ok(self, cond, msg):
        self.count += 1
        if not cond:
            self.failures.append(msg)
        return cond


def text_of(page, attr, value):
    m = re.search(rf'{attr}="{re.escape(value)}"[^>]*>([^<]*)<', page)
    return m.group(1).strip() if m else None


def _section(page, sec_id):
    m = re.search(rf'<section id="{re.escape(sec_id)}"(?:\s[^>]*)?>(.*?)</section>', page, re.S)
    return m.group(1) if m else None


class _Refs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k in ("href", "src") and v:
                self.refs.append(v)


def relative_refs(text):
    p = _Refs()
    p.feed(text)
    out = []
    for r in p.refs:
        u = urlparse(r)
        if u.scheme or r.startswith(("#", "//", "mailto:")):
            continue
        out.append(unquote(u.path))
    return out


def check_data(c, d):
    gaps = " ".join(d["gaps"]).lower()
    c.ok(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.get("asof", "")), "data: asof missing or malformed")
    for k in ("price", "institutional", "foreign_holding", "margin", "revenue", "financials", "valuation"):
        c.ok(k in d["sources"], f"data: sources lacks {k}")
    m = d["price"]["metrics"]
    for k in ("close", "ma5", "ma10", "ma20", "ma60", "ma20_slope_5d",
              "bias_ma20_pct", "w20_high", "w20_low", "squeeze", "alignment",
              "vol_avg20_lots", "spike_days", "dryup_days", "float_settling", "high60", "low60"):
        c.ok(m.get(k) is not None, f"data: price.metrics.{k} is null")
    c.ok(len(d["price"]["series"]) >= 60, "data: price series shorter than 60 days")
    if len(d["price"]["series"]) >= 65:
        c.ok(m.get("ma60_slope_5d") is not None, "data: price.metrics.ma60_slope_5d is null")
    closes = [s["close"] for s in d["price"]["series"][-20:]]
    c.ok(abs(m["ma20"] - round(sum(closes) / 20, 2)) < 0.006, "data: MA20 does not match the last 20 closes")
    c.ok(len(d["institutional"]["daily"]) == 20, "data: institutional daily is not 20 rows")
    if d["institutional"]["cost_zone"] is None:
        c.ok("cost zone" in gaps, "data: null cost zone not listed in gaps")
    for k in ("first", "last", "high", "low", "change_pp"):
        c.ok((d["foreign_holding"] or {}).get(k) is not None, f"data: foreign_holding.{k} is null")
    for k in ("margin_last", "short_last", "short_margin_ratio_pct", "short_margin_level"):
        c.ok((d["margin"] or {}).get(k) is not None, f"data: margin.{k} is null")
    r, f = d["revenue"], d["financials"]
    c.ok(len(r["last12"]) == 12, "data: revenue.last12 is not 12 months")
    c.ok(r["ytd_yoy_pct"] is not None or "ytd yoy" in gaps, "data: null revenue YTD YoY not listed in gaps")
    c.ok(len(f["last4"]) == 4, "data: financials.last4 is not 4 quarters")
    if f["ttm_eps"] is None:
        c.ok("ttm eps" in gaps, "data: null TTM EPS not listed in gaps")
    else:
        c.ok(abs(f["ttm_eps"] - round(sum(q["eps"] for q in f["quarters"][-4:]), 2)) < 0.006,
             "data: TTM EPS does not equal the sum of the last 4 quarters")
    if f["cash_conversion"] is None:
        c.ok("cash" in gaps, "data: null cash conversion not listed in gaps")
    c.ok(f["quarters"][-1]["dsi_days"] is not None, "data: latest DSI is null")
    cb = f.get("core_baseline")
    c.ok(isinstance(cb, dict) and isinstance(cb.get("applicable"), bool),
         "data: financials.core_baseline missing or malformed")
    for k in ("PER", "PBR"):
        b = d["valuation"][k]
        vals = [b[p] for p in ("p10", "p25", "p50", "p75", "p90")]
        c.ok(vals == sorted(vals), f"data: {k} band percentiles not ascending")
        c.ok(b["current_percentile"] is not None, f"data: {k} current percentile is null")
    c.ok(len(d["peers"]["rows"]) == 4, "data: peer matrix needs the target plus 3 peers (re-run fetch.py with --peers)")
    c.ok((d["peers"]["median"] or {}).get("PER") is not None, "data: peer median PER is null")


def check_analysis(c, d, a, x):
    sc = {s["name"]: s for s in a["scenarios"]}
    c.ok(set(sc) == {"Bull", "Base", "Bear"}, "analysis: scenarios must be Bull, Base, Bear")
    c.ok(sum(s["probability"] for s in a["scenarios"]) == 100, "analysis: probabilities do not sum to 100")
    for group in ("scenarios", "peers", "catalysts", "risks"):
        for item in a.get(group, []):
            c.ok(str(item.get("basis", "")).strip(), f"analysis: {group} item without basis: {item.get('name') or item.get('title') or item.get('code')}")
    c.ok(len(a.get("peers", [])) == 3, "analysis: need exactly 3 peers")
    c.ok(3 <= len(a.get("catalysts", [])) <= 5, "analysis: need 3-5 catalysts")
    c.ok(3 <= len(a.get("risks", [])) <= 5, "analysis: need 3-5 risks")
    breakers = a.get("thesis_breakers", [])
    c.ok(2 <= len(breakers) <= 3, "analysis: need 2-3 thesis breakers")
    has_rev_breaker = any(
        isinstance(tb, dict)
        and "TaiwanStockMonthRevenue" in str(tb.get("dataset", ""))
        and bool(re.search(r"\d", str(tb.get("threshold", ""))))
        for tb in breakers
    )
    c.ok(has_rev_breaker,
         "analysis: thesis_breakers must include >= 1 TaiwanStockMonthRevenue item with a numeric threshold")
    dil = a.get("dilution")
    if c.ok(isinstance(dil, dict), "analysis: dilution {has_cb, has_spo, summary, basis} missing"):
        c.ok(isinstance(dil.get("has_cb"), bool), "analysis: dilution.has_cb must be bool")
        c.ok(isinstance(dil.get("has_spo"), bool), "analysis: dilution.has_spo must be bool")
        c.ok(isinstance(dil.get("summary"), str) and bool(dil["summary"].strip()),
             "analysis: dilution.summary is empty")
        c.ok(isinstance(dil.get("basis"), str) and bool(dil["basis"].strip()),
             "analysis: dilution.basis is empty")
    method = "PBR" if a.get("valuation_method") == "PBR" else "PER"
    b = d["valuation"][method]
    inside = {
        "Bear": sc["Bear"]["multiple"] <= b["p25"],
        "Base": b["p25"] <= sc["Base"]["multiple"] <= b["p75"],
        "Bull": sc["Bull"]["multiple"] <= b["p90"],
    }
    for name, ok in inside.items():
        if not ok:
            c.ok(re.search(r"P(10|25|50|75|90)", sc[name]["basis"]),
                 f"analysis: {name} multiple is outside its anchor band and its basis cites no percentile")
    for s in x["scenarios"]:
        im = s["implied"]
        if im and im["needs_basis"]:
            c.ok(im["metric"] in sc[s["name"]]["basis"],
                 f"analysis: {s['name']} target implies {im['metric']} {dv.fmt_mult(im['value'])} ({im['position']}) "
                 f"and its basis does not address {im['metric']}")
    gen = a.get("generation")
    if c.ok(isinstance(gen, dict), "analysis: generation {model, effort} missing"):
        for field in ("model", "effort"):
            val = gen.get(field)
            c.ok(isinstance(val, str) and bool(val.strip()), f"analysis: generation.{field} is empty")


URL_RE = re.compile(r"https?://[A-Za-z0-9\-._~:/?#@!$&*+=%]+")
# A URL running straight into a CJK ideograph (not punctuation) was cut at an unencoded character.
CUT_URL_RE = re.compile(URL_RE.pattern + r"(?=[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff])")


def urls_in(text):
    """URLs in text; CJK punctuation ends a URL and trailing ASCII punctuation is dropped."""
    return {u.rstrip(".:!?") for u in URL_RE.findall(text)}


def strings_in(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings_in(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings_in(v)


def check_research(c, work, code, a, page=None):
    """External facts carry source, date, and url; every url in the analysis is in research_{code}.md."""
    md = work / f"research_{code}.md"
    if not c.ok(md.exists(), f"research: {md.name} missing"):
        return
    text = md.read_text(encoding="utf-8")
    listed = urls_in(text)
    for src, s in [(md.name, text)] + [("analysis", s) for s in strings_in(a)]:
        for m in CUT_URL_RE.finditer(s):
            c.ok(False, f"research: URL in {src} runs into Chinese text, percent-encode it: {m.group(0)}{s[m.end():m.end() + 12]}")
    for f in a.get("external_facts", []):
        label = str(f.get("text", ""))[:40]
        c.ok(str(f.get("source", "")).strip(), f"research: external fact without source: {label}")
        c.ok(re.match(r"\d{4}-\d{2}", str(f.get("date", ""))), f"research: external fact without date: {label}")
        url = str(f.get("url", ""))
        if not url.isascii():
            c.ok(False, f"research: external fact url has non-ASCII characters, percent-encode it: {url}")
        elif c.ok(URL_RE.fullmatch(url), f"research: external fact without url: {label}"):
            c.ok(page is None or f'href="{html.escape(url)}"' in page, f"html: external fact not linked: {url}")
    for url in sorted({u for s in strings_in(a) for u in urls_in(s)}):
        c.ok(url in listed, f"research: {url} is cited in the analysis but not listed in {md.name}")


def check_generator(c, work):
    """The generator builds from tracked files only; .hallmark/ is gitignored, so a fresh clone lacks it."""
    gen = work / "generate_report.py"
    if c.ok(gen.exists(), f"generator: {gen.name} missing"):
        c.ok(".hallmark/" not in gen.read_text(encoding="utf-8"),
             f"generator: {gen.name} reads the gitignored .hallmark/ folder; inline tokens.css and base.css")


def check_review(c, work, code):
    """The judgment review from SKILL.md Step 4 left its findings in the work folder."""
    md = work / f"judgment_review_{code}.md"
    if c.ok(md.exists(), f"review: {md.name} missing"):
        c.ok(md.read_text(encoding="utf-8").strip(), f"review: {md.name} is empty")


def check_calculations(c, page, x):
    for s in x["scenarios"]:
        c.ok(dv.fmt_price(s["target"]) in page, f"html: {s['name']} target {dv.fmt_price(s['target'])} not shown")
        c.ok(dv.fmt_pct(s["upside_pct"]) in page, f"html: {s['name']} upside {dv.fmt_pct(s['upside_pct'])} not shown")
        if s["implied"]:
            v = dv.fmt_mult(s["implied"]["value"])
            c.ok(text_of(page, "data-implied", s["name"]) == v,
                 f"html: data-implied={s['name']} does not show the implied {s['implied']['metric']} {v}")
    c.ok(dv.fmt_price(x["weighted_target"]) in page, "html: probability-weighted target not shown")
    c.ok(text_of(page, "data-rr", "pullback") == dv.fmt_rr(x["rr_pullback"]), "html: data-rr=pullback does not match")
    c.ok(text_of(page, "data-rr", "breakout") == dv.fmt_rr(x["rr_breakout"]), "html: data-rr=breakout does not match")
    c.ok(text_of(page, "data-rr", "hold") == dv.fmt_rr(x["rr_hold"]), "html: data-rr=hold does not match")
    for k in ("pullback_status", "breakout_status", "hold_status"):
        if x[k] != "active":
            c.ok(dv.SETUP_STATUS_ZH[x[k]] in page, f"html: inactive setup reason missing: {dv.SETUP_STATUS_ZH[x[k]]}")
    for k in ("entry", "hard_stop", "breakout_stop", "t1", "t2", "trigger", "fair_buy"):
        c.ok(dv.fmt_price(x[k]) in page, f"html: {k} {dv.fmt_price(x[k])} not shown")


def check_structure(c, page, d, x, a=None):
    for i in range(1, 7):
        c.ok(re.search(rf'<section id="dim{i}"', page), f"html: section dim{i} missing")
    exp = {
        "close": dv.fmt_price(x["close"]),
        "rating": x["rating_zh"],
        "target": dv.fmt_price(x["base"]["target"]),
        "upside": dv.fmt_pct(x["base"]["upside_pct"]),
        "rr": dv.fmt_rr(x["rr_pullback"]),
        "action": x["action_zh"],
        "asof": d["asof"],
    }
    for k, v in exp.items():
        got = text_of(page, "data-kpi", k)
        c.ok(got == v, f"html: data-kpi={k} shows {got!r}, expected {v!r}")
    c.ok(x["action_note"] in page, f"html: action condition missing: {x['action_note']}")
    dim3 = _section(page, "dim3")
    if dim3 is not None:
        dm = re.search(r'<([a-zA-Z0-9]+)\b[^>]*\bdata-dilution(?:="[^"]*")?[^>]*>(.*?)</\1>', dim3, re.S)
        dil_txt = re.sub(r"<[^>]+>", "", dm.group(2)).strip() if dm else ""
        c.ok(bool(dil_txt), "html: dim3 missing non-empty data-dilution block")
    dim4 = _section(page, "dim4")
    if dim4 is not None:
        cb = (d.get("financials") or {}).get("core_baseline") or {}
        is_pbr = bool(a and a.get("valuation_method") == "PBR")
        if is_pbr or not cb.get("applicable"):
            exp_bl = {"cy": "不適用", "ntm": "不適用"}
        else:
            exp_bl = {"cy": dv.fmt_eps(cb.get("cy_eps")), "ntm": dv.fmt_eps(cb.get("ntm_eps"))}
        for bk, bv in exp_bl.items():
            got = text_of(dim4, "data-baseline", bk)
            c.ok(got == bv, f"html: dim4 data-baseline={bk} shows {got!r}, expected {bv!r}")
    if '<section id="dim6"' in page:
        dim6 = page[page.index('<section id="dim6"'):]
        dim6 = dim6[: dim6.index("</section>")]
        for key, val in (("entry", x["entry"]), ("t1", x["t1"]), ("t2", x["t2"]), ("sl", x["hard_stop"])):
            m = re.search(rf'data-line="{key}" data-value="([\d.]+)"', dim6)
            c.ok(m and abs(float(m.group(1)) - val) < 1e-6, f"html: dim6 chart line {key} missing or not {val}")
    c.ok(DISCLAIMER in page, "html: disclaimer missing")
    c.ok(d["asof"] in page, "html: asof missing")
    c.ok("分析師判斷" in page, "html: no 分析師判斷 label")
    for gp in d["gaps"]:
        c.ok(html.escape(gp) in page, f"html: gap not disclosed: {gp[:60]}")
    for fig in re.findall(r"<figure\b.*?</figure>", page, re.S):
        if "<svg" not in fig and "<table" not in fig:
            continue
        cap = re.search(r"<figcaption>(.*?)</figcaption>", fig, re.S)
        c.ok(cap and "FinMind" in cap.group(1) and re.search(r"\d{4}-\d{2}", cap.group(1)),
             "html: a figure caption lacks the FinMind source or its date range")
    c.ok("prefers-color-scheme: dark" in page, "html: no dark theme")
    c.ok('id="mode-toggle"' in page, 'html: no theme toggle (id="mode-toggle")')
    c.ok('name="viewport"' in page, "html: no viewport meta")
    c.ok("overflow-x: clip" in page, "html: no overflow-x: clip")
    c.ok("data-tip=" in page, "html: no chart hover values (data-tip)")


TW_HUES = {"up": ((0, 40), (340, 360)), "down": ((120, 165),)}
OKLCH_RE = re.compile(r"oklch\(\s*[\d.]+%?\s+([\d.]+)\s+([\d.]+)")
# Theme accent and focus tokens; -ink is the text colour on an accent fill.
ACCENT_RE = re.compile(r"(--color-(?:accent(?!-ink)[\w-]*|focus))\s*:\s*([^;}]+)")
TAG_RE = re.compile(r"<([a-zA-Z][\w-]*)\s([^>]*)>([^<]*)")
ATTR_RE = re.compile(r'([\w-]+)="([^"]*)"')


def tagged(fragment, attr):
    """Yield (attrs, text) for every start tag in fragment that carries attr."""
    for m in TAG_RE.finditer(fragment or ""):
        attrs = dict(ATTR_RE.findall(m.group(2)))
        if attr in attrs:
            yield attrs, m.group(3).strip()


def css_block(page, at):
    """Return the brace-balanced block that follows the first occurrence of at, or ''."""
    i = page.find(at)
    if i < 0:
        return ""
    i = page.find("{", i)
    depth = 0
    for j in range(i, len(page)):
        depth += {"{": 1, "}": -1}.get(page[j], 0)
        if depth == 0:
            return page[i:j + 1]
    return ""


def text_dir(text):
    t = text.lstrip()
    if not re.search(r"[1-9]", t):
        return None
    if t.startswith("+"):
        return "up"
    if t.startswith(("-", "−")):
        return "down"
    return None


def check_reserved_hues(c, page):
    """Red and green are kept for direction: no accent or focus token sits on those hues."""
    reserved = [r for ranges in TW_HUES.values() for r in ranges]
    for name, v in ACCENT_RE.findall(page):
        m = OKLCH_RE.match(v.strip())
        if m and float(m.group(1)) >= 0.06:
            c.ok(not any(lo <= float(m.group(2)) <= hi for lo, hi in reserved),
                 f"html: {name}: {v.strip()} sits on a hue reserved for up-red or down-green")


def check_market_colours(c, page, d, x):
    """Taiwan colours: --tw-up red, --tw-down green, and every data-dir hook matches the data."""
    for key, ranges in TW_HUES.items():
        decls = re.findall(rf"--tw-{key}(?:-[\w-]+)?\s*:\s*([^;}}]+)", page)
        c.ok(decls, f"html: --tw-{key} token not declared")
        for v in (v for v in decls if not v.strip().startswith("var(")):
            m = OKLCH_RE.match(v.strip())
            good = m and float(m.group(1)) >= 0.10 and any(lo <= float(m.group(2)) <= hi for lo, hi in ranges)
            c.ok(good, f"html: --tw-{key}: {v.strip()} is not an oklch {'red' if key == 'up' else 'green'} (chroma >= 0.10)")
        c.ok(f"var(--tw-{key})" in page, f"html: no rule uses var(--tw-{key})")
        c.ok(f"--tw-{key}" in css_block(page, "prefers-color-scheme: dark"),
             f"html: --tw-{key} not redefined in the prefers-color-scheme: dark block")
    c.ok("--tw-flat" in page, "html: --tw-flat token not declared")

    series = d["price"]["series"]
    want = {s.get("date"): dv.bar_dir(series, i) for i, s in enumerate(series)}
    for sec in ("dim1", "dim6"):
        bars = [(a_["data-date"], a_["data-dir"]) for a_, _ in tagged(_section(page, sec), "data-dir") if "data-date" in a_]
        c.ok(bars, f"html: {sec} candles carry no data-date + data-dir hooks")
        bad = [f"{dt} {dr}" for dt, dr in bars if want.get(dt) != dr]
        c.ok(not bad, f"html: {sec} candle direction differs from derive.bar_dir: {', '.join(bad[:5])}")

    daily = {r.get("date"): r for r in d["institutional"]["daily"]}
    flows = list(tagged(_section(page, "dim2"), "data-flow"))
    c.ok(flows, "html: dim2 net buy/sell bars carry no data-flow hooks")
    bad = [f"{a_.get('data-flow')} {a_.get('data-date')}" for a_, _ in flows
           if a_.get("data-dir") != dv.sign_dir((daily.get(a_.get("data-date")) or {}).get(a_.get("data-flow")))]
    c.ok(not bad, f"html: dim2 flow bar direction differs from the data: {', '.join(bad[:5])}")

    kpi = [a_ for a_, _ in tagged(page, "data-kpi") if a_["data-kpi"] == "upside"]
    exp = dv.sign_dir(x["base"]["upside_pct"])
    c.ok(kpi and kpi[0].get("data-dir") == exp, f"html: data-kpi=upside needs data-dir=\"{exp}\"")
    bad = [t for a_, t in tagged(page, "data-dir") if text_dir(t) and text_dir(t) != a_["data-dir"]]
    c.ok(not bad, f"html: signed figures with the wrong data-dir: {', '.join(bad[:5])}")


def check_generation_meta(c, page, a):
    """Verify report footer displays Primary Agent model and effort matching analysis['generation']."""
    m = re.search(r"<footer\b[^>]*>.*?</footer>", page, re.S)
    if not c.ok(m is not None, "html: <footer> element missing for generation metadata"):
        return
    footer = m.group(0)
    gen = a.get("generation") if isinstance(a.get("generation"), dict) else {}
    for field in ("model", "effort"):
        got_raw = text_of(footer, "data-meta", field)
        got = html.unescape(got_raw) if got_raw is not None else None
        expected = str(gen.get(field) or "").strip()
        if expected:
            c.ok(
                got == expected,
                f"html: footer data-meta={field} shows {got!r}, expected {expected!r}",
            )
        else:
            c.ok(bool(got), f"html: footer data-meta={field} missing or empty")


def check_portal(c, root, rel, x, d, a):
    index = (root / "index.html").read_text(encoding="utf-8")
    readme = (root / "README.md").read_text(encoding="utf-8")
    cards = [k for k in re.findall(r'<article class="artifact-card".*?</article>', index, re.S) if rel in k]
    if c.ok(len(cards) == 1, f"portal: {len(cards)} index.html cards link the report, expected 1"):
        card = cards[0]
        for needle in ('data-category="equity"', f'<span class="artifact-date">{d["asof"]}</span>',
                       f"NT$ {dv.fmt_price(x['base']['target'])}", dv.fmt_pct(x["base"]["upside_pct"]),
                       x["rating_zh"], rr_card(x["rr_pullback"]), "aria-label="):
            c.ok(needle in card, f"portal: card lacks {needle!r}")
        gen = a.get("generation") if isinstance(a.get("generation"), dict) else {}
        for field in ("model", "effort"):
            got = text_of(card, "data-meta", field)
            expected = str(gen.get(field) or "").strip()
            c.ok(got is not None and (not expected or html.unescape(got) == expected),
                 f"portal: card data-meta={field} shows {got!r}, expected {expected!r}")
        for r in relative_refs(card):
            c.ok((root / r).exists(), f"links: card link {r} does not exist")
    rows = [ln for ln in readme.splitlines() if ln.startswith("|") and rel in ln]
    if c.ok(len(rows) == 1, f"portal: {len(rows)} README rows link the report, expected 1"):
        c.ok("View Online" in rows[0], "portal: README row lacks View Online")
        for target in re.findall(r"\]\((\./[^)]+)\)", rows[0]):
            c.ok((root / target).exists(), f"links: README link {target} does not exist")


def rr_card(v):
    """Card telemetry text for the pullback R:R."""
    return dv.fmt_rr(v) if v is None else f"{dv.fmt_rr(v)} : 1"


def find_root(start):
    for p in [start, *start.parents]:
        if (p / "index.html").exists():
            return p
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("work", type=Path)
    ap.add_argument("--root", type=Path, default=None)
    args = ap.parse_args(argv)
    work = args.work.resolve()
    data_files = sorted(work.glob("data_*.json"))
    if len(data_files) != 1:
        print(f"expected one data_*.json in {work}, found {len(data_files)}", file=sys.stderr)
        return 1
    code = data_files[0].stem.split("_", 1)[1]
    root = (args.root or find_root(work))
    if root is None:
        print("repo root with index.html not found; pass --root", file=sys.stderr)
        return 1
    root = root.resolve()
    d, a = dv.load_work(work, code)
    x = dv.derive(d, a)
    rel = dv.report_relpath(d, a)
    report = root / rel
    c = Check()
    check_data(c, d)
    check_analysis(c, d, a, x)
    page = report.read_text(encoding="utf-8") if report.exists() else None
    check_research(c, work, code, a, page)
    check_review(c, work, code)
    check_generator(c, work)
    if c.ok(page is not None, f"html: report {rel} does not exist"):
        check_calculations(c, page, x)
        check_structure(c, page, d, x, a)
        check_generation_meta(c, page, a)
        check_market_colours(c, page, d, x)
        check_reserved_hues(c, page)
        for r in relative_refs(page):
            c.ok((report.parent / r).exists(), f"links: report link {r} does not exist")
    check_portal(c, root, rel, x, d, a)
    for f in c.failures:
        print(f"FAIL {f}")
    print(f"{c.count - len(c.failures)}/{c.count} checks passed for {rel}")
    return 1 if c.failures else 0


if __name__ == "__main__":
    sys.exit(main())
