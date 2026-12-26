import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import run
from workspace import SettingsError, brief, edit, run_trial, snapshot


class Desktop(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for file in ("channels.toml", "settings.toml"):
            (self.root / file).write_bytes((run.ROOT / file).read_bytes())
        p = patch("run.ROOT", self.root)
        p.start()
        self.addCleanup(p.stop)

    def test_startup_has_no_claim(self):
        self.assertIsNone(snapshot()["last_demo"])
        self.assertFalse((self.root / "data").exists())

    def test_receipt(self):
        result = run_trial()
        self.assertTrue(result.receipt["passed"])
        self.assertEqual(len(result.picks), 5)
        self.assertEqual(result.receipt, snapshot()["last_demo"])
        self.assertFalse(result.receipt["sent"])
        self.assertEqual(result.receipt["simulated_deliveries"], 1)
        self.assertEqual(result.receipt["starts"], 2)

    def test_duplicate_is_failure(self):
        run_trial()
        with patch("run.deliver", return_value=True):
            result = run_trial()
        self.assertFalse(result.receipt["passed"])
        self.assertFalse(snapshot()["last_demo"]["passed"])

    def test_status_is_private(self):
        run_trial()
        path = self.root / "data" / "last-demo.json"
        current = json.loads(path.read_text())
        current["text"] = "untrusted"
        path.write_text(json.dumps(current))
        self.assertNotIn("untrusted", brief())
        current["checked_at"] = "untrusted"
        path.write_text(json.dumps(current))
        self.assertIsNone(snapshot()["last_demo"])
        path.write_text("bad data")
        self.assertIsNone(snapshot()["last_demo"])

    def test_cli(self):
        for command in ("demo", "status"):
            with (
                patch("sources.connection.credentials", side_effect=AssertionError),
                redirect_stdout(StringIO()) as out,
            ):
                self.assertEqual(run.main([command, "--json"]), 0)
            value = json.loads(out.getvalue())
            self.assertEqual(value["schema"], 1)
            self.assertTrue(value["last_demo"]["passed"])
            self.assertNotIn("Bitcoin", out.getvalue())

    def test_settings_changes(self):
        path = self.root / "settings.toml"
        original = path.read_bytes()
        edit(
            original, {"min_views": "80000", "send_at": "09:45", "topics.crypto": "bitcoin, token"}
        )
        cfg, _ = run.settings()
        self.assertEqual(cfg["finder"]["send_at"], "09:45")
        self.assertEqual(cfg["coach"]["send_at"], "18:00")
        self.assertEqual(cfg["finder"]["topics"]["crypto"], ["bitcoin", "token"])
        self.assertEqual(len(run_trial().picks), 2)
        self.assertIn(original, [p.read_bytes() for p in (self.root / "data").glob("*.toml")])
        with self.assertRaises(SettingsError):
            edit(original, {"items": "3"})

    def test_reject_bad_edits(self):
        path = self.root / "settings.toml"
        original = path.read_bytes()
        for key, value in [
            ("items", "6"),
            ("min_views", "-1"),
            ("send_at", "25:20"),
            ("max_subscribers", "5"),
            ("topics.crypto", ""),
            ("score_mode", "true"),
        ]:
            with self.assertRaises(SettingsError):
                edit(original, {key: value})
            self.assertEqual(path.read_bytes(), original)

    def test_demo_without_external_packages(self):
        import shutil
        import subprocess
        import sys

        source = Path(__file__).resolve().parents[1]
        for name in ("run.py", "workspace.py", "store.py", "message.py", "finder.py"):
            shutil.copyfile(source / name, self.root / name)
        shutil.copytree(source / "sources", self.root / "sources")
        proc = subprocess.run(
            [sys.executable, "-S", "-B", "run.py", "demo", "--json"],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["last_demo"]["picks"], 5)
