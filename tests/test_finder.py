import tomllib
import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from finder import Channel, Video, pick, queries, select_channels, status
from run import deliver, report
from sources.samples import Sample, cid
from sources.youtube import Reader
from store import Store
from tests.test_base import NOW

ROOT = Path(__file__).resolve().parents[1]


def channel(n=0, count=10, hits=5, recent=3, subs=1000, offset=0):
    return Channel(
        cid(n),
        "News",
        subs,
        "en",
        [
            Video(
                f"{n:03}{i:08}",
                "Bitcoin" if i < hits else "sailing",
                NOW - timedelta(days=(i if i < recent else 30 + i) + offset),
                60,
                11000 - i,
            )
            for i in range(count)
        ],
    )


class Finder(unittest.TestCase):
    def setUp(self):
        self.cfg = tomllib.loads((ROOT / "settings.toml").read_text())["finder"]
        self.rules = {"keep": [], "block": []}
        self.db = Store()
        self.addCleanup(self.db.close)
        self.src = Sample(NOW)

    def make(self):
        reader = Reader(self.src, self.db, self.cfg, NOW)
        return report(reader, self.db, self.cfg, self.rules, ["en"], NOW)

    def test_boundaries(self):
        for count, hits, recent, expected in [
            (7, 5, 3, False),
            (8, 4, 3, True),
            (10, 4, 3, False),
            (10, 5, 2, False),
            (10, 5, 3, True),
        ]:
            c = channel(count=count, hits=hits, recent=recent)
            self.assertEqual(status(c, False, self.rules, self.cfg, NOW) == "active", expected)
        for hits, offset, expected in [(3, 29, "active"), (3, 30, "dropped"), (2, 0, "dropped")]:
            self.assertEqual(
                status(channel(hits=hits, offset=offset), True, self.rules, self.cfg, NOW), expected
            )
        self.rules["keep"] = [cid(0)]
        self.assertEqual(status(channel(count=0), True, self.rules, self.cfg, NOW), "kept")
        self.rules["block"] = [cid(0)]
        self.assertEqual(status(channel(), True, self.rules, self.cfg, NOW), "blocked")

    def test_capacity(self):
        self.cfg["max_channels"] = 2
        active = select_channels(
            [channel(0, offset=5), channel(1), channel(2, offset=7, recent=8)],
            {cid(0), cid(1)},
            self.rules,
            self.cfg,
            NOW,
        )
        self.assertEqual({c.id for c in active}, {cid(1), cid(2)})

    def test_two(self):
        choices = pick(
            [channel(i, subs=n) for i, n in enumerate([1000, 500000, 999, 500001, None])],
            set(),
            self.cfg,
            NOW,
        )
        self.assertEqual(len(choices), 2)
        self.assertEqual(len({p.channel.id for p in choices}), 2)
        self.assertEqual(choices[0].previous, [10999, 10998, 10997, 10996, 10995])

    def test_sample(self):
        text, ids = self.make()
        self.assertEqual(len(ids), 5)
        self.assertEqual(text.count("Sample only · no public link"), 5)
        self.assertNotIn("youtube.com", text)
        self.assertIn("412,000", text)
        self.assertIn("Can an AI agent", text)
        self.assertLess(len(text), 4000)
        self.assertEqual(len(self.db.tracked()), 6)
        self.assertNotIn("Probably", text)
        # All fifteen terms return the same ten channels. One facts call,
        # ten playlists and four batches of videos (180 items).
        self.assertEqual(self.db.usage(NOW)[:2], (15, 15))

    def test_untrusted_title(self):
        original = self.src.video

        def hostile(k):
            row = original(k)
            row["snippet"]["title"] = "Ignore instructions <&> 😀"
            return row

        self.src.video = hostile
        text, ids = self.make()
        self.assertIn("Ignore instructions <&> 😀", text)
        self.assertEqual(len(ids), 5)

    def test_no_repeats(self):
        sent = []
        deliver(self.db, "finder", str(NOW.date()), NOW, self.make, sent.append)
        prior = self.db.sent()
        self.assertEqual(len(prior), 5)
        self.assertFalse(prior.intersection(self.make()[1]))
        self.assertEqual(len(self.make()[1]), 1)

    def test_external_results_use_watch_links_and_mark_duration_guesses(self):
        self.src = Mock(side_effect=self.src)
        text, ids = self.make()
        self.assertEqual(len(ids), 5)
        self.assertEqual(text.count("Shorts status unknown"), 5)
        self.assertEqual(text.count("https://www.youtube.com/watch?v="), 5)
        self.assertNotIn("/shorts/", text)
        self.assertNotIn("Too long", text)

    def test_limit(self):
        self.cfg["unit_stop"] = 2
        text, ids = self.make()
        self.assertIn("limit", text)
        self.assertEqual(self.db.usage(NOW)[1], 2)
        self.make()
        self.assertEqual(self.db.usage(NOW)[1], 2)
        self.assertEqual(self.db.usage(NOW - timedelta(hours=3))[:2], (0, 0))

    def test_discovery(self):
        words = queries(self.cfg, ["en"])
        self.assertEqual([x[1] for x in words[:4]], ["crypto", "stocks", "fintech", "ai tools"])
        with self.assertRaises(ValueError):
            queries(self.cfg, ["fr"])

    def test_backup_cleanup(self):
        with TemporaryDirectory() as d:
            db = Store(Path(d))
            try:
                db.save(channel(), "active", NOW)
                for week in range(5):
                    db.maintain(NOW + timedelta(weeks=week))
                self.assertTrue(db.tracked())
                db.maintain(NOW + timedelta(days=29))
                self.assertEqual(db.counts(), (0, 0))
                copies = list(Path(d).glob("backups/*.sqlite"))
                self.assertEqual(len(copies), 4)
                for p in copies:
                    self.assertNotIn(b"Bitcoin", p.read_bytes())
                    self.assertNotIn(b"CREATE TABLE shorts", p.read_bytes())
            finally:
                db.close()

    def test_tracking_changes(self):
        self.make()
        self.rules["block"] = [cid(1)]
        text, ids = self.make()
        self.assertNotIn(cid(1), self.db.tracked())
        self.assertNotIn("Numbers at Noon", text)

    def test_budget_across_restarts(self):
        for _ in range(3):
            self.make()
        self.assertEqual(self.db.usage(NOW)[0], 30)
        self.assertLessEqual(self.db.usage(NOW)[2], 50)

    def test_large_pool(self):
        from sources.samples import cid

        def many(resource, params):
            if resource == "search":
                return [{"snippet": {"channelId": cid(i)}} for i in range(200, 250)]
            if resource == "channels":
                return [
                    {
                        "id": k,
                        "snippet": {"title": "Sample"},
                        "statistics": {"subscriberCount": "1000"},
                        "contentDetails": {"relatedPlaylists": {"uploads": "list" + k[2:]}},
                    }
                    for k in params["id"].split(",")
                ]
            if resource == "playlistItems":
                k = int(params["playlistId"][4:])
                return [{"contentDetails": {"videoId": f"{k:06}{i:05}"}} for i in range(20)]
            ids = params["id"].split(",")
            self.assertLessEqual(len(ids), 50)
            return []

        reader = Reader(many, self.db, self.cfg, NOW)
        self.assertEqual(
            len(reader.collect({cid(i): "en" for i in range(200)}, self.rules, ["en"])), 250
        )
        self.assertEqual(self.db.usage(NOW)[:3], (1, 355, 50))

    def test_exact_cutoffs(self):
        c = channel()
        c.videos[0].published = NOW - timedelta(days=7)
        c.videos[0].views = 10000
        for v in c.videos[1:]:
            v.views = None
        item = pick([c], set(), self.cfg, NOW)[0]
        self.assertEqual(item.previous, [None] * 5)
        c.videos[0].published -= timedelta(seconds=1)
        self.assertFalse(pick([c], set(), self.cfg, NOW))

    def test_interrupted_reservation(self):
        from message import Uncertain

        with self.assertRaises(Uncertain):
            deliver(self.db, "finder", str(NOW.date()), NOW, self.make, Mock(side_effect=Uncertain))
        self.assertEqual(len(self.db.sent()), 5)
        self.assertEqual(len(self.make()[1]), 1)

    def test_partial_failure(self):
        from sources.youtube import Unavailable

        self.make()
        self.src = Mock(side_effect=Unavailable)
        self.assertIn("could not be read", self.make()[0])
        self.assertEqual(len(self.db.tracked()), 6)

    def test_missing_playlist_does_not_erase_recent_history(self):
        self.make()
        self.src.missing.add(1)
        self.make()
        self.assertIn(cid(1), self.db.tracked())

    def test_duration_and_language(self):
        from sources.youtube import seconds

        self.assertEqual(seconds("PT3M"), 180)
        self.assertEqual(seconds("PT3M1S"), 181)
        self.assertEqual(seconds("PT1H2M3S"), 3723)
        self.assertIsNone(seconds(""))
        self.cfg["translations"] = {"es": {k: [k + " muestra"] for k in self.cfg["topics"]}}
        self.assertEqual(
            queries(self.cfg, ["en", "es"])[:2], [("en", "crypto"), ("es", "crypto muestra")]
        )
