"""Opt-in tests against a running Zotero; set ZOTERO_LIVE=1 to run them."""

from __future__ import annotations

import dataclasses
import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from zotero_fulltext.client import ZoteroClient
from zotero_fulltext.config import Settings
from zotero_fulltext.service import ZoteroFulltextService

LIVE = os.getenv("ZOTERO_LIVE") == "1"
SEARCH_QUERY = os.getenv("ZOTERO_LIVE_QUERY", "protein")

# Each child process runs two searches on threads sharing one client.
CHILD_SCRIPT = """
import sys
from concurrent.futures import ThreadPoolExecutor
from zotero_fulltext.client import ZoteroClient
from zotero_fulltext.config import Settings
client = ZoteroClient(Settings.from_env())
with ThreadPoolExecutor(2) as pool:
    list(pool.map(lambda i: client.search_items(f"{sys.argv[1]} {i}"), range(2)))
"""


def search_once(client: ZoteroClient, index: int) -> None:
    """Run one quick search with a distinct query so Zotero cannot reuse a result.

    Args:
        client: Client shared across threads.
        index: Suffix that makes the query unique.
    """
    client.search_items(f"{SEARCH_QUERY} {index}")


@unittest.skipUnless(LIVE, "set ZOTERO_LIVE=1 to run against a running Zotero")
class LiveToolsTest(unittest.TestCase):
    service: ZoteroFulltextService
    citekey: str

    @classmethod
    def setUpClass(cls) -> None:
        cls._cache = tempfile.TemporaryDirectory()
        settings = dataclasses.replace(Settings.from_env(), cache_dir=Path(cls._cache.name))
        cls.service = ZoteroFulltextService(settings)
        results = cls.service.search(SEARCH_QUERY)["results"]
        with_text = [r for r in results if r.get("has_fulltext")]
        if not with_text:
            raise unittest.SkipTest(f"no item with fulltext matches {SEARCH_QUERY!r}")
        cls.citekey = with_text[0]["citekey"]

    @classmethod
    def tearDownClass(cls) -> None:
        cls._cache.cleanup()

    def test_lookup_finds_search_hit(self) -> None:
        self.assertTrue(self.service.lookup(self.citekey)["found"])

    def test_collections_lists_library(self) -> None:
        self.assertIn("collections", self.service.collections())

    def test_fulltext_returns_paragraphs(self) -> None:
        self.assertTrue(self.service.fulltext(self.citekey, limit=3)["paragraphs"])

    def test_fulltext_search_runs(self) -> None:
        self.assertIn("matches", self.service.fulltext_search(self.citekey, SEARCH_QUERY))


@unittest.skipUnless(LIVE, "set ZOTERO_LIVE=1 to run against a running Zotero")
class LiveConcurrencyTest(unittest.TestCase):
    def test_parallel_searches_in_one_process_succeed(self) -> None:
        client = ZoteroClient(Settings.from_env())
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(lambda i: search_once(client, i), range(8)))

    def test_parallel_searches_across_processes_succeed(self) -> None:
        children = [
            subprocess.Popen([sys.executable, "-c", CHILD_SCRIPT, f"{SEARCH_QUERY} p{i}"])
            for i in range(6)
        ]
        exit_codes = [child.wait(timeout=120) for child in children]
        self.assertEqual(exit_codes, [0] * 6)


if __name__ == "__main__":
    unittest.main()
