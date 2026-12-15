"""Owner-side Lite file path and entitlement contract. No accounts or network."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/rainmojo-so-lite/scripts"))
import so_work as work


class Files(unittest.TestCase):
    def test_scope(self):
        cap = work.capabilities()
        self.assertEqual(cap["edition"],"lite")
        self.assertEqual(cap["wordpress"],"draft_only")
        self.assertEqual(cap["modes"],["file"])
        self.assertFalse(work.verify(work.ROOT,work.FILES))
        for name in ("so_store","so_watch","so_google_auth","so_extend_index","so_local","so_site_online"):
            self.assertFalse((work.ROOT/(name+".py")).exists())
        for name in ("catalog_live","bing_read","plan","local","git_draft","so_score"):
            with self.assertRaises(ValueError):
                work.run(dict(edition="full",op=name))
        with self.assertRaises(ValueError):
            work.run(dict(op="gsc",mode="api"))

    def test_files(self):
        origin="https://demo.example/"
        with patch("socket.socket.connect", side_effect=AssertionError("network")):
            response=work.run(dict(op="gsc",workspace_id="local",site_id="site",property=origin,
                                   start="2026-06-01",end="2026-06-01",
                                   rows=[dict(date="2026-06-01",clicks=1,impressions=4)],
                                   total=dict(clicks=1,impressions=4)))
            self.assertEqual(response["calls"],0)
            self.assertEqual(response["status"],"measured")
            request=dict(op="crawl",workspace_id="team",site=origin,seeds=[origin],pages={origin:"<title>ชา</title>"})
            actual=work.run(request)
            self.assertEqual(len(actual["pages"]),1)
            self.assertTrue(work.run(dict(op="compare",before=actual,after=actual))["events"])
            self.assertEqual(work.run(dict(op="prototype",baseline_pass=True))["status"],"KEEP")
            self.assertEqual(work.run(dict(op="overlap",rows=[]))["status"],"partial")
            self.assertEqual(work.run(dict(op="catalog",store="demo",rows=[]))["rows"],[])
            self.assertEqual(work.run(dict(op="wp_draft",site=origin,before={},fields={"title":"Test"}))["draft"]["status"],"draft")


if __name__=="__main__":
    unittest.main()
