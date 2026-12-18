# KO overlay: static-catalog Korean search on a temp copy of the official 2.4.0 game DB (reads, time, agreement).
"""R02/R06 on real data: StaticCatalogController.search for Korean queries over the official 2.4.0 game DB.

The DB is the shared temporary copy from tests/test_display_support.py (the original is never opened); the KO layer
is switched on in setUpModule and off in tearDownModule like the test_display_* suites.  Providers are built as the
reviewer's corr_search_timing.py did (role_catalog=None, the ko-KR catalog).

* the controller's provider reads return exactly what StaticCatalogService.search returns for the same term;
* a Korean search reads each term once per provider (never pages through rows), the global one within the time
  budget, and stays near the Chinese baseline;
* paging reuses the merged rows;
* in the character domain every character whose Korean name matches a choseong query is found (the characters
  page shows the same names).

Run ``python -B tests/test_search_catalog_db.py --measure`` (testenv, cwd overlay-240) for the timing table that
reports/search_report.json quotes.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sqlite3
import statistics
import sys
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
OVERLAY = HERE.parent
for entry in (str(HERE), str(OVERLAY)):
    if entry not in sys.path:
        sys.path.insert(0, entry)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import test_display_support as support  # noqa: E402

# The reviewer's query set (reports/review_tmp/corr_search_timing.py): the Chinese baseline and six Korean queries.
BASELINE = "攻击"
KOREAN = ("제로", "치명", "공격", "ㄱ", "ㅊ", "피해")
DOMAINS = ("", "skills", "effects", "sources")
_HANGUL = re.compile("[\U00001100-\U000011ff\U00003130-\U0000318f\U0000ac00-\U0000d7a3]")
_STATE: dict[str, object] = {}


def _available() -> bool:
    return support.OFFICIAL_GAME_DB.is_file() and support.PACK.is_file()


def _open() -> dict:
    """Providers and service over the temp DB copy (built once per process run of this module)."""
    if "service" in _STATE:
        return _STATE
    state = support.activate()
    db = Path(state["game_db"])
    manifest = db.with_name("manifest.json")
    if not manifest.is_file():
        shutil.copyfile(support.OFFICIAL_GAME_DB.with_name("manifest.json"), manifest)
    from src.features.static_catalog.dependencies import build_static_catalog_providers
    from src.services.static_catalog.service import StaticCatalogService

    providers = build_static_catalog_providers(db, role_catalog=None, text_catalog=state["catalog"])
    _STATE.update(db=db, providers=providers,
                  service=StaticCatalogService(static_database_path=db, providers=providers))
    return _STATE


def _close() -> None:
    for provider in _STATE.pop("providers", ()) or ():
        try:
            provider.close()
        except Exception:
            pass
    _STATE.clear()
    support.deactivate()


def setUpModule() -> None:
    if not _available():
        raise unittest.SkipTest("official 2.4.0 game DB or ko-KR pack not available")
    _open()


def tearDownModule() -> None:
    _close()


class _Counter:
    """Counts provider.search calls (instance attribute wrappers, removed on exit)."""

    def __init__(self, providers) -> None:
        self.providers = providers
        self.calls = 0

    def __enter__(self):
        for provider in self.providers:
            original = provider.search

            def counting(*args, _original=original, **kwargs):
                self.calls += 1
                return _original(*args, **kwargs)

            provider.search = counting
        return self

    def __exit__(self, *exc) -> None:
        for provider in self.providers:
            provider.__dict__.pop("search", None)


def _controller():
    from src.features.static_catalog.controller import StaticCatalogController

    controller = StaticCatalogController(_STATE["service"])
    controller.request  # frozen once, as the page does on refresh
    return controller


def _timed(domain: str, query: str, offset: int = 0, controller=None):
    """(seconds, provider calls, page, controller) for one search with a fresh controller (no cached merge)."""
    controller = controller or _controller()
    with _Counter(_STATE["providers"]) as counter:
        start = time.perf_counter()
        page = controller.search(domain_key=domain, query=query, offset=offset)
        seconds = time.perf_counter() - start
    return seconds, counter.calls, page, controller


def _state(controller, domain: str, query: str):
    from src.features.static_catalog.contracts import GLOBAL_DOMAIN_KEY

    return controller._ko_results[(domain or GLOBAL_DOMAIN_KEY, query, controller.request)]


class ProviderReadTests(unittest.TestCase):
    def test_provider_reads_equal_the_service(self) -> None:
        from src.features.static_catalog.contracts import GLOBAL_DOMAIN_KEY

        controller = _controller()
        service = _STATE["service"]
        for domain in (GLOBAL_DOMAIN_KEY, "skills", "effects", "character", "fork", "monsters", "coverage"):
            fetch = controller._ko_provider_fetch(controller.request, domain)
            self.assertIsNotNone(fetch, domain)  # 2.4.0's StaticCatalogService internals are present
            for term in ("攻击", "伤害", "零", " 暴击 "):
                for offset, limit in ((0, 50), (50, 50), (0, 100)):
                    with self.subTest(domain=domain, term=term, offset=offset, limit=limit):
                        self.assertEqual(
                            fetch(term, offset, limit),
                            service.search(controller.request, domain_key=domain, query=term, offset=offset,
                                           limit=limit),
                        )

    def test_unknown_domain_raises_upstreams_error(self) -> None:
        from src.services.static_catalog.service import StaticCatalogServiceError

        controller = _controller()
        self.assertIsNone(controller._ko_provider_fetch(controller.request, "no_such_domain"))
        with self.assertRaises(StaticCatalogServiceError):
            controller.search(domain_key="no_such_domain", query="공격", offset=0)

    def test_the_game_database_holds_no_hangul(self) -> None:
        """Why catalog_terms puts the Korean query last: no text value of the 2.4.0 game DB contains Hangul."""
        connection = sqlite3.connect(f"file:{_STATE['db']}?mode=ro", uri=True)
        connection.text_factory = lambda raw: raw.decode("utf-8", "replace")
        try:
            tables = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            found, values = [], 0
            for table in tables:
                columns = [row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')]
                for column in columns:
                    for (value,) in connection.execute(
                            f'SELECT "{column}" FROM "{table}" WHERE typeof("{column}") = \'text\''):
                        values += 1
                        if _HANGUL.search(value):
                            found.append(f"{table}.{column}")
                            break
        finally:
            connection.close()
        self.assertGreater(values, 100_000)
        self.assertEqual(found, [])


class TimingTests(unittest.TestCase):
    """The reviewer's queries: one read per provider per kept term, near the Chinese baseline."""

    def test_reads_per_search_do_not_grow_with_the_rows(self) -> None:
        providers = len(_STATE["providers"])
        for domain in DOMAINS:
            for query in KOREAN:
                with self.subTest(domain=domain or "all", query=query):
                    _seconds, calls, page, controller = _timed(domain, query)
                    kept = len(_state(controller, domain, query).terms)
                    self.assertGreaterEqual(kept, 1)
                    self.assertEqual(calls, kept * (providers if not domain else 1))
                    self.assertLessEqual(len(page.items), 50)

    def test_korean_queries_stay_near_the_chinese_baseline(self) -> None:
        # Best of two fresh runs each (other processes share this machine); the old code took 1.6-4.2 s globally.
        baseline = min(_timed("", BASELINE)[0] for _ in range(2))
        for domain in DOMAINS:
            for query in KOREAN:
                with self.subTest(domain=domain or "all", query=query):
                    seconds = min(_timed(domain, query)[0] for _ in range(2))
                    self.assertLess(seconds, max(1.0, 2.5 * baseline), f"baseline {baseline:.3f} s")

    def test_paging_reuses_the_merge(self) -> None:
        providers = len(_STATE["providers"])
        _seconds, _calls, first, controller = _timed("", "공격")  # 攻击 alone has 255 rows
        self.assertGreater(first.total, 100)
        _seconds, calls, second, _controller_again = _timed("", "공격", 50, controller)
        self.assertLessEqual(calls, providers)  # one global read for the next 50 rows, nothing recomputed
        self.assertEqual(len(second.items), 50)
        self.assertFalse({(item.domain_key, item.record_id) for item in first.items}
                         & {(item.domain_key, item.record_id) for item in second.items})
        _seconds, calls, again, _controller_again = _timed("", "공격", 0, controller)
        self.assertEqual(calls, 0)
        self.assertEqual(again.items, first.items)


