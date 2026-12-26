"""Public YouTube link previews, separate from ranked results and local profiles."""

import queue
import threading
import tkinter as tk
import webbrowser

import video_feed as feed
import widgets as w

EXAMPLES = ("wMnOo2zcjXA", "L_ii2GABPao")


def copy_button(parent, url):
    if not url or url != feed.watch_url(url.rsplit("=", 1)[-1]):
        return

    def copy():
        try:
            root = parent.winfo_toplevel()
            root.clipboard_clear()
            root.clipboard_append(url)
            button.config(text="Copied")
        except tk.TclError:
            button.config(text="Copy failed")

    button = w.button(parent, "Copy link", copy)
    button.pack(side="left", padx=(0, 8))


def visible_link(parent, url):
    if not url or url != feed.watch_url(url.rsplit("=", 1)[-1]):
        return
    b = w.button(parent, url, lambda: webbrowser.open(url), flat=True)
    b.config(fg=w.LILAC, font=(w.FACE, -14, "underline"), padx=0, pady=4, justify="left")
    b.pack(fill="x")
    b.bind("<Configure>", lambda e: b.config(wraplength=max(140, e.width - 6)))


class LinkPage:
    def __init__(self, app):
        self.app = app
        self.photos = {}
        self.buttons = {}
        app.title(
            "YOUTUBE   /   PREVIEW",
            "Preview links",
            "Paste up to five public YouTube links, one per line. No API key needed.",
            ("Back", lambda: app.show("Video search")),
        )
        panel = w.inset(w.card(app.body), 16, 14)
        self.input = tk.Text(
            panel,
            width=20,
            height=2,
            font=(w.FACE, -15),
            bg=w.RAISED,
            fg=w.TEXT,
            insertbackground=w.GOLD,
            bd=0,
            padx=9,
            pady=8,
        )
        self.input.pack(fill="x")
        bar = w.frame(panel)
        bar.pack(fill="x", pady=(10, 0))
        self.load = w.button(bar, "Show previews", lambda: self.start(False), primary=True)
        self.load.pack(side="left")
        self.demo = w.button(bar, "Try two NASA videos", lambda: self.start(True), flat=True)
        self.demo.pack(side="left", padx=6)
        self.notice = w.paragraph(
            app.body,
            "Loads titles and images from YouTube. Links stay out of your saved searches.",
            w.MUTED,
            14,
            pady=(0, 10),
        )
        self.results = w.frame(app.body)
        self.results.pack(fill="x")
        self.input.focus_set()

    def start(self, examples):
        if self.load["state"] == "disabled":
            return
        ids = (
            list(EXAMPLES)
            if examples
            else list(
                dict.fromkeys(feed.public_id(link) for link in self.input.get("1.0", "end").split())
            )
        )
        if not ids or "" in ids or len(ids) > 5:
            self.notice.config(
                text="Paste one to five valid https:// YouTube or Shorts links.", fg=w.BAD
            )
            return
        self.load.config(state="disabled")
        self.demo.config(state="disabled")
        self.notice.config(text="Loading public previews…", fg=w.GOLD)
        for wgt in self.results.winfo_children():
            wgt.destroy()
        self.photos.clear()
        self.buttons.clear()
        responses = queue.Queue()
        stop = threading.Event()
        self.results.bind("<Destroy>", lambda e: stop.set())

        def worker():
            for ident in ids:
                if stop.is_set():
                    return
                try:
                    row, img = feed.public_card(ident)
                except Exception:
                    row = dict(
                        url=feed.watch_url(ident),
                        title="Preview unavailable",
                        channel="Check availability on YouTube",
                    )
                    img = None
                responses.put((ident, row, img))
            responses.put(None)

        def poll():
            while not responses.empty():
                result = responses.get()
                if result is None:
                    self.load.config(state="normal")
                    self.demo.config(state="normal")
                    self.notice.config(
                        text="NASA examples   ·   Public videos selected for this preview"
                        if examples
                        else "Your links   ·   Select a thumbnail to watch on YouTube.",
                        fg=w.GOOD,
                    )
                    return
                self.card(*result)
            self.results.after(100, poll)

        threading.Thread(target=worker, daemon=True).start()
        self.results.after(100, poll)

    def card(self, vid, row, image):
        from discovery import watch_button

        box = w.inset(w.card(self.results), 14, 12)
        if image:
            self.photos[vid] = image
        watch_button(box, row, self)
        right = w.frame(box)
        right.pack(side="left", fill="x", expand=True)
        title = w.paragraph(right, row["title"], w.TEXT, 17)
        title.config(font=(w.FACE, -17, "bold"))
        w.paragraph(right, row["channel"], w.MUTED, 14, pady=(4, 0))
        visible_link(right, row["url"])
        actions = w.frame(right)
        actions.pack(fill="x")
        copy_button(actions, row["url"])
