"""Unit tests for prune.py on a temporary cache root (no network)."""

import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from prune import KEEP_WEEKS, prune  # noqa: E402

ASOF = "2026-11-27"


def weekdays_to(end, n):
    """The n weekdays ending on `end`, oldest first."""
    out, d = [], date.fromisoformat(end)
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return out[::-1]


class Prune(unittest.TestCase):         # known issue M19: the raw cache grew 5-8 MB a week with nothing pruning it
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def put(self, rel, size=10):
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"x" * size)

    def files(self):
        return {p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()}

    def test_prune_keeps_every_kept_weeks_inputs(self):
        self.assertEqual(KEEP_WEEKS, 13)
        days = weekdays_to(ASOF, 80)       # with panel_dates=10, the newest 10 + 5 × 13 = 75 dates are kept
        for d in days:
            self.put(f"raw/twse_quotes/{d}.gz")
        for d in days[-3:]:
            self.put(f"raw/twse_t86/{d}.gz")
        self.put(f"raw/tpex_per/{ASOF}.gz")
        # current-state copies and deep metrics: the boundary is 91 days before asof, 2026-08-28
        for rel in ("raw/isin2/2026-08-27.gz", "raw/isin2/2026-08-28.gz", "raw/isin2/2026-11-28.gz",
                    "raw/notice/2026-08-27.gz", "raw/convertibles/2026-08-28.gz",
                    "finmind/2026-08-27/2330.json", "finmind/2026-08-28/2330.json"):
            self.put(rel)
        # MOPS: the copies since the boundary, plus the newest one before it; a legacy copy is the oldest
        for key in ("2026-05", "2026-05@2026-06-10", "2026-05@2026-08-27", "2026-05@2026-08-28",
                    "2026-05@2026-11-28", "2025-01"):
            self.put(f"raw/rev_sii_0/{key}.gz")
        self.put("raw/inc_otc/2026-Q2@2026-08-20.gz")
        # corporate months: the oldest kept date is days[5], 2026-08-17, so July ended before it
        for key in ("2026-07", "2026-08", "2026-07-partial", "2026-11-partial"):
            self.put(f"raw/twse_twtauu/{key}.gz")
        self.put("raw/unknown_source/2020-01-01.gz")             # a source without a rule is left alone
        before = self.files()

        prune(self.root, ASOF, [days[1], "2026-11-20"], panel_dates=10)

        self.assertEqual(days[5], "2026-08-17")
        self.assertEqual(before - self.files(), {
            *(f"raw/twse_quotes/{d}.gz" for d in (days[0], days[2], days[3], days[4])),
            "raw/isin2/2026-08-27.gz", "raw/notice/2026-08-27.gz", "finmind/2026-08-27/2330.json",
            "raw/rev_sii_0/2026-05.gz", "raw/rev_sii_0/2026-05@2026-06-10.gz", "raw/twse_twtauu/2026-07.gz"})
        self.assertFalse((self.root / "finmind" / "2026-08-27").exists())

    def test_prune_keeps_conversion_prices_like_mops_pages(self):     # known issue M23: one copy per fetch date
        for key in ("99332@2026-06-10", "99332@2026-08-27", "99332@2026-11-28", "25283@2026-05-01"):
            self.put(f"raw/cb_price/{key}.gz")
        prune(self.root, ASOF, [])
        self.assertEqual({p for p in self.files() if p.startswith("raw/cb_price/")},
                         {"raw/cb_price/99332@2026-08-27.gz", "raw/cb_price/99332@2026-11-28.gz",
                          "raw/cb_price/25283@2026-05-01.gz"})

    def test_prune_reports_files_and_bytes(self):
        self.put("raw/isin2/2026-01-02.gz", 300)
        self.put("finmind/2026-01-02/2330.json", 200)
        self.put("finmind/2026-01-02/2454.json", 100)
        self.put(f"raw/isin2/{ASOF}.gz", 50)
        self.assertEqual(prune(self.root, ASOF, []), (3, 600))
        self.assertEqual(prune(self.root, ASOF, []), (0, 0))

    def test_prune_on_a_missing_root_removes_nothing(self):
        self.assertEqual(prune(self.root / "absent", ASOF, []), (0, 0))


if __name__ == "__main__":
    unittest.main()
