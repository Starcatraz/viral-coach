"""No real credentials, Windows vault, user settings, or platform requests."""

import json
import tomllib
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from uuid import uuid4

import setup
from sources import connection


def fake_credentials():
    return uuid4().hex, "1:" + uuid4().hex, "11"


def response(chat=11, kind="private"):
    return {"ok": True, "result": {"id": chat, "type": kind}}


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.block = patch("sources.connection.request", side_effect=AssertionError)
        self.request = self.block.start()
        self.addCleanup(self.block.stop)

    def tearDown(self):
        self.request.assert_not_called()

    def configure_fake(self, vault, values, result):
        with (
            patch("setup.hidden", side_effect=values[:2]),
            patch("setup.bot", return_value=Mock(return_value=result)),
            patch("setup.private_chat", return_value=values[2]),
        ):
            setup.configure(vault)

    def test_single_vault_write_round_trip(self):
        vault = Mock()
        values = fake_credentials()
        self.configure_fake(vault, values, response())
        vault.set_password.assert_called_once()
        service, name, saved = vault.set_password.call_args.args
        self.assertEqual((service, name), ("viral-coach", "private-connection-v1"))
        vault.get_password.return_value = saved
        with patch("sources.connection.windows_vault", return_value=vault):
            self.assertEqual(connection.credentials(), values)
        vault.get_password.assert_called_once_with(service, name)

    def test_failed_chat_verification_never_overwrites_vault(self):
        vault = Mock()
        with self.assertRaises(ValueError):
            self.configure_fake(vault, fake_credentials(), response(99))
        vault.set_password.assert_not_called()

    def test_malformed_input_before_any_request(self):
        for values in (("", "1:" + uuid4().hex, "11"), (uuid4().hex, "1:bad/token", "11")):
            with patch("setup.hidden", side_effect=values[:2]), patch("setup.bot") as call:
                with self.assertRaises(ValueError):
                    setup.configure(Mock())
                call.assert_not_called()

    def test_missing_old_or_damaged_bundle_fails_closed(self):
        key, token, chat = fake_credentials()
        vault = Mock()
        with patch("sources.connection.windows_vault", return_value=vault):
            for payload in (
                None,
                "",
                "invalid",
                "[1]",
                "{}",
                json.dumps([key, token]),
                json.dumps([key, token, "-2"]),
                json.dumps([key, token, True]),
                json.dumps(["", token, chat]),
                json.dumps([key, token + "/", chat]),
            ):
                vault.get_password.return_value = payload
                self.assertEqual(connection.credentials(), ("", "", ""))
            vault.get_password.side_effect = OSError(key)
            self.assertEqual(connection.credentials(), ("", "", ""))

    def test_legacy_credentials_and_failed_vault_open_do_not_unlock(self):
        old = dict(
            zip(("youtube_api_key", "telegram_bot_token", "telegram_chat_id"), fake_credentials())
        )
        vault = Mock()
        vault.get_password.side_effect = lambda service, name: old.get(name)
        with patch("sources.connection.windows_vault", return_value=vault):
            self.assertEqual(connection.credentials(), ("", "", ""))
        vault.get_password.assert_called_once_with(connection.SERVICE, connection.BUNDLE)
        with patch("sources.connection.windows_vault", side_effect=OSError()):
            self.assertEqual(connection.credentials(), ("", "", ""))

    def test_settings_change_during_setup_is_preserved(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "settings.toml").write_bytes(b"current")
            with patch("setup.ROOT", root), patch("run.ROOT", root), self.assertRaises(ValueError):
                setup.save_settings(b"older", "new")
            self.assertFalse((root / "data" / "settings.toml").exists())

    def test_chat_id_type_and_identity_must_match(self):
        call = Mock(return_value=response())
        self.assertTrue(connection.verify_chat(call, "11"))
        call.assert_called_once_with("getChat", {"chat_id": "11"})
        for invalid in ("", "0", "-1", "011", "11 ", "@user", True, 11, str(1 << 52)):
            self.assertFalse(connection.verify_chat(call, invalid))
        self.assertEqual(call.call_count, 1)
        for answer in (
            response(12),
            response("11"),
            response(11, "group"),
            response(11, "channel"),
            {"ok": False, "result": response()["result"]},
            {},
            None,
        ):
            call.return_value = answer
            self.assertFalse(connection.verify_chat(call, "11"))
        call.side_effect = TimeoutError()
        self.assertFalse(connection.verify_chat(call, "11"))

    def test_ambiguous_or_invalid_starts_rejected(self):
        def start(chat):
            return {
                "message": {
                    "text": "/start",
                    "chat": {"type": "private", "id": chat, "first_name": "Test"},
                }
            }

        ask = Mock(return_value="yes")
        for updates in ([], [start(11), start(12)], [start(-1)], [start(True)]):
            call = Mock(return_value={"ok": True, "result": updates})
            with self.assertRaises(ValueError):
                connection.private_chat(call, ask)
            call.assert_called_once()
        ask.assert_not_called()

    def test_consent_denied_before_vault_or_setup(self):
        with (
            patch("setup.sys.stdin.isatty", return_value=True),
            patch("builtins.input", return_value="no"),
            patch("setup.windows_vault") as vault,
            patch("setup.preferences") as preferences,
            redirect_stdout(StringIO()) as out,
        ):
            self.assertEqual(setup.main(), 1)
        vault.assert_not_called()
        preferences.assert_not_called()
        self.assertIn("PRIVACY.md", out.getvalue())
        self.assertIn("https://www.youtube.com/t/terms", out.getvalue())
        self.assertIn("https://policies.google.com/privacy", out.getvalue())

    def test_non_interactive_setup_aborts_before_prompt(self):
        with (
            patch("setup.sys.stdin.isatty", return_value=False),
            patch("builtins.input") as ask,
            patch("setup.windows_vault") as vault,
            redirect_stdout(StringIO()),
        ):
            self.assertEqual(setup.main(), 1)
        ask.assert_not_called()
        vault.assert_not_called()

    def test_only_local_preferences_changed(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "settings.toml"
            default = (Path(__file__).resolve().parents[1] / "settings.toml").read_bytes()
            source.write_bytes(default)
            (root / "channels.toml").write_text("keep = []\nblock = []\n", encoding="utf-8")
            local = root / "data" / "settings.toml"
            with (
                patch("setup.ROOT", root),
                patch("run.ROOT", root),
                patch("setup.windows_vault"),
                patch("setup.configure"),
                patch("setup.owner_consent", return_value=True),
                patch("builtins.input", side_effect=["UTC", "en", "Asia/Tbilisi", ""]),
                redirect_stdout(StringIO()),
            ):
                self.assertEqual(setup.main(), 0)
                first = local.read_bytes()
                self.assertEqual(tomllib.loads(first.decode())["general"]["timezone"], "UTC")
                self.assertEqual(setup.main(), 0)
                self.assertIn(b"Asia/Tbilisi", local.read_bytes())
                self.assertEqual((local.parent / "previous-settings.toml").read_bytes(), first)
                self.assertEqual(source.read_bytes(), default)
