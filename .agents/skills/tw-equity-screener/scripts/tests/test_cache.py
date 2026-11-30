"""Unit tests for cache.py with a scripted opener and a temporary cache root (no network)."""

import http.client
import os
import ssl
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cache import Fetcher, NoDataError, cache_root, open_url  # noqa: E402

URL = "https://example.test/table"
UA = "Mozilla/5.0 (compatible; tw-equity-screener)"


def has_table(text):
    return "<table" in text


class ReadFailure:
    """An outcome whose connection opens but whose body read raises `exc`."""

    def __init__(self, exc):
        self.exc = exc


class FakeResponse:
    def __init__(self, body):
        self._body = body

    def read(self):
        if isinstance(self._body, ReadFailure):
            raise self._body.exc
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeOpener:
    """Plays scripted outcomes in order (the last one repeats): bytes to return, an exception to raise, or a
    ReadFailure."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.requests = []

    def __call__(self, request, timeout):
        self.requests.append((request, timeout))
        out = self.outcomes.pop(0) if len(self.outcomes) > 1 else self.outcomes[0]
        if isinstance(out, BaseException):
            raise out
        return FakeResponse(out)


def http_error(code):
    return urllib.error.HTTPError(URL, code, "status", hdrs=None, fp=None)


class FetcherTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.sleeps = []

    def fetcher(self, opener, pause_s=0):
        return Fetcher(root=self.root, pause_s=pause_s, opener=opener, sleep=self.sleeps.append)

    def get(self, f, key="2026-11-20", **kw):
        return f.get("src", key, URL, encoding="utf-8", validate=has_table, **kw)

    def test_cache_hit_skips_network(self):
        opener = FakeOpener(b"<table>ok</table>")
        f = self.fetcher(opener)
        self.assertEqual(self.get(f), "<table>ok</table>")
        self.assertEqual(self.get(f), "<table>ok</table>")
        self.assertEqual(f.network_calls, 1)
        request, timeout = opener.requests[0]
        self.assertEqual((request.get_method(), timeout, request.get_header("User-agent")), ("GET", 60, UA))

    def test_no_data_not_cached(self):
        opener = FakeOpener(b"holiday: no table")
        f = self.fetcher(opener)
        with self.assertRaises(NoDataError):
            self.get(f)
        self.assertFalse(f.has("src", "2026-11-20"))
        with self.assertRaises(NoDataError):
            self.get(f)
        self.assertEqual(len(opener.requests), 2)

    def test_retry_backoff_then_success(self):
        down = urllib.error.URLError("down")
        f = self.fetcher(FakeOpener(down, down, b"<table>ok</table>"))
        self.assertEqual(self.get(f), "<table>ok</table>")
        self.assertEqual(self.sleeps, [10, 30])

    def test_retry_gives_up_after_three_waits(self):
        opener = FakeOpener(TimeoutError("slow"))
        f = self.fetcher(opener)
        with self.assertRaises(TimeoutError):
            self.get(f)
        self.assertEqual((self.sleeps, len(opener.requests)), ([10, 30, 90], 4))

    def test_network_error_names_the_page(self):     # known issue M24: run.main prints the note
        f = self.fetcher(FakeOpener(TimeoutError("slow")))
        with self.assertRaises(TimeoutError) as caught:
            self.get(f)
        self.assertEqual(caught.exception.__notes__, [f"src/2026-11-20: {URL}"])

    def test_http_404_not_retried(self):
        opener = FakeOpener(http_error(404))
        f = self.fetcher(opener)
        with self.assertRaises(urllib.error.HTTPError):
            self.get(f)
        self.assertEqual((len(opener.requests), self.sleeps), (1, []))

    def test_http_503_retried(self):
        f = self.fetcher(FakeOpener(http_error(503), b"<table>ok</table>"))
        self.assertEqual(self.get(f), "<table>ok</table>")
        self.assertEqual(self.sleeps, [10])

    def test_read_errors_retried(self):              # a reset or a short body while reading once ended a backfill
        for exc in (ConnectionResetError(10054, "reset"), http.client.IncompleteRead(b"<ta", 100)):
            with self.subTest(exc=type(exc).__name__):
                self.sleeps.clear()
                f = self.fetcher(FakeOpener(ReadFailure(exc), b"<table>ok</table>"))
                self.assertEqual(self.get(f, key=type(exc).__name__), "<table>ok</table>")
                self.assertEqual(self.sleeps, [10])

    def test_undecodable_body_is_no_data(self):
        f = self.fetcher(FakeOpener(b"<table>\xff\xfe</table>"))
        with self.assertRaises(NoDataError):
            self.get(f)
        self.assertFalse(f.has("src", "2026-11-20"))

    def test_post_form_encoded(self):
        opener = FakeOpener(b"<table>ok</table>")
        self.get(self.fetcher(opener), form={"TYPEK": "sii", "season": "03"})
        request, _ = opener.requests[0]
        self.assertEqual((request.get_method(), request.data), ("POST", b"TYPEK=sii&season=03"))

    def test_refresh_bypasses_cache(self):
        opener = FakeOpener(b"<table>old</table>", b"<table>new</table>")
        f = self.fetcher(opener)
        self.get(f)
        self.assertEqual(self.get(f, refresh=True), "<table>new</table>")
        self.assertEqual(self.get(f), "<table>new</table>")
        self.assertEqual(f.network_calls, 2)

    def test_throttle_between_network_calls(self):
        f = self.fetcher(FakeOpener(b"<table>ok</table>"), pause_s=3)
        self.get(f, key="a")
        self.get(f, key="a")              # cache hit: no wait
        self.get(f, key="b")
        self.assertEqual(self.sleeps, [3])

    def test_keys_lists_cached_keys_sorted(self):        # known issue M15: copies are keyed by fetch date
        f = self.fetcher(FakeOpener(b"<table>ok</table>"))
        self.assertEqual(f.keys("src"), [])
        for key in ("2026-10@2026-11-23", "2026-10", "2026-09@2026-10-12"):
            self.get(f, key=key)
        (self.root / "raw" / "src" / "2026-11.gz.tmp").write_bytes(b"")     # an interrupted write is not a copy
        self.assertEqual(f.keys("src"), ["2026-09@2026-10-12", "2026-10", "2026-10@2026-11-23"])

    def test_cache_root_env_override(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"TW_SCREENER_CACHE": tmp}):
            self.assertEqual(cache_root(), Path(tmp))



class Tls(unittest.TestCase):
    def open(self, url):
        with mock.patch.object(urllib.request, "urlopen", return_value="response") as urlopen:
            self.assertEqual(open_url(urllib.request.Request(url), timeout=60), "response")
        (request,), kwargs = urlopen.call_args
        self.assertEqual((request.full_url, kwargs["timeout"]), (url, 60))
        return kwargs["context"]

    def test_mops_gets_its_one_extra_cipher(self):       # mopsov offers only AES256-GCM-SHA384 since 2026-11-30
        context = self.open("https://mopsov.twse.com.tw/mops/web/ajax_t163sb04")
        names = {c["name"] for c in context.get_ciphers()}
        default = {c["name"] for c in ssl.create_default_context().get_ciphers()}
        self.assertEqual(names - default, {"AES256-GCM-SHA384"})
        self.assertLessEqual(default, names)
        self.assertEqual((context.verify_mode, context.check_hostname), (ssl.CERT_REQUIRED, True))

    def test_other_hosts_keep_the_default_context(self):
        for url in ("https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX", "https://www.tpex.org.tw/openapi/v1/x",
                    "https://isin.twse.com.tw/isin/C_public.jsp?strMode=2"):
            self.assertIsNone(self.open(url), url)

    def test_fetcher_opens_through_open_url(self):
        self.assertIs(Fetcher(root=".").opener, open_url)


if __name__ == "__main__":
    unittest.main()
