"""Retention rules for the raw cache, applied after each live run.

A rerun of any of the last KEEP_WEEKS weeks keeps every input it reads: its 270-date panel, the forward.csv dates
the forward returns price, its current-state copies and deep metrics, the MOPS copies its cutoff selects, and the
corporate-action months its panel reaches. Sources without a rule here are never touched.
"""

import shutil
from datetime import date, timedelta
from pathlib import Path

import corporate as corp
import snapshots as sn
from exchange import ASOF_TABLES
from mops import CB_PRICE_SOURCE, INCOME_BOARDS, REVENUE_FILES
from universe import ISIN_MODES

KEEP_WEEKS = 13
DAILY = tuple(source for source, _, _ in ASOF_TABLES)
CURRENT = tuple(f"isin{mode}" for mode in ISIN_MODES) + tuple(sn.OPENAPI) + tuple(sn.OPTIONAL)
MOPS = (tuple(f"rev_{board}_{kind}" for board, kind in REVENUE_FILES)
        + tuple(f"inc_{board}" for board in INCOME_BOARDS) + (CB_PRICE_SOURCE,))


def _keys(folder):
    """The cache keys under one source folder, sorted."""
    return sorted(p.stem for p in folder.glob("*.gz")) if folder.is_dir() else []


def _month_end(key):
    y, m = int(key[:4]), int(key[5:7])
    return (date(y + m // 12, m % 12 + 1, 1) - timedelta(days=1)).isoformat()


def prune(root, asof, forward_dates, panel_dates=270):
    """Delete what no rerun of the last KEEP_WEEKS weeks reads; return (files removed, bytes removed).

    - Daily tables: the newest panel_dates + 5 × KEEP_WEEKS keys on or before `asof` per source, plus every
      `forward_dates` key.
    - Current-state copies and `finmind/{asof}/` folders: those from the last 7 × KEEP_WEEKS days.
    - MOPS pages, CB conversion prices included: per page, the copies fetched since that boundary plus the
      newest copy before it.
    - Corporate-action months: a final month that ended before the oldest kept daily date goes; a partial one stays.
    """
    root = Path(root)
    raw, doomed = root / "raw", []
    forward, keep_n = set(forward_dates), panel_dates + 5 * KEEP_WEEKS
    oldest = None
    for source in DAILY:
        keys = _keys(raw / source)
        window = [k for k in keys if k <= asof][-keep_n:]
        if not window:
            continue
        oldest = min(oldest or window[0], window[0])
        doomed += [raw / source / f"{k}.gz" for k in keys if k < window[0] and k not in forward]

    boundary = (date.fromisoformat(asof) - timedelta(days=7 * KEEP_WEEKS)).isoformat()
    for source in CURRENT:
        doomed += [raw / source / f"{k}.gz" for k in _keys(raw / source) if k[:10] < boundary]
    finmind = root / "finmind"
    folders = [d for d in finmind.iterdir() if d.is_dir() and d.name < boundary] if finmind.is_dir() else []

    for source in MOPS:
        pages = {}
        for k in _keys(raw / source):
            page, _, fetched = k.partition("@")
            pages.setdefault(page, []).append((fetched, k))
        for copies in pages.values():
            before = sorted(c for c in copies if c[0] < boundary)
            doomed += [raw / source / f"{k}.gz" for _, k in before[:-1]]

    if oldest:
        for source in corp.SOURCES:
            doomed += [raw / source / f"{k}.gz" for k in _keys(raw / source)
                       if not k.endswith("-partial") and _month_end(k) < oldest]

    files = sum((list(d.rglob("*")) for d in folders), list(doomed))
    files = [p for p in files if p.is_file()]
    removed = sum(p.stat().st_size for p in files)
    for p in doomed:
        p.unlink()
    for d in folders:
        shutil.rmtree(d)
    return len(files), removed
