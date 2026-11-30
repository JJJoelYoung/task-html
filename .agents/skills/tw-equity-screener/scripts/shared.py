"""The screener's only import bridge to tw-equity-report/scripts.

Every definition the two skills share (the trend filter, the 6-month median
revenue YoY, the shortlist deep metrics, the page-check helpers) is imported
from here, never re-implemented.

The report modules import one another by bare name, so their folder must be on
sys.path. A module name both folders hold would then resolve to one of them
silently, so any shared name stops the import instead.
"""

import sys
from pathlib import Path

SCREENER_SCRIPTS = Path(__file__).resolve().parent
REPORT_SCRIPTS = SCREENER_SCRIPTS.parents[1] / "tw-equity-report" / "scripts"


def module_clashes(a, b):
    """The module names that both folders define as top-level .py files."""
    return sorted({p.stem for p in Path(a).glob("*.py")} & {p.stem for p in Path(b).glob("*.py")})


_clashes = module_clashes(SCREENER_SCRIPTS, REPORT_SCRIPTS)
if _clashes:
    raise ImportError(f"tw-equity-screener and tw-equity-report both define {', '.join(_clashes)}; rename one side")
sys.path.insert(0, str(REPORT_SCRIPTS))

import check_report  # noqa: E402
import derive  # noqa: E402
import fetch  # noqa: E402
import finmind_client  # noqa: E402
import metrics as mt  # noqa: E402

fetch_build = fetch.build
finmind_fetch = finmind_client.fetch
QuotaError = finmind_client.QuotaError
NotPublishedError = fetch.NotPublishedError


def trend_gate(price_rows):
    """Return (price metrics, trend check) under tw-equity-report's trend filter."""
    m = mt.price_metrics(price_rows)[1]
    return m, derive.trend_check(m)
