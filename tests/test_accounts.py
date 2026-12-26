import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import accounts as a

CSV = "post,utc,views\nprivate-post,2025-02-01 12:00,500\nprivate-post,2025-02-01 09:00,200\nprivate-post,2025-02-01 13:00,750\n"


class Accounts(unittest.TestCase):
    def setUp(self):
        self.items = []
        self.profile = a.add(self.items, "TikTok", "@myname")
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)

    def test_data_separation(self):
        for site in ("Instagram", "YouTube", "Vimeo"):
            a.add(self.items, site, "myname")
        a.add(self.items, "TikTok", "another")
        with self.assertRaises(a.Invalid):
            a.add(self.items, "tiktok", "MYNAME")
        for bad in ("https://site.example", "a@b.org", "user:pass", "", "@@abc"):
            with self.assertRaises(a.Invalid):
                a.add(self.items, "Instagram", bad)
        a.import_rows(self.profile, CSV)
        self.assertEqual(self.items[1]["posts"], {})
        self.assertEqual(a.speeds(self.profile["posts"]["private-post"]), [100, 250])
        report = a.brief(self.profile)
        for token in ("private", "myname", "2025", "TikTok"):
            self.assertNotIn(token, report)
        self.assertEqual(json.loads(report)["posts"][0]["views"], [200, 500, 750])

    def test_bad_import_atomic(self):
        for bad in (
            "=x,2025-02-01 12:00,1",
            "x,2025-02-01 12:00,-1",
            "x,,",
            "private-post,2025-02-01 13:00,18",
            "x,2099-02-01 12:00,1",
            "x,2025-02-01 12:00,1,token",
        ):
            with self.assertRaises(a.Invalid):
                a.import_rows(self.profile, CSV + bad)
            self.assertEqual(self.profile["posts"], {})
        self.assertEqual(a.import_rows(self.profile, CSV), 3)
        self.assertEqual(a.import_rows(self.profile, CSV), 0)

    @unittest.skipUnless(sys.platform == "win32", "Windows protection")
    def test_encrypted_roundtrip_and_stale_write(self):
        a.import_rows(self.profile, CSV)
        vault = a.Vault(self.folder)
        stale = a.Vault(self.folder)
        vault.save(self.items)
        self.assertNotIn(b"myname", vault.path.read_bytes())
        self.assertEqual(a.Vault(self.folder).items, self.items)
        with self.assertRaises(a.Invalid):
            stale.save([])
        with patch("accounts.protect", side_effect=OSError):
            with self.assertRaises(OSError):
                vault.save([])
        self.assertEqual(a.Vault(self.folder).items, self.items)
        vault.save([])
        self.assertEqual(a.Vault(self.folder).items, [])
        vault.path.write_bytes(b"damaged")
        with self.assertRaises((OSError, a.Invalid)):
            a.Vault(self.folder)

    def test_account_insights_use_real_intervals(self):
        for key, views in [("A", 50), ("B", 60), ("C", 10), ("D", 300)]:
            for h, v in [(9, 10), (10, 30), (11, 30 + views)]:
                a.observe(self.profile, key, f"2025-03-01 {h:02}:00", str(v))
        tips = a.insights(self.profile)
        self.assertEqual(tips["fastest_post"], 4)
        self.assertEqual(tips["pace_vs_others"], 6)
        self.assertEqual(tips["accelerating"], [1, 2, 4])
        self.assertEqual(tips["slowing"], [3])
        self.assertEqual(json.loads(a.brief(self.profile))["comparison"], tips)
        self.assertEqual(a.insights({"posts": {}})["fastest_post"], None)
