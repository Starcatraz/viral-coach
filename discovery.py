"""Visual YouTube search. Live requests start only from the confirmation dialog."""

import queue
import re
import threading
import tkinter as tk
import webbrowser
from datetime import datetime
from tkinter import messagebox
from urllib.parse import urlencode

import run
import video_feed
import widgets as w
import workspace as ws
from message import watch_url


def set_photo(button, image):
    try:
        from PIL import ImageTk

        button.photo = ImageTk.PhotoImage(image, master=button)
        button.config(image=button.photo, compound="top", bg=w.PANEL)
    except (ImportError, tk.TclError):
        pass


def watch_button(parent, row, discovery):
    url = row["url"]
    vid = url.rsplit("=", 1)[-1]
    if not url or watch_url(vid) != url:
        return
    b = w.button(parent, "▶   Play on YouTube", lambda: webbrowser.open(url))
    b.config(padx=8, pady=5, fg=w.GOLD)
    discovery.buttons[vid] = b
    if vid in discovery.photos:
        set_photo(b, discovery.photos[vid])
    b.pack(side="left", padx=(0, 15))


class Discovery:
    def __init__(self, app):
        self.app = app
        self.key = ""
        self.pending = False
        self.message = ""
        self.data = None
        self.photos = {}
        self.buttons = {}
        self.generation = 0

    def reset(self):
        self.generation += 1
        self.pending = False
        self.photos = {}
        self.buttons = {}
        self.data = None
        self.message = ""

    def show(self):
        a = self.app
        if self.data:
            head = w.frame(a.body)
            head.pack(fill="x", pady=(0, 12))
            w.button(head, "Edit search", lambda: a.show("Settings")).pack(side="right")
            if self.data["history"]:
                w.button(head, "Earlier picks", self.history, flat=True).pack(side="right", padx=8)
            w.label(head, "YouTube picks", 27, w.TEXT, True).pack(side="left")
        else:
            a.title(
                "YOUTUBE   /   DISCOVERY",
                "Video search",
                "Pick a subject, compare videos and watch them in your browser.",
                ("Edit search", lambda: a.show("Settings")),
            )
        try:
            config, rules = run.settings()
            run.validate(config, rules)
            cfg = config["finder"]
            terms = ws.keyword_list(ws.filters(cfg)["keywords"])
        except (KeyError, ValueError, OSError):
            w.paragraph(a.body, "Check your search settings before continuing.", w.BAD)
            return
        if not self.data:
            panel = w.inset(w.card(a.body))
            w.label(
                panel,
                "YOUR KEYWORDS"
                if cfg.get("keywords")
                else "EXAMPLE KEYWORDS    /    EDIT SEARCH TO CHANGE",
                12,
                w.GOLD,
                True,
            ).pack(anchor="w")
            w.paragraph(
                panel,
                "  ·  ".join(terms[:15]) + ("  …" if len(terms) > 15 else ""),
                w.TEXT,
                16,
                pady=(6, 8),
            )
            w.paragraph(
                panel,
                f"Up to {cfg.get('keyword_hits', 50)} hits per keyword    /    {cfg.get('uploads_per_channel', 20)} uploads per channel    /    {cfg.get('preview_items', 5)} picks",
                w.MUTED,
                14,
            )
            panel = w.inset(w.card(a.body))
            w.label(panel, "Browse without a key", 18, w.TEXT, True).pack(anchor="w")
            w.paragraph(
                panel,
                "Open a YouTube search for one phrase. These results come directly from YouTube.",
                w.MUTED,
                14,
                pady=(4, 9),
            )
            bar = w.frame(panel)
            bar.pack(fill="x")

            def browse():
                phrase = entry.get().strip()
                if phrase:
                    webbrowser.open(
                        "https://www.youtube.com/results?" + urlencode({"search_query": phrase})
                    )

            w.button(bar, "Open YouTube", browse).pack(side="right", padx=(10, 0))
            entry = tk.Entry(
                bar, bg=w.RAISED, fg=w.TEXT, insertbackground=w.TEXT, bd=0, font=(w.FACE, -16)
            )
            entry.pack(fill="x", ipady=8)
            entry.insert(0, terms[0])
            entry.bind("<Return>", lambda e: browse())
        panel = w.inset(w.card(a.body))
        bar = w.frame(panel)
        bar.pack(fill="x")
        b = w.button(
            bar,
            "Searching…" if self.pending else "Refresh picks" if self.data else "Find videos",
            lambda: self.connect(config, rules),
            primary=True,
        )
        b.pack(side="right")
        if self.pending or a.pending:
            b.config(state="disabled")
        w.label(bar, "By reported views" if self.data else "Ranked picks", 18, w.TEXT, True).pack(
            side="left"
        )
        if self.key:
            w.button(bar, "Forget key", self.forget, flat=True).pack(side="right")
        if self.message:
            w.paragraph(panel, self.message, w.GOLD, 14, pady=(8, 0))
        if not self.data:
            w.paragraph(
                panel,
                "Use your own YouTube Data API key to compare videos here. The key stays in memory until you forget it or close the app. No Telegram setup required.",
                w.SOFT,
                15,
                pady=(8, 8),
            )
            links = w.frame(panel)
            links.pack(fill="x")
            w.button(
                links,
                "Get a key ↗",
                lambda: webbrowser.open("https://developers.google.com/youtube/v3/getting-started"),
            ).pack(side="left")
            w.button(links, "Privacy & terms", lambda: a.document("PRIVACY.md"), flat=True).pack(
                side="left"
            )
            w.button(links, "Try demo", lambda: a.show("Finder"), flat=True).pack(side="left")
            return
        data = self.data
        w.paragraph(
            panel,
            f"{data['hits']:,} search results    /    {data['reviewed']:,} uploads checked    /    {len(data['cards'])} picks    /    {data['usage'][0]} searches today",
            w.GOOD,
            14,
            pady=(6, 0),
        )
        if data["notes"]:
            w.paragraph(panel, " ".join(data["notes"]), w.GOLD, 14)
        if not data["cards"]:
            w.paragraph(
                panel,
                "No matches. Check your keywords, minimum views and channel size. Fewer searches may be available later today.",
                w.SOFT,
                14,
                pady=(6, 0),
            )
        else:
            w.paragraph(
                panel,
                "Up to 3 minutes. Shorts status unknown. Select Why to compare.",
                w.MUTED,
                14,
                pady=(6, 0),
            )
        for item in data["cards"]:
            a.pick_row(item)

    def forget(self):
        self.key = ""
        self.reset()
        self.app.show("Video search")

    def history(self):
        a = self.app
        for child in a.body.winfo_children():
            child.destroy()
        a.title(
            "YOUTUBE   /   FOLLOW-UP",
            "Earlier picks",
            "Each row shows the first count seen in each 24-hour window after selection. A missing day means no reading. Refresh picks to check tracked channels.",
            ("Back", self.show_again),
        )
        for item in self.data["history"]:
            panel = w.inset(w.card(a.body))
            w.button(panel, "Watch", lambda url=item["url"]: webbrowser.open(url)).pack(
                side="right"
            )
            w.paragraph(panel, item["title"], w.TEXT, 16)
            for hours, stamp, total in item["readings"]:
                label = f"{hours}h" if hours else "First"
                w.paragraph(
                    panel,
                    f"{label}    /    {datetime.fromisoformat(stamp):%d %b %H:%M} UTC    /    {total:,} views",
                    w.GOOD,
                    14,
                )
        a.view.yview_moveto(0)

    def show_again(self):
        self.app.show("Video search")

    def connect(self, config, rules):
        if self.pending or self.app.pending:
            return
        if self.key:
            if messagebox.askokcancel(
                "Refresh YouTube?",
                "Search with your current keywords, refresh public data and load preview images?",
                parent=self.app.root,
            ):
                self.search(self.key, config, rules)
            return
        popup = tk.Toplevel(self.app.root, bg=w.PANEL)
        popup.title("Connect to YouTube")
        popup.geometry("570x410")
        popup.transient(self.app.root)
        popup.grab_set()
        panel = w.inset(popup)
        w.label(panel, "Your YouTube Data API key", 20, w.TEXT, True).pack(anchor="w")
        w.paragraph(
            panel,
            "Only paste a restricted API key here. Never enter your Google password.",
            w.SOFT,
            15,
            pady=(10, 10),
        )
        key = tk.Entry(
            panel,
            show="•",
            bg=w.RAISED,
            fg=w.TEXT,
            insertbackground=w.TEXT,
            bd=0,
            font=(w.FACE, -17),
        )
        key.pack(fill="x", ipady=8)
        key.focus_set()
        w.paragraph(
            panel,
            "Search sends keywords to YouTube, uses quota and loads thumbnails. Public counts stay on this PC for up to 29 days between cleanups. By continuing you agree to the YouTube Terms of Service.",
            w.SOFT,
            15,
            pady=(10, 5),
        )
        links = w.frame(panel)
        links.pack(fill="x")
        w.button(
            links,
            "YouTube terms",
            lambda: webbrowser.open("https://www.youtube.com/t/terms"),
            flat=True,
        ).pack(side="left")
        w.button(
            links,
            "Google privacy",
            lambda: webbrowser.open("https://policies.google.com/privacy"),
            flat=True,
        ).pack(side="left")
        warning = w.paragraph(panel, "", w.BAD, 14, pady=6)

        def submit():
            value = key.get().strip()
            if not re.fullmatch("[A-Za-z0-9_-]{20,128}", value):
                warning.config(text="Check the complete API key.")
                return
            popup.destroy()
            self.search(value, config, rules)

        bar = w.frame(panel)
        bar.pack(fill="x")
        w.button(bar, "Cancel", popup.destroy).pack(side="left")
        w.button(bar, "Agree & search", submit, primary=True).pack(side="right")
        popup.bind("<Escape>", lambda e: popup.destroy())

    def search(self, key, config, rules):
        self.reset()
        generation = self.generation
        self.pending = generation
        self.message = "Reading public YouTube data…"
        self.show_again()
        results = queue.Queue()

        def worker():
            try:
                data = video_feed.preview(
                    key, config["finder"], rules, config["general"]["topics_languages"] or ["en"]
                )
            except Exception:
                results.put(("error", None))
                return
            results.put(("ready", data))
            for row in data["cards"]:
                if self.generation != generation:
                    break
                vid = row["url"].rsplit("=", 1)[-1]
                try:
                    img = video_feed.poster(vid, row["thumbnail"])
                    if img:
                        results.put(("photo", (vid, img)))
                except Exception:
                    continue
            results.put(("done", None))

        def poll():
            while not results.empty():
                event, value = results.get()
                if event in ("ready", "error"):
                    if self.pending == generation:
                        self.pending = False
                    if self.generation != generation:
                        return
                    self.data = value
                    self.message = ""
                    if event == "error":
                        self.message = "Search failed. Check your key, quota, internet connection and folder access."
                    else:
                        self.key = key
                    if self.app.page == "Video search":
                        self.show_again()
                    if event == "error":
                        return
                if event == "done" or self.generation != generation:
                    return
                if event == "photo":
                    vid, img = value
                    self.photos[vid] = img
                    button = self.buttons.get(vid)
                    if button and button.winfo_exists():
                        set_photo(button, img)
            self.app.root.after(150, poll)

        threading.Thread(target=worker, daemon=True).start()
        self.app.root.after(150, poll)
