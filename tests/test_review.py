"""Portable source defaults, reusable filters and safe, actionable previews."""

import json
import shutil
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import run
import workspace as ws
from message import cards, render, watch_url
from tests.test_base import NOW


class Review(TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        for file in ("settings.toml", "channels.toml"):
            shutil.copyfile(run.ROOT / file, self.root / file)
        current = patch("run.ROOT", self.root)
        current.start()
        self.addCleanup(current.stop)
        self.original = (self.root / "settings.toml").read_bytes()

    def test_defaults_stay_clean(self):
        ws.edit(self.original, {"items": "3"})
        self.assertEqual((self.root / "settings.toml").read_bytes(), self.original)
        self.assertEqual(run.settings_path(), self.root / "data" / "settings.toml")
        self.assertEqual(len(ws.run_trial().picks), 3)

    def test_reusable_filter_and_no_schedule_change(self):
        values = ws.filters(run.settings()[0]["finder"])
        values.update(items="2", send_at="14:00")
        ws.save_search("Test search", values)
        saved = ws.searches()["Test search"]
        self.assertNotIn("send_at", saved)
        ws.edit(self.original, saved)
        self.assertEqual(len(ws.run_trial().picks), 2)
        self.assertEqual(run.settings()[0]["finder"]["send_at"], "08:00")
        self.assertNotIn("Test search", ws.brief())
        ws.remove_search("Test search")
        self.assertEqual(ws.searches(), {})

    def test_only_safe_filter_values(self):
        for fields in ({"items": "8"}, {"score_mode": "true"}, {"topics.ai": ""}):
            with self.assertRaises(ws.SettingsError):
                ws.save_search("bad", fields)
        self.assertFalse(ws.searches())

    def test_why_it_matched(self):
        trial = ws.run_trial()
        rows = cards(trial.picks)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["field"], "title")
        self.assertEqual(rows[0]["keyword"], "bitcoin")
        self.assertFalse(rows[0]["url"])
        self.assertNotIn("bitcoin", ws.brief().lower())

    def test_live_not_classified(self):
        picks = ws.run_trial().picks[:1]
        picks[0].video.source = "length_guess"
        picks[0].video.id = "abcDEFG-123"
        picks[0].video.title = "open https://example.invalid/"
        text = render(picks, NOW, run.settings()[0]["finder"], [])
        self.assertNotIn("/shorts/", text)
        self.assertNotIn("Probably a Short", text)
        self.assertIn("watch?v=abcDEFG-123", text)
        self.assertEqual(cards(picks)[0]["url"], "https://www.youtube.com/watch?v=abcDEFG-123")
        for value in ["../", "abcDEFG-123#", "abcDEFG-123\n", "https://example.invalid/"]:
            self.assertEqual(watch_url(value), "")

    def test_recipient_mismatch_aborts(self):
        config, rules = run.settings()
        config["general"].update(timezone="UTC", topics_languages=["en"])
        config["finder"]["send_at"] = "00:00"
        call = Mock(return_value={"ok": True, "result": {"id": 222, "type": "private"}})
        with (
            patch("sources.connection.credentials", return_value=("x", "y", "111")),
            patch("sources.connection.bot", return_value=call),
            patch("sources.connection.google", return_value=Mock(side_effect=AssertionError)),
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(run.connected("send", config, rules), 1)
        self.assertEqual([c.args[0] for c in call.call_args_list], ["getChat"])

    def test_guide_is_offline_only(self):
        with patch("sources.connection.credentials", side_effect=AssertionError):
            status = ws.snapshot()
        self.assertIn("preferences_missing", status["readiness"])
        self.assertNotIn("settings.toml", json.dumps(status["readiness"]))

    def test_unknown_command_cannot_send(self):
        cfg, rules = run.settings()
        cfg["general"]["timezone"] = "UTC"
        with (
            patch("sources.connection.credentials", side_effect=AssertionError),
            self.assertRaises(ValueError),
        ):
            run.connected("bad-command", cfg, rules)
