import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from uuid import uuid4
from zoneinfo import ZoneInfo

from message import Rejected, Telegram, scrub
from run import deliver, due
from store import Store

NOW = datetime(2026, 12, 22, 10, tzinfo=UTC)


class Base(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = Store(self.root)
        self.addCleanup(self.db.close)
        self.sent = []

    def start(self, now=NOW, send=None, job="finder", ids=()):
        key = due(job, now, "08:00")
        return deliver(self.db, job, key, now, lambda: ("test", ids), send or self.sent.append)

    def test_two_starts_and_gap(self):
        self.start()
        self.start()
        self.assertEqual(self.sent, ["test"])
        self.start(NOW + timedelta(days=4))
        self.assertEqual(len(self.sent), 2)
        self.assertIn("3 days", self.sent[-1])

    def test_weekly(self):
        self.assertEqual(due("coach", NOW, "18:00"), "2026-W51")
        self.start(job="coach")
        self.start(NOW + timedelta(days=2), job="coach")
        self.assertEqual(self.sent, ["test"])
        self.assertIsNone(due("finder", NOW, "11:00"))

    def test_dst(self):
        zone = ZoneInfo("America/New_York")
        spring = datetime(2026, 3, 8, 7, tzinfo=UTC).astimezone(zone)
        self.assertEqual(due("finder", spring, "02:30"), "2026-03-08")
        for hour in (5, 6):
            t = datetime(2026, 11, 1, hour, 45, tzinfo=UTC).astimezone(zone)
            deliver(
                self.db,
                "finder",
                due("finder", t, "01:30"),
                t,
                lambda: ("test", []),
                self.sent.append,
            )
        self.assertEqual(self.sent, ["test"])

    def test_crash(self):
        with self.assertRaises(SystemExit):
            self.start(send=Mock(side_effect=SystemExit))
        self.start()
        self.assertFalse(self.sent)
        self.start(NOW + timedelta(days=1))
        self.assertIn("unconfirmed", self.sent[0])
        self.start(NOW + timedelta(days=2))
        self.assertEqual(self.sent[-1], "test")

    def test_rejected_retry(self):
        with self.assertRaises(Rejected):
            self.start(send=Mock(side_effect=Rejected))
        self.start()
        self.assertEqual(self.sent, ["test"])

    def test_race(self):
        other = Store(self.root)
        self.addCleanup(other.close)

        def race():
            deliver(other, "finder", str(NOW.date()), NOW, lambda: ("wrong", []), self.sent.append)
            return "won", []

        deliver(self.db, "finder", str(NOW.date()), NOW, race, self.sent.append)
        self.assertEqual(self.sent, ["won"])

    def test_throttle(self):
        slow = {"ok": False, "error_code": 429, "parameters": {"retry_after": 3}}
        call = Mock(side_effect=[slow, {"ok": True, "result": {"message_id": 1}}])
        waits = []
        bot = Telegram(call, "private", waits.append)
        bot.send("😀 <&>")
        self.assertEqual(waits, [3])
        self.assertEqual(
            call.call_args.args,
            (
                "sendMessage",
                {
                    "chat_id": "private",
                    "text": "😀 <&>",
                    "link_preview_options": {"is_disabled": True},
                },
            ),
        )
        call = Mock(return_value=slow)
        with self.assertRaises(Rejected):
            Telegram(call, "private", waits.append).send("x")
        self.assertEqual(call.call_count, 3)

    def test_secret(self):
        planted = uuid4().hex
        self.db.log("error " + planted, [planted])
        self.assertEqual(scrub(planted, [planted]), "[hidden]")
        with self.assertRaises(Exception) as exc:
            Telegram(Mock(side_effect=OSError(planted)), "private").send("sample")
        self.assertNotIn(planted, str(exc.exception))
        self.assertNotIn(
            planted.encode(), b"".join(p.read_bytes() for p in self.root.iterdir() if p.is_file())
        )

    def test_preparation_crash_can_recover(self):
        key = str(NOW.date())
        claim_id = self.db.claim("finder", key, NOW)
        self.assertIsNone(self.db.claim("finder", key, NOW + timedelta(minutes=5)))
        replacement = self.db.claim("finder", key, NOW + timedelta(hours=2))
        self.assertTrue(replacement)
        with self.assertRaises(RuntimeError):
            self.db.transition("finder", key, claim_id, "started", "sending", NOW)
