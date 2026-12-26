import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import run
import workspace as ws
from finder import match, queries
from sources.samples import Sample
from sources.youtube import Reader
from store import Store
from tests.test_base import NOW
from tests.test_finder import channel


class SearchControls(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for name in ("settings.toml", "channels.toml"):
            (root / name).write_bytes((run.ROOT / name).read_bytes())
        p = patch("run.ROOT", root)
        p.start()
        self.addCleanup(p.stop)
        self.original = run.settings_path().read_bytes()

    def test_replaces_all_examples(self):
        values = {
            "keywords": "pottery, pottery wheel, POTTERY",
            "keyword_hits": "3",
            "uploads_per_channel": "12",
            "searches_per_day": "4",
        }
        ws.save_search("art", values)
        ws.edit(self.original, ws.searches()["art"])
        cfg = run.settings()[0]["finder"]
        self.assertEqual(queries(cfg, ["en"]), [("en", "pottery"), ("en", "pottery wheel")])
        c = channel()
        self.assertFalse(match(c.videos[0], c, cfg)[0])
        c.videos[0].title = "Try pottery today"
        self.assertEqual(match(c.videos[0], c, cfg)[1], "pottery")
        self.assertNotIn("pottery", ws.brief())
        self.assertTrue(ws.run_trial().receipt["passed"])
        self.assertEqual(len(ws.run_trial().picks), 0)
        ws.edit(
            run.settings_path().read_bytes(),
            ws.filters(__import__("tomllib").loads(self.original.decode())["finder"]),
        )
        self.assertEqual(len(ws.run_trial().picks), 5)

    def test_limits_change_requests(self):
        ws.edit(
            self.original,
            dict(
                keywords="bitcoin, stocks",
                keyword_hits="3",
                uploads_per_channel="12",
                searches_per_day="1",
            ),
        )
        cfg, rules = run.settings()
        calls = []

        def fake(name, params):
            calls.append((name, params))
            return Sample(NOW)(name, params)

        db = Store()
        self.addCleanup(db.close)
        r = Reader(fake, db, cfg["finder"], NOW)
        r.collect({}, rules, ["en"])
        self.assertEqual([p["maxResults"] for n, p in calls if n == "search"], [3])
        self.assertEqual([p["maxResults"] for n, p in calls if n == "playlistItems"], [12] * 3)
        self.assertEqual(r.reviewed, 36)

    def test_invalid_limits_never_written(self):
        for key, value in [
            ("keywords", " , "),
            ("uploads_per_channel", "9"),
            ("keyword_hits", "51"),
            ("searches_per_day", "31"),
        ]:
            with self.assertRaises(ws.SettingsError):
                ws.edit(self.original, {key: value})
        self.assertFalse((run.ROOT / "data").exists())

    def test_mixed_creator_can_match_a_custom_search(self):
        from finder import status

        cfg, rules = run.settings()
        c = channel(hits=0)
        c.videos[0].title = "A pottery wheel tutorial"
        self.assertEqual(
            status(c, False, rules, dict(cfg["finder"], keywords=["pottery"]), NOW), "active"
        )
        self.assertEqual(
            status(c, False, rules, dict(cfg["finder"], keywords=["travel"]), NOW), "dropped"
        )

    def test_legacy_settings_get_new_keys_without_reset(self):
        orig = "\n".join(
            line
            for line in self.original.decode().splitlines()
            if not line.startswith(("keywords =", "keyword_hits =", "uploads_per_channel ="))
        ).encode()
        run.settings_path().write_bytes(orig)
        ws.edit(orig, {"keywords": "food", "keyword_hits": "8", "uploads_per_channel": "16"})
        cfg = run.settings()[0]["finder"]
        self.assertEqual(cfg["keyword_hits"], 8)
        self.assertEqual(cfg["keywords"], ["food"])
        self.assertEqual(cfg["send_at"], "08:00")
