import sys
import tkinter as tk
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import run
from desktop import App
from workspace import snapshot


class Window(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        for name in ("settings.toml", "channels.toml"):
            (folder / name).write_bytes((run.ROOT / name).read_bytes())
        p = patch("run.ROOT", folder)
        p.start()
        self.addCleanup(p.stop)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.app = App(self.root)
        self.root.update_idletasks()

    def test_navigation(self):
        self.assertEqual(len(self.app.picks), 5)
        self.app.trial()
        self.assertTrue(snapshot()["last_demo"]["passed"])
        self.app.show("Message")
        self.app.show("Connections")
        self.app.show("AI handoff")
        self.assertIn("AI-INSTRUCTIONS.md", self.app.handoff)
        self.app.show("Finder")
        self.root.update_idletasks()

    def test_edit(self):
        self.app.show("Settings")
        self.app.fields["items"].set("10")
        self.app.save()
        self.assertEqual(run.settings()[0]["finder"]["items"], 5)
        self.app.fields["items"].set("2")
        self.app.save()
        self.assertEqual(run.settings()[0]["finder"]["items"], 2)
        self.app.trial()
        self.assertEqual(len(self.app.picks), 2)

    def test_ai_report_and_no_live_calls(self):
        with (
            patch("desktop.subprocess.run", side_effect=AssertionError),
            patch("desktop.messagebox.askokcancel", return_value=False),
        ):
            self.app.show("Connections")
            self.app.read_live("check")
            self.app.read_live("preview")
            self.app.read_live("send")
            self.assertFalse(self.app.pending)
        self.app.show("AI handoff")
        with (
            patch.object(self.root, "clipboard_clear"),
            patch.object(self.root, "clipboard_append") as write,
        ):
            self.app.copy()
            write.assert_called_once_with(self.app.handoff)
            self.assertNotIn("Bitcoin", self.app.handoff)

    def test_restart(self):
        self.assertIsNone(self.app.last)
        self.app.trial()
        last = self.app.last
        for child in self.root.winfo_children():
            child.destroy()
        reopened = App(self.root)
        self.assertEqual(reopened.last, last)
        self.assertTrue(reopened.last["passed"])

    def test_saved_filters_and_default_reset(self):
        from unittest.mock import patch

        import workspace as ws

        self.app.show("Settings")
        self.app.fields["items"].set("2")
        with patch("desktop.simpledialog.askstring", return_value="Quick look"):
            self.app.save_filter()
        self.app.restore_defaults()
        self.assertEqual(self.app.fields["items"].get(), "5")
        self.app.load_filter("Quick look")
        self.assertEqual(self.app.fields["items"].get(), "2")
        self.app.save()
        self.assertEqual(len(self.app.picks), 2)
        self.assertNotIn("Quick look", ws.brief())

    def test_explanation_and_live_sources(self):
        from message import cards

        self.app.trial()
        p = self.app.picks[0]
        p.video.id = "0123456789A"
        p.video.source = "length_guess"
        self.app.live_rows = cards([p])
        self.app.show("Connections")
        self.root.update_idletasks()

        def widgets(parent):
            for child in parent.winfo_children():
                yield child
                yield from widgets(child)

        buttons = {w["text"]: w for w in widgets(self.root) if isinstance(w, tk.Button)}
        with patch("desktop.webbrowser.open") as op:
            buttons["YouTube"].invoke()
            op.assert_called_once_with("https://www.youtube.com/watch?v=0123456789A")

    def test_comparison_and_link_copy(self):
        from message import cards

        pick = self.app.picks[-1]
        for p, vid in [(pick, "0123456789A"), (pick.alternative, "0123456789B")]:
            p.video.source = "length_guess"
            p.video.id = vid
        self.app.live_rows = cards([pick])
        self.app.show("Connections")

        def walk(parent):
            for w in parent.winfo_children():
                yield w
                yield from walk(w)

        buttons = {w["text"]: w for w in walk(self.root) if isinstance(w, tk.Button)}
        buttons["Why #5"].invoke()
        with (
            patch.object(self.root, "clipboard_clear"),
            patch.object(self.root, "clipboard_append") as write,
            patch("desktop.webbrowser.open") as op,
        ):
            buttons["Copy link"].invoke()
            write.assert_called_once_with("https://www.youtube.com/watch?v=0123456789A")
            buttons["Watch alternative"].invoke()
            op.assert_called_once_with("https://www.youtube.com/watch?v=0123456789B")

    @unittest.skipUnless(sys.platform == "win32", "Windows encryption")
    def test_private_account_workflow(self):
        import json

        import accounts
        import workspace
        from account_ui import AccountsPage
        from tests.test_accounts import CSV

        self.app.show("My accounts")
        folder = run.ROOT / "data"
        before = workspace.snapshot()
        page = AccountsPage(self.app, folder)
        with (
            patch("socket.socket.connect", side_effect=AssertionError) as network,
            patch.object(self.root, "clipboard_clear"),
            patch.object(self.root, "clipboard_append") as copy,
        ):
            page.handle.insert(0, "@fictional_creator")
            page.add()
            page.post.insert(0, "first")
            page.views.insert(0, "321")
            page.record()
            sample = run.ROOT / "sample.csv"
            sample.write_text(CSV)
            with patch("account_ui.filedialog.askopenfilename", return_value=str(sample)):
                page.load()
            self.assertEqual(len(accounts.Vault(folder).items[0]["posts"]), 2)
            page.preview()
            popup = next(w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel))
            copy.assert_not_called()
            for container in popup.winfo_children():
                for child in container.winfo_children():
                    if isinstance(child, tk.Button) and child["text"] == "Copy numbers":
                        child.invoke()
            copy.assert_called_once()
            report = copy.call_args.args[0]
            self.assertEqual(json.loads(report)["posts"][1]["views_per_hour"], [100, 250])
            self.assertNotIn("fictional_creator", report)
            popup.destroy()
            with patch("accounts.protect", side_effect=AssertionError):
                self.assertEqual(before, workspace.snapshot())
                self.assertNotIn("fictional_creator", workspace.brief())
            with patch("account_ui.messagebox.askyesno", return_value=False):
                page.remove()
            self.assertEqual(len(accounts.Vault(folder).items), 1)
            with patch("account_ui.messagebox.askyesno", return_value=True):
                page.undo("first")
                self.assertNotIn("first", accounts.Vault(folder).items[0]["posts"])
                page.remove()
            self.assertEqual(accounts.Vault(folder).items, [])
            network.assert_not_called()
