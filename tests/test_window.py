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

    def test_setup_guide_is_local_and_preserves_topic(self):
        def walk(parent):
            for widget in parent.winfo_children():
                yield widget
                yield from walk(widget)

        def click(text):
            buttons = (b for b in walk(self.root) if isinstance(b, tk.Button))
            button = next((b for b in buttons if b["text"] == text), None)
            self.assertIsNotNone(button, text)
            button.invoke()
            self.root.update()

        with patch("webbrowser.open") as browser, patch("video_feed.preview") as search:
            self.app.show("Video search")
            self.app.discovery.topic.set("painting, clay")
            click("Setup & costs")
            browser.assert_not_called()
            click("Enable YouTube API ↗")
            browser.assert_called_once_with(
                "https://console.cloud.google.com/apis/library/youtube.googleapis.com"
            )
            click("Open Credentials ↗")
            browser.assert_called_with("https://console.cloud.google.com/apis/credentials")
            click("Back to search")
            click("Find videos")
            click("How do I get a free key?")
            self.assertFalse(any(isinstance(w, tk.Toplevel) for w in walk(self.root)))
            self.assertEqual(self.app.page, "YouTube setup")
            click("Back to search")
            self.assertEqual(self.app.discovery.topic.get(), "painting, clay")
            self.assertEqual(browser.call_count, 2)
            self.assertFalse(self.app.discovery.key)
            search.assert_not_called()

    def test_installed_navigation_and_user_keywords(self):
        def walk(parent):
            for w in parent.winfo_children():
                yield w
                yield from walk(w)

        def click(text):
            next(
                w for w in walk(self.root) if isinstance(w, tk.Button) and w["text"] == text
            ).invoke()
            self.root.update()

        for w in self.root.winfo_children():
            w.destroy()
        with (
            patch("run.BUNDLED", True),
            patch.object(self.root, "iconbitmap"),
            patch("socket.socket.connect", side_effect=AssertionError),
            patch("webbrowser.open") as op,
        ):
            app = App(self.root)
            self.root.update()
            self.assertEqual(app.page, "Video search")
            click("Edit search")
            click("Start fresh")
            entry = next(w for w in walk(self.root) if isinstance(w, tk.Text))
            entry.insert("1.0", "art & craft, gardening")
            self.root.update()
            self.assertEqual(app.fields["keywords"].get(), "art & craft, gardening")
            app.fields["preview_items"].set("18")
            app.fields["keyword_hits"].set("15")
            self.assertIn("30 search results", app.search_note["text"])
            click("Save search")
            self.assertEqual(app.page, "Video search")
            self.assertEqual(run.settings()[0]["finder"]["preview_items"], 18)
            click("Open YouTube")
            op.assert_called_once_with("https://www.youtube.com/results?search_query=art+%26+craft")
            click("Find videos")
            click("Cancel")
            self.assertFalse(app.discovery.key)
            self.assertFalse(app.discovery.pending)
            app.show("Settings")
            app.restore_defaults()
            self.root.update()
            self.assertIn("crypto", app.fields["keywords"].get())

    def test_visual_result_and_forget(self):
        import time

        from message import cards

        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Optional image support")
        pick = self.app.picks[0]
        pick.video.id = "0123456789A"
        pick.video.source = "length_guess"
        image = Image.new("RGB", (176, 99), "green")
        d = self.app.discovery
        payload = {
            "cards": cards([pick]),
            "hits": 10,
            "reviewed": 20,
            "usage": (1, 4),
            "notes": [],
            "history": [],
        }
        with (
            patch("video_feed.preview", return_value=payload),
            patch("video_feed.poster", return_value=image),
            patch("webbrowser.open") as op,
        ):
            d.search("test", *run.settings())
            until = time.monotonic() + 4
            while not d.photos and time.monotonic() < until:
                self.root.update()
                time.sleep(0.02)
            button = d.buttons[pick.video.id]
            self.assertTrue(button["image"])
            button.invoke()
            op.assert_called_once_with("https://www.youtube.com/watch?v=0123456789A")
            d.forget()
            self.assertFalse(d.key)
            self.assertFalse(d.photos)
            self.assertIsNone(d.data)

    def test_direct_topic_and_collapsed_details(self):
        def walk(parent):
            for child in parent.winfo_children():
                yield child
                yield from walk(child)

        def click(label):
            next(
                w for w in walk(self.root) if isinstance(w, tk.Button) and label in w["text"]
            ).invoke()
            self.root.update()

        self.app.show("Video search")
        d = self.app.discovery
        with (
            patch("webbrowser.open") as browser,
            patch("socket.socket.connect", side_effect=AssertionError),
        ):
            self.assertEqual(d.topic.get(), "")
            click("Open YouTube")
            browser.assert_not_called()
            d.topic.set("ceramics & crafts")
            click("Open YouTube")
            browser.assert_called_once_with(
                "https://www.youtube.com/results?search_query=ceramics+%26+crafts"
            )
            with patch.object(d, "connect") as connect:
                click("Find videos")
                self.assertEqual(
                    connect.call_args.args[0]["finder"]["keywords"], ["ceramics & crafts"]
                )
            click("Edit search")
            self.assertEqual(self.app.fields["keywords"].get(), "ceramics & crafts")
            self.assertFalse(self.app.limits.winfo_manager())
            click("Search limits")
            self.assertTrue(self.app.limits.winfo_manager())
            click("Search limits")
            self.assertFalse(self.app.limits.winfo_manager())
            self.app.fields["keyword_hits"].set("300")
            self.app.save()
            self.assertTrue(self.app.limits.winfo_manager())
            self.app.show("AI handoff", True)
            self.assertFalse(self.app.report_details.winfo_manager())
            self.assertNotIn("ceramics", self.app.handoff)
            click("Preview report")
            self.assertTrue(self.app.report_details.winfo_manager())
            self.assertFalse((run.ROOT / "data").exists())
