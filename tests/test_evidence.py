import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from finder import pick
from message import cards, render
from run import simulate
from store import Store
from tests.fixtures import defaults
from tests.test_base import NOW
from tests.test_finder import channel


class Evidence(unittest.TestCase):
    def setUp(self):
        self.cfg, _ = defaults()
        self.cfg["items"] = 1

    def test_compares_distinct_channels_after_filters(self):
        a, b, c = channel(1), channel(2), channel(3)
        a.videos[0].views = 42000
        a.videos[1].views = 41000
        b.videos[0].views = 19000
        c.videos[0].views = 51000
        c.videos[1].views = 67000
        c.videos[1].title = "gardening"
        chosen = pick([a, b, c], {c.videos[0].id}, self.cfg, NOW)
        row = cards(chosen)[0]
        self.assertEqual((row["position"], row["eligible"]), (1, 3))
        self.assertEqual(row["alternative"]["views"], 19000)
        self.assertEqual(
            row["alternative"]["url"], "https://www.youtube.com/watch?v=" + b.videos[0].id
        )
        self.assertEqual(row["same_channel"], 41000)
        self.assertIn("19,000", render(chosen, NOW, self.cfg, []))

    def test_tie_is_stable_and_explained(self):
        a, b = channel(1), channel(2)
        a.videos[0].published -= timedelta(hours=1)
        for group in ([a, b], [b, a]):
            p = pick(group, set(), self.cfg, NOW)
            self.assertEqual(p[0].channel.id, b.id)
            self.assertIn("newer", cards(p)[0]["reason"].lower())
        a.videos[0].published = b.videos[0].published
        p = pick([b, a], set(), self.cfg, NOW)
        self.assertEqual(p[0].channel.id, a.id)
        self.assertIn("ID", cards(p)[0]["reason"])

    def test_all_eligible_fit(self):
        self.cfg["items"] = 5
        row = cards(pick([channel()], set(), self.cfg, NOW))[0]
        self.assertIsNone(row["alternative"])
        self.assertIn("all", row["reason"].lower())

    def test_sample_is_honest_and_compares_two_curves(self):
        self.cfg["items"] = 5
        picks, inbox, _ = simulate(self.cfg)
        self.assertNotIn("youtube.com", inbox[0].lower())
        self.assertIn("18,000", inbox[0])
        row = cards(picks)[-1]
        self.assertEqual(row["position"], 5)
        self.assertEqual(row["eligible"], 6)
        self.assertEqual(row["alternative"]["url"], "")
        self.assertEqual(len(row["observations"]), 3)
        self.assertEqual(row["observations"][-1][1], row["views"])
        self.assertEqual(row["alternative"]["observations"][-1][1], 18000)
        self.assertNotIn("per hour", inbox[0])

    def test_timestamps_are_independent_and_pruned(self):
        with TemporaryDirectory() as root:
            db = Store(Path(root))
            try:
                a = channel(1)
                vid = a.videos[0]
                for hours, value in [(0, 100), (0, 100), (1, None), (2, 320), (3, 300)]:
                    vid.views = value
                    db.save(a, "active", NOW + timedelta(hours=hours))
                self.assertEqual([v for t, v in db.observations(vid.id)], [100, 320, 300])
                db.maintain(NOW + timedelta(days=29))
                self.assertEqual([v for t, v in db.observations(vid.id)], [320, 300])
                db.maintain(NOW + timedelta(days=30))
                self.assertFalse(db.observations(vid.id))
                for backup in Path(root).glob("backups/*.sqlite"):
                    self.assertNotIn(b"view_readings", backup.read_bytes())
            finally:
                db.close()
