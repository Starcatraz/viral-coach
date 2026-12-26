import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import Mock, patch
from uuid import uuid4

from run import main, validate
from setup import configure
from sources.connection import Unavailable, bot, google, private_chat, request
from tests.fixtures import defaults


def settings():
    cfg, rules = defaults()
    return {"finder": cfg, "general": {}}, rules


class Connection(unittest.TestCase):
    def test_offline_default(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        import run

        with (
            TemporaryDirectory() as folder,
            patch("sources.connection.request", side_effect=AssertionError),
            redirect_stdout(StringIO()) as out,
        ):
            for file in ("settings.toml", "channels.toml"):
                (Path(folder) / file).write_bytes((run.ROOT / file).read_bytes())
            with patch("run.ROOT", Path(folder)):
                self.assertEqual(main([]), 0)
        self.assertIn("5 Shorts", out.getvalue())

    def test_requests(self):
        token = uuid4().hex
        with patch("sources.connection.request", return_value={"items": []}) as req:
            self.assertEqual(google(token)("channels", {"part": "snippet"}), [])
            self.assertNotIn(token, req.call_args.args[0])
            self.assertEqual(req.call_args.kwargs["headers"]["X-Goog-Api-Key"], token)
            req.return_value = {"error": {"code": 404, "errors": [{"reason": "playlistNotFound"}]}}
            self.assertIsNone(google(token)("playlistItems", {}))
            with self.assertRaises(Unavailable):
                google(token)("videos", {})
            req.return_value = {"ok": True, "result": []}
            bot(token)("getUpdates", {})
            self.assertTrue(req.call_args.args[0].endswith("/getUpdates"))

    def test_hidden_errors(self):
        secret = uuid4().hex
        with patch("sources.connection.build_opener", side_effect=OSError(secret)):
            with self.assertRaises(Unavailable) as error:
                request("https://example.invalid/" + secret)
        self.assertNotIn(secret, str(error.exception))

    def test_confirm_chat(self):
        call = Mock(
            return_value={
                "ok": True,
                "result": [
                    {
                        "message": {
                            "text": "/start",
                            "chat": {"id": 11, "type": "private", "first_name": "Test"},
                        }
                    },
                    {"message": {"text": "/start", "chat": {"id": 22, "type": "group"}}},
                ],
            }
        )
        self.assertEqual(private_chat(call, lambda name: "yes"), "11")
        call.assert_called_once()
        with self.assertRaises(ValueError):
            private_chat(call, lambda name: "no")

    def test_settings(self):
        cfg, rules = settings()
        for field, value in [
            ("items", 0),
            ("look_back_days", 30),
            ("unit_stop", 2001),
            ("max_channels", 500),
            ("searches_per_day", 31),
            ("send_at", "25:00"),
        ]:
            invalid = dict(cfg, finder=dict(cfg["finder"], **{field: value}))
            with self.assertRaises(ValueError):
                validate(invalid, rules)

    def test_no_store_if_denied(self):
        vault = Mock()
        with (
            patch("setup.private_chat", side_effect=ValueError),
            patch("setup.hidden", return_value="1:" + uuid4().hex),
        ):
            with self.assertRaises(ValueError):
                configure(vault)
        vault.set_password.assert_not_called()

    def test_owner_workflow_no_network(self):
        from datetime import UTC, datetime
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from run import connected
        from sources.samples import Sample

        cfg, rules = settings()
        cfg["general"].update(timezone="UTC", topics_languages=["en"])
        cfg["finder"]["send_at"] = "00:00"
        values = (uuid4().hex, uuid4().hex, "8675309012")
        fake = Sample(datetime.now(UTC))
        received = []

        def call(method, data):
            if method == "sendMessage":
                received.append(data["text"])
            return {
                "ok": True,
                "result": {"id": int(values[2]), "type": "private", "message_id": 1},
            }

        with (
            TemporaryDirectory() as root,
            patch("run.ROOT", Path(root)),
            patch("sources.connection.credentials", return_value=values),
            patch("sources.connection.google", return_value=fake),
            patch("sources.connection.bot", return_value=call),
            redirect_stdout(StringIO()) as output,
        ):
            self.assertEqual(connected("check", cfg, rules), 0)
            self.assertEqual(connected("preview", cfg, rules), 0)
            self.assertFalse(received)
            for _ in range(2):
                self.assertEqual(connected("send", cfg, rules), 0)
            self.assertEqual(len(received), 1)
            self.assertIn("5 Shorts", received[0])
            evidence = b"".join(p.read_bytes() for p in Path(root).rglob("*") if p.is_file())
            self.assertNotIn(b"estimate", evidence)
            self.assertNotIn(b"score", evidence)
            for v in values:
                self.assertNotIn(v, output.getvalue() + received[0])
                self.assertNotIn(v.encode(), evidence)
