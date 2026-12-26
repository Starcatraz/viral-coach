import unittest
from contextlib import redirect_stdout
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from finder import enabled, pick, score
from run import demo
from tests.test_finder import NOW, channel


class Score(unittest.TestCase):
    def setUp(self):
        from tests.fixtures import defaults

        self.cfg = defaults()[0]
        self.on = dict(self.cfg, score_mode=True, youtube_permission_confirmed_on="2026-12-01")

    def test_switches(self):
        self.assertTrue(enabled(self.on, NOW))
        for v in [
            dict(self.on, score_mode=False),
            dict(self.on, score_mode="true"),
            *(
                dict(self.on, youtube_permission_confirmed_on=d)
                for d in ("", "never", "2099-01-01")
            ),
        ]:
            self.assertFalse(enabled(v, NOW))
        for key in ("score_mode", "youtube_permission_confirmed_on"):
            v = self.on.copy()
            del v[key]
            self.assertFalse(enabled(v, NOW))

    def test_history(self):
        c = channel(count=10, recent=1)
        target = c.videos[0]
        self.assertIsNone(score(target, c.videos[:8], NOW))
        for v in c.videos[1:]:
            v.views = 1000
        self.assertEqual(score(target, c.videos[:9], NOW), 11)
        c.videos[1].views = 99999999
        self.assertEqual(score(target, c.videos, NOW), 11)
        c.videos[2].views = None
        c.videos[3].published = NOW - timedelta(days=6)
        self.assertIsNone(score(target, c.videos, NOW))
        for v in c.videos[1:]:
            v.views = 0
        self.assertIsNone(score(target, c.videos, NOW))

    def test_plain(self):
        out = StringIO()
        with patch("finder.score", side_effect=AssertionError), redirect_stdout(out):
            demo(self.cfg)
        self.assertNotIn("estimate", out.getvalue())
        self.assertNotIn("times", out.getvalue())

    def test_sample(self):
        out = StringIO()
        with redirect_stdout(out):
            demo(self.on)
        self.assertIn("our own estimate", out.getvalue())
        self.assertIn("times", out.getvalue())
        self.assertEqual(out.getvalue().count("Sample only · no public link"), 5)

    def test_rank(self):
        a, b = channel(0, count=14), channel(1, count=14)
        a.videos[0].views = 50000
        b.videos[0].views = 40000
        for v in b.videos[3:]:
            v.views = 1000
        self.assertEqual(pick([a, b], set(), self.on, NOW)[0].channel, b)
        self.on["min_score"] = 41
        self.assertFalse(pick([a, b], set(), self.on, NOW))
