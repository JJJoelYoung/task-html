"""Unit tests for shared.py, the bridge to tw-equity-report's definitions (no network)."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shared  # noqa: E402
from helpers import price_rows  # noqa: E402


class TrendGate(unittest.TestCase):
    def test_trend_gate_rising_passes(self):
        m, t = shared.trend_gate(price_rows([100 + i for i in range(80)]))
        self.assertTrue(t["checked"] and t["ok"])

    def test_trend_gate_falling_fails(self):
        m, t = shared.trend_gate(price_rows([200 - i for i in range(80)]))
        self.assertFalse(t["ok"])


class ModuleClashes(unittest.TestCase):          # a same-named report module would silently replace a screener one
    def test_a_shared_name_is_reported(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            for folder, names in ((a, ("render.py", "score.py", "notes.txt")), (b, ("render.py", "fetch.py"))):
                for name in names:
                    (Path(folder) / name).write_text("", encoding="utf-8")
            self.assertEqual(shared.module_clashes(Path(a), Path(b)), ["render"])

    def test_the_two_skills_share_no_module_name(self):
        self.assertEqual(shared.module_clashes(shared.SCREENER_SCRIPTS, shared.REPORT_SCRIPTS), [])


if __name__ == "__main__":
    unittest.main()