class DomainAgreementTests(unittest.TestCase):
    """R06: a domain search reads its own names first, so it finds what the domain page shows."""

    def test_character_domain_finds_every_matching_character(self) -> None:
        from src import i18n_search

        service = _STATE["service"]
        controller = _controller()
        titles, offset = set(), 0
        while True:
            page = service.search(controller.request, domain_key="character", query="", offset=offset, limit=100)
            titles |= {item.title for item in page.items}
            offset += len(page.items)
            if not page.items or offset >= page.total:
                break
        self.assertGreater(len(titles), 10)
        for query in ("ㄱ", "ㅇ", "ㅅ", "ㄴ", "ㅈ", "ㄹㄹ"):
            with self.subTest(query=query):
                expected = {title for title in titles if i18n_search.matches(title, query)}
                found, offset = set(), 0
                while True:
                    page = controller.search(domain_key="character", query=query, offset=offset)
                    found |= {item.title for item in page.items}
                    offset += controller.PAGE_SIZE
                    if offset >= page.total:
                        break
                self.assertLessEqual(expected, found)


def measure(rounds: int = 3) -> dict:
    """Median seconds and provider reads of the reviewer's queries (first page, fresh controller), plus page 2."""
    _open()
    try:
        providers = len(_STATE["providers"])
        report: dict[str, dict] = {}
        for domain in DOMAINS:
            for query in (BASELINE, *KOREAN):
                runs = [_timed(domain, query) for _ in range(rounds)]
                seconds, calls, page, controller = runs[-1]
                row = {
                    "seconds": round(statistics.median(run[0] for run in runs), 3),
                    "provider_reads": calls,
                    "total": page.total,
                    "items": len(page.items),
                }
                if query != BASELINE:
                    merged = _state(controller, domain, query)
                    row["terms_read"] = len(merged.terms)
                    row["terms_left_by_budget"] = len(merged.dropped)
                if page.total > 50:
                    paged = [_timed(domain, query, 50, controller) for _ in range(1)]
                    row["page2_seconds"] = round(paged[0][0], 3)
                    row["page2_provider_reads"] = paged[0][1]
                report[f"{domain or 'all'}:{query}"] = row
        return {"providers": providers, "rounds": rounds, "queries": report}
    finally:
        _close()


if __name__ == "__main__":
    if "--measure" in sys.argv:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
        print(json.dumps(measure(), ensure_ascii=False, indent=1))
    else:
        unittest.main()
