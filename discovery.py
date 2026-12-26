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
        self.topic = None
        self.active_terms = []

    def reset(self):
        self.generation += 1
        self.pending = False
        self.photos = {}
        self.buttons = {}
        self.data = None
        self.message = ""

    def show(self):
        a = self.app
        try:
            config, rules = run.settings()
            run.validate(config, rules)
            cfg = config["finder"]
            if self.topic is None:
                self.topic = tk.StringVar(a.root, value=", ".join(cfg.get("keywords", [])))
        except (KeyError, ValueError, OSError):
            w.paragraph(a.body, "We couldn’t read your search settings.", w.BAD)
            w.button(a.body, "Edit search", lambda: a.show("Settings")).pack(anchor="w")
            return
        if self.data:
            self.results(config, rules)
            return
        import topics

        header = w.frame(a.body)
        header.pack(fill="x", pady=(0, 7))
        w.label(header, "DISCOVER", 12, w.LILAC, True).pack(side="left")
        w.button(header, "Setup & costs", self.open_guide, flat=True).pack(side="right")
        if self.key:
            w.button(header, "Forget key", self.forget, flat=True).pack(side="right")
        w.label(a.body, "What would you like to explore?", 29, w.TEXT, True).pack(
            anchor="w", pady=(0, 14)
        )
        panel = w.inset(w.card(a.body), 18, 15)
        w.label(panel, "Your topic", 15, w.SOFT, True).pack(anchor="w", pady=(0, 6))
        bar = w.frame(panel)
        bar.pack(fill="x")
        entry = tk.Entry(
            bar,
            textvariable=self.topic,
            bg=w.RAISED,
            fg=w.TEXT,
            insertbackground=w.GOLD,
            bd=0,
            highlightthickness=1,
            highlightcolor=w.GOLD,
            highlightbackground=w.LINE,
            font=(w.FACE, -18),
            width=10,
        )

        def validate():
            try:
                return ws.keyword_list(self.topic.get())
            except ws.SettingsError as exc:
                hint.config(
                    text="Choose a topic below or type your own."
                    if not self.topic.get().strip()
                    else str(exc),
                    fg=w.BAD,
                )
                entry.focus_set()
                return []

        def browse():
            terms = validate()
            if terms:
                webbrowser.open(
                    "https://www.youtube.com/results?" + urlencode({"search_query": terms[0]})
                )
                hint.config(
                    text="Back from YouTube? Paste a video in Preview links, or choose Find videos for ranked picks.",
                    fg=w.GOLD,
                )

        w.button(bar, "Open YouTube", browse, primary=True).pack(side="right", padx=(12, 0))
        entry.pack(fill="x", ipady=8)
        entry.bind("<Return>", lambda e: browse())
        hint = w.paragraph(panel, "", w.MUTED, 14, pady=(8, 0))

        def update(*_):
            multiple = "," in self.topic.get()
            hint.config(
                text="Open YouTube searches the first phrase in your browser. Find videos uses the list here."
                if multiple
                else "Open YouTube searches in your browser. Find videos shows picks here.",
                fg=w.MUTED,
            )

        update()
        trace = self.topic.trace_add("write", update)
        entry.bind("<Destroy>", lambda e: self.topic.trace_remove("write", trace))

        def use_example(term):
            self.topic.set(term)
            entry.focus_set()
            entry.selection_range(0, tk.END)

        w.label(a.body, "Try a topic", 16, w.SOFT, True).pack(anchor="w", pady=(5, 0))
        topics.suggestions(a.body, use_example)
        panel = w.inset(w.card(a.body), 18, 14)

        def rank():
            terms = validate()
            if terms:
                self.connect(self.for_topic(config, terms), rules)

        action = w.button(
            panel, "Searching…" if self.pending else "Find videos", rank, primary=bool(self.key)
        )
        action.pack(side="right", padx=(12, 0))
        if self.pending or a.pending:
            action.config(state="disabled")
        w.label(panel, "Get ranked picks", 19, w.TEXT, True).pack(anchor="w")
        w.paragraph(
            panel,
            f"Compare up to {cfg.get('preview_items', 5)} videos here. "
            + ("Connected for this session." if self.key else "Needs a free YouTube API key."),
            w.SOFT,
            14,
            pady=(4, 0),
        )
        if self.message:
            w.paragraph(a.body, self.message, w.GOLD, 14, pady=(0, 8))
        links = w.frame(a.body)
        links.pack(fill="x", pady=(0, 10))
        w.button(links, "Edit search", lambda: a.show("Settings")).pack(side="left")
        w.button(links, "Preview links", lambda: a.show("Preview links")).pack(side="left", padx=8)
        w.button(links, "Try demo", lambda: a.show("Finder"), flat=True).pack(side="left")

        more = w.disclosure(a.body, "How do ranked picks work?", compact=True)
        w.paragraph(
            more,
            "Viral Coach checks recent uploads and ranks matches by total views. A fast-growing video may still have fewer views. Use Why to compare picks.",
            w.SOFT,
            15,
            pady=(0, 6),
        )
        w.paragraph(
            more,
            "Use a YouTube Data API key from Google. It stays in memory for this session only. Never paste it into a chat.",
            w.SOFT,
            15,
        )
        w.button(more, "YouTube setup guide", self.open_guide).pack(side="left", pady=8)
        w.button(more, "Privacy & terms", lambda: a.document("PRIVACY.md"), flat=True).pack(
            side="left"
        )
        entry.focus_set()

    def open_guide(self):
        self.app.show("YouTube setup")

    def setup_guide(self):
        a = self.app
        a.title(
            "EXPLORE   /   SETUP",
            "Find videos for free",
            "Open YouTube searches in your browser. Nothing comes back automatically. "
            "For ranked picks inside Viral Coach, set up a free Google key once.",
            ("Back to search", self.show_again),
        )

        def step(title, text, link=None, url=None):
            box = w.inset(w.card(a.body), 16, 12)
            w.label(box, title, 17, w.TEXT, True).pack(anchor="w")
            w.paragraph(box, text, pady=(4, 0))
            if link:
                w.button(box, link, lambda: webbrowser.open(url)).pack(anchor="w", pady=(8, 0))

        step(
            "1    Enable YouTube Data API v3",
            "Sign in to Google Cloud. Select a project at the top or create one. "
            "Choose Enable. If you see Manage, the API is already on.",
            "Enable YouTube API ↗",
            "https://console.cloud.google.com/apis/library/youtube.googleapis.com",
        )
        step(
            "2    Create and restrict your key",
            "In the same project, choose Create credentials → API key. Open the key’s settings. "
            "Under API restrictions, choose Restrict key → YouTube Data API v3, then Save. "
            "Copy the key privately. Keep it out of screenshots and AI chats.",
            "Open Credentials ↗",
            "https://console.cloud.google.com/apis/credentials",
        )
        step(
            "3    Return here and search",
            "Choose Back to search. Enter a topic or separate phrases with commas. "
            "Choose Find videos, paste the key and review the terms. Select Agree & search to continue. "
            "You’ll need the key again after closing the app or choosing Forget key.",
        )

        def help_section(title, text):
            box = w.disclosure(a.body, title)
            w.paragraph(box, text)
            return box

        free = help_section(
            "Can I try it without a key?",
            "Choose Preview links and paste up to five public YouTube addresses, then Show previews. "
            "Try two NASA videos loads real examples. These previews are unranked. "
            "Try demo uses fictional examples offline.",
        )
        w.button(free, "Preview links", lambda: a.show("Preview links")).pack(anchor="w", pady=6)
        costs = help_section(
            "What does it cost? How many searches can I run?",
            "Viral Coach has no subscription. YouTube Data API searches are free within daily limits. "
            "Google normally allows 100 search requests per project per day. Viral Coach uses up to 30 "
            "and checks up to 50 new channels daily. Three phrases can use three searches. Refreshes count too. "
            "Limits reset at midnight Pacific time. Reaching the limit stops new searches without an extra charge. "
            "Choose Edit search → Search limits to adjust results per phrase and the number of picks.",
        )
        w.button(
            costs,
            "Check Google’s limits ↗",
            lambda: webbrowser.open(
                "https://developers.google.com/youtube/data/determine_quota_cost"
            ),
        ).pack(anchor="w", pady=6)
        help_section(
            "What makes a video a pick?",
            "The app checks uploads up to three minutes long that match your words and filters. "
            "It ranks by reported views, one pick per channel. This cannot predict a viral hit. "
            "Open a thumbnail to watch. Expand Why to compare. Use Refresh picks in a later hour "
            "and check Counts and timing to see how views changed.",
        )
        help_section(
            "Search failed or no videos appeared?",
            "Check your connection, the complete key, its project and the API restriction. "
            "If you reached the daily limit, try again tomorrow. For zero matches, try a broader phrase "
            "or lower minimum views in Edit search. For more help, open "
            + ("Ask an AI" if run.BUNDLED else "AI handoff")
            + " and review the technical report before sharing it. Never share the key or data folder.",
        )
        privacy = help_section(
            "What stays on my PC?",
            "Viral Coach holds the search key in memory during this session. Searching sends the key "
            "and terms to Google and loads YouTube thumbnails. Saved searches and viewing statistics "
            "stay local. My accounts tracks posts you enter or import, without social sign-ins.",
        )
        w.button(privacy, "Privacy & terms", lambda: a.document("PRIVACY.md")).pack(
            anchor="w", pady=6
        )
        w.button(a.body, "Return to my topic", self.show_again, primary=True).pack(
            anchor="w", pady=8
        )

    def for_topic(self, config, terms):
        cfg = config["finder"]
        keywords = [] if terms == ws.examples(cfg) else terms
        return dict(config, finder=dict(cfg, keywords=keywords))

    def results(self, config, rules):
        a = self.app
        data = self.data
        head = w.frame(a.body)
        head.pack(fill="x", pady=(0, 8))
        w.button(head, "New search", self.new_search).pack(side="right")
        if data["history"]:
            w.button(head, "Earlier picks", self.history, flat=True).pack(side="right", padx=6)
        w.label(head, "YouTube picks", 27, w.TEXT, True).pack(side="left")
        terms = self.active_terms
        subject = " · ".join(terms[:2]) + (" + more" if len(terms) > 2 else "")
        w.paragraph(
            a.body,
            (subject + "   /   " if subject else "") + "Ranked by total views",
            w.GOLD,
            16,
            pady=(0, 10),
        )
        bar = w.frame(a.body)
        bar.pack(fill="x", pady=(0, 10))
        if self.key:
            w.button(
                bar,
                "Refresh picks",
                lambda: self.connect(self.for_topic(config, terms), rules),
                primary=True,
            ).pack(side="left")
            w.button(bar, "Forget key", self.forget, flat=True).pack(side="right")
        w.button(bar, "Edit search", lambda: a.show("Settings"), flat=True).pack(side="left")
        if data["notes"]:
            w.paragraph(a.body, " ".join(data["notes"]), w.GOLD, 14)
        if not data["cards"]:
            w.paragraph(
                a.body,
                "No matches yet. Try a broader topic or lower the minimum views in Edit search.",
                w.TEXT,
                16,
                pady=(10, 15),
            )
        more = w.disclosure(a.body, "Search details", compact=True)
        w.paragraph(
            more,
            f"{data['hits']:,} search results    ·    {data['reviewed']:,} uploads checked    ·    {data['usage'][0]} searches today",
            w.SOFT,
            14,
        )
        w.paragraph(
            more,
            "One video per channel. Videos last up to three minutes. YouTube Shorts status is unknown.",
            w.MUTED,
            14,
            pady=(4, 0),
        )
        for item in data["cards"]:
            a.pick_row(item)

    def new_search(self):
        self.reset()
        self.show_again()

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
        popup.geometry("570x455")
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

        def guide():
            popup.destroy()
            self.open_guide()

        w.button(panel, "How do I get a free key?", guide, flat=True).pack(anchor="w")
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
        self.active_terms = ws.keyword_list(ws.filters(config["finder"])["keywords"])
        if self.topic is not None:
            self.topic.set(", ".join(self.active_terms))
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
