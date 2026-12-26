"""Windows desktop. Online actions require a user-initiated search or check."""

import json
import queue
import subprocess
import sys
import threading
import tkinter as tk
import tomllib
import webbrowser
from datetime import datetime
from tkinter import font, messagebox, simpledialog

import link_preview
import run
import widgets
import workspace as ws
from discovery import Discovery, watch_button
from message import cards, watch_url
from widgets import (
    BAD,
    BG,
    COLORS,
    GOLD,
    GOOD,
    INK,
    LILAC,
    LINE,
    MUTED,
    NAV,
    PANEL,
    RAISED,
    SOFT,
    TEXT,
    button,
    card,
    frame,
    inset,
    label,
    line,
    mark,
    paragraph,
)


class App:
    def __init__(self, root):

        self.root = root
        self.discovery = Discovery(self)
        if "Jost" in font.families(root):
            widgets.FACE = "Jost"
        root.title("Viral Coach")
        if run.BUNDLED:
            root.iconbitmap(str(run.ASSETS / "coach.ico"))
        root.configure(bg=BG)
        root.geometry(
            f"{min(1120, root.winfo_screenwidth() - 60)}x{min(790, root.winfo_screenheight() - 100)}"
        )
        root.minsize(820, 540)
        self.side = frame(root, PANEL, width=213)
        self.side.pack(side="left", fill="y")
        self.side.pack_propagate(False)
        brand = inset(self.side, 18, 28)
        mark(brand).pack(side="left")
        label(brand, "Viral Coach", 21, TEXT, True).pack(side="left", padx=(10, 0))
        line(self.side)
        label(self.side, "WORKSPACE", 12, MUTED, True).pack(anchor="w", padx=24, pady=(26, 10))
        self.menu = frame(self.side)
        self.menu.pack(fill="x", padx=10)
        footer = frame(self.side)
        footer.pack(side="bottom", fill="x", padx=20, pady=24)
        line(footer)
        label(footer, "Private workspace", 14, SOFT, True).pack(anchor="w", pady=(14, 3))
        label(footer, "You control sharing", 13, MUTED).pack(anchor="w")
        self.view = tk.Canvas(root, bg=BG, highlightthickness=0, yscrollincrement=16)
        self.scroll = tk.Scrollbar(root, command=self.view.yview)
        self.view.configure(yscrollcommand=self.scrollbar)
        self.view.pack(side="left", fill="both", expand=True)
        self.inner = frame(self.view)
        self.handle = self.view.create_window(0, 0, window=self.inner, anchor="nw")
        self.view.bind("<Configure>", lambda e: self.view.itemconfigure(self.handle, width=e.width))
        self.inner.bind(
            "<Configure>", lambda e: self.view.config(scrollregion=self.view.bbox("all"))
        )
        root.bind(
            "<MouseWheel>", lambda e: self.view.yview_scroll(-int(e.delta / 120) * 3, "units")
        )
        root.bind("<Prior>", lambda e: self.view.yview_scroll(-1, "pages"))
        root.bind("<Next>", lambda e: self.view.yview_scroll(1, "pages"))
        root.bind("<FocusIn>", self.reveal, add="+")
        self.navigation = (
            ("Video search", "Settings", "My accounts", "AI handoff", "Finder")
            if run.BUNDLED
            else NAV
        )
        for i, name in enumerate(self.navigation, 1):
            root.bind(f"<Control-Key-{i}>", lambda e, n=name: self.show(n))
        root.bind("<Escape>", lambda e: self.show(self.navigation[0]))
        self.page = ""
        self.pending = False
        self.live_text = ""
        self.live_rows = []
        self.fields = {}
        self.last = ws.last_demo()
        self.issue = ""
        self.saved = True
        try:
            cfg, _ = run.settings()
            self.picks, inbox, notes = run.simulate(ws.demo_settings(cfg))
            self.message = inbox[0]
            self.issue = " ".join(notes)
        except Exception:
            self.picks, self.message, self.issue = (
                [],
                "",
                "Check settings.toml before running the demo.",
            )
        self.save_label = "Save search" if run.BUNDLED else "Save & run demo"
        self.show("Video search" if run.BUNDLED else "Finder")

    def scrollbar(self, a, b):
        if float(a) <= 0 and float(b) >= 1:
            self.scroll.pack_forget()
        elif not self.scroll.winfo_manager():
            self.scroll.pack(side="right", fill="y")
        self.scroll.set(a, b)

    def reveal(self, e):
        if not str(e.widget).startswith(str(self.inner) + "."):
            return
        y = e.widget.winfo_rooty() - self.view.winfo_rooty()
        if y < 0 or y + e.widget.winfo_height() > self.view.winfo_height():
            top = e.widget.winfo_rooty() - self.inner.winfo_rooty()
            self.view.yview_moveto(max(0, top - 60) / max(1, self.inner.winfo_height()))

    def show(self, name, force=False):
        if not force and self.page == "Settings" and self.changed():
            if not messagebox.askyesno("Unsaved changes", "Discard your edits?", parent=self.root):
                return
        self.page = name
        for parent in (self.menu, self.inner):
            for widget in parent.winfo_children():
                widget.destroy()
        for i, n in enumerate(self.navigation, 1):
            active = n == name or (n == "Finder" and name == "Message")
            b = button(
                self.menu,
                {
                    "Finder": "Offline demo",
                    "AI handoff": "Ask an AI",
                    "Settings": "Search settings",
                    "Video search": "Explore",
                }.get(n, n)
                if run.BUNDLED
                else n,
                lambda v=n: self.show(v),
                flat=True,
                active=active,
            )
            b.pack(fill="x", pady=3)
        self.body = inset(self.inner, 30, 28)
        {
            "Finder": self.finder,
            "Video search": self.discovery.show,
            "YouTube setup": self.discovery.setup_guide,
            "Preview links": lambda: link_preview.LinkPage(self),
            "Message": self.preview,
            "AI handoff": self.ai,
            "Settings": self.preferences,
            "Connections": self.connections,
            "My accounts": self.accounts,
        }[name]()
        self.view.yview_moveto(0)

    def title(self, small, title, desc, action=None):
        label(self.body, small, 12, LILAC, True).pack(anchor="w")
        row = frame(self.body)
        row.pack(fill="x", pady=(6, 4))
        if action:
            button(row, *action, primary=True).pack(side="right")
        label(row, title, 32, TEXT, True).pack(side="left")
        paragraph(self.body, desc, pady=(0, 20))

    def trial(self):
        result = ws.run_trial()
        self.picks, self.message, self.last = result.picks, result.message, result.receipt
        self.issue, self.saved = result.issue, result.saved
        self.show("Finder", True)

    def finder(self):
        self.title(
            "OFFLINE DEMO",
            "Sample videos",
            "These fictional examples show how picks are ranked. Nothing is sent.",
            ("Run demo", self.trial),
        )
        box = card(self.body)
        color = (
            BAD
            if self.issue or (self.last and not self.last["passed"])
            else GOOD
            if self.last
            else LILAC
        )
        frame(box, color, width=4).pack(side="left", fill="y")
        header = inset(box, 18, 14)
        if self.issue:
            headline, note = "Demo needs attention", self.issue
        elif self.last:
            date = (
                datetime.fromisoformat(self.last["checked_at"])
                .astimezone()
                .strftime("%d %b %Y, %H:%M:%S")
            )
            headline = ("Demo passed" if self.last["passed"] else "Demo failed") + "   ·   " + date
            note = (
                f"{self.last['picks']} picks   /   2 starts   /   1 simulated delivery   /   Nothing sent"
                if self.last["passed"]
                else "Run the demo again to see what needs attention."
            )
        else:
            headline, note = (
                "Ready to try",
                "Open a title or choose Why to see what earned its place.",
            )
        label(header, headline, 17, color, True).pack(anchor="w")
        paragraph(header, note, pady=(4, 0))
        if not self.saved:
            paragraph(
                header, "Result could not be saved. Extract the folder somewhere writable.", BAD
            )
        row = frame(self.body)
        row.pack(fill="x", pady=(6, 12))
        label(row, "Sample picks", 21, TEXT, True).pack(side="left")
        button(row, "Search YouTube", lambda: self.show("Video search"), primary=True).pack(
            side="right", padx=(10, 0)
        )
        if self.message:
            button(row, "Message preview", lambda: self.show("Message")).pack(side="right")
        if not self.picks and not self.issue:
            paragraph(
                self.body,
                "No fictional examples match. Your search is saved. Choose Search YouTube to look for real videos.",
            )
            button(self.body, "Adjust filters", lambda: self.show("Settings")).pack(
                anchor="w", pady=10
            )
        for item in cards(self.picks):
            self.pick_row(item)
        paragraph(
            self.body,
            "Select Why to see how each pick compares with the next candidate.",
            MUTED,
            14,
            pady=(12, 0),
        )

    def pick_row(self, item):
        """Only a separately validated live URL can leave the application."""
        row = frame(self.body, PANEL)
        row.pack(fill="x", pady=(0, 5))
        content = inset(row, 16, 11)
        topic = item["topic"]
        url = item["url"]
        if self.page == "Video search" and url and url == watch_url(url.rsplit("=", 1)[-1]):
            self.video_row(content, row, item)
            return
        icon = mark(content, topic)
        icon.pack(side="left", padx=(0, 14))
        if url and url == watch_url(url.rsplit("=", 1)[-1]):
            button(content, "YouTube", lambda: webbrowser.open(url)).pack(
                side="right", padx=(12, 0)
            )
        number = frame(content)
        number.pack(side="right", padx=(10, 0))
        label(number, f"{item['views']:,}", 18, TEXT, True).pack(anchor="e")
        label(number, "views", 13, MUTED).pack(anchor="e")
        middle = frame(content)
        middle.pack(side="left", fill="x", expand=True)
        details = frame(row, RAISED)
        self.evidence(details, item)

        def toggle():
            if details.winfo_manager():
                details.pack_forget()
            else:
                details.pack(fill="x")
                if row.winfo_ismapped():
                    widgets.reveal_section(row)

        why = button(content, f"Why #{item['position']}", toggle)
        why.configure(padx=10, pady=6, fg=GOLD)
        why.pack(side="right", before=number, padx=(10, 0))
        title = button(middle, item["title"], toggle, flat=True)
        title.config(padx=0, pady=0, font=(widgets.FACE, -16, "bold"), justify="left")
        title.pack(fill="x")
        middle.bind("<Configure>", lambda e: title.configure(wraplength=max(140, e.width - 12)))
        sub = frame(middle)
        sub.pack(fill="x")
        text = (
            "Filter · " + item["keyword"]
            if url
            else topic.upper()
            if topic == "ai"
            else topic.capitalize()
        )
        label(sub, text, 14, COLORS.get(topic, LILAC), True).pack(side="left")
        label(sub, "    /    " + item["channel"], 14, MUTED).pack(side="left")
        for w in (
            row,
            content,
            number,
            middle,
            sub,
            *sub.winfo_children(),
            *number.winfo_children(),
            icon,
        ):
            w.configure(cursor="hand2")
            w.bind("<Button-1>", lambda e: toggle())

    def video_row(self, content, row, item):
        watch_button(content, item, self.discovery)
        right = frame(content)
        right.pack(side="left", fill="x", expand=True)
        details = frame(row, RAISED)
        self.evidence(details, item)

        def toggle():
            if details.winfo_manager():
                details.pack_forget()
            else:
                details.pack(fill="x")
                if row.winfo_ismapped():
                    widgets.reveal_section(row)

        title = button(right, item["title"], toggle, flat=True)
        title.config(padx=0, pady=0, font=(widgets.FACE, -17, "bold"), justify="left")
        title.pack(fill="x")
        right.bind("<Configure>", lambda e: title.configure(wraplength=max(170, e.width - 12)))
        paragraph(
            right,
            f"{item['channel']}   ·   {item['seconds']}s",
            SOFT,
            14,
            pady=(4, 5),
        )
        bar = frame(right)
        bar.pack(fill="x")
        button(bar, f"Why #{item['position']}", toggle).pack(side="right")
        paragraph(bar, f"{item['views']:,} views   /   {item['keyword']}", GOLD, 15, pady=7)
        link_preview.visible_link(right, item["url"])
        actions = frame(right)
        actions.pack(fill="x")
        link_preview.copy_button(actions, item["url"])

    def accounts(self):
        from account_ui import AccountsPage

        AccountsPage(self, run.ROOT / "data")

    def evidence(self, details, item):
        body = inset(details, 18, 13)

        def note(text, color=SOFT):
            paragraph(body, text, color, 14, pady=(0, 5))

        def readings(row):
            readings = row["observations"]
            if readings:
                trace = "     →     ".join(
                    f"{datetime.fromisoformat(stamp):%d %b %H:%M}   {count:,}"
                    for stamp, count in readings
                )
                note(trace, GOOD)
                if self.page == "Finder" and not row["url"] and len(readings) > 1:
                    from accounts import speeds

                    rates = speeds(
                        {
                            datetime.fromisoformat(stamp).strftime("%Y-%m-%d %H:%M"): count
                            for stamp, count in readings
                        }
                    )
                    note(
                        "Demo pace   ·   "
                        + "   →   ".join(f"{v:,.1f}" for v in rates)
                        + " views per hour",
                        LILAC,
                    )
            if len(readings) < 2:
                note("One reading cannot show growth. Preview again in a later hour.", MUTED)

        metric = (
            "reported views" if item["score"] is None else f"estimated score ({item['score']:.1f}×)"
        )
        note(
            f"#{item['position']} of {item['eligible']} eligible channels by {metric}   ·   One per channel",
            GOLD,
        )
        rival = item["alternative"]
        reason = item["reason"]
        if rival and item["score"] is None and item["views"] != rival["views"]:
            reason = f"It had {item['views']:,} views. The first video left out, from {rival['channel']}, had {rival['views']:,}."
        note(f"Matched “{item['keyword']}” in the {item['field']}. " + reason, TEXT)
        actions = frame(body)
        actions.pack(fill="x", pady=(0, 4))
        body = widgets.disclosure(body, "Counts and timing", compact=True)
        widgets.view_chart(body, item, rival)
        if self.page == "Finder" and rival:
            left = item["observations"][-2:]
            right = rival["observations"][-2:]
            if len(left) == 2 and [r[0] for r in left] == [r[0] for r in right]:
                gains = [series[1][1] - series[0][1] for series in (left, right)]
                if gains[1] > gains[0] >= 0:
                    note(
                        f"{rival['channel']} gained {gains[1]:,} views between the last two checks. {item['channel']} gained {gains[0]:,}.",
                        TEXT,
                    )
        subscribers = item["subscribers"]
        audience = "Subscribers unknown" if subscribers is None else f"{subscribers:,} subscribers"
        note(f"Posted {item['posted']} UTC   ·   {item['seconds']}s   ·   {audience}")
        stats = [f"{item[k]:,} {k}" for k in ("likes", "comments") if item.get(k) is not None]
        if stats:
            note("    ·    ".join(stats))
        history = "   /   ".join("unknown" if v is None else f"{v:,}" for v in item["previous"])
        note("Previous video views   ·   " + (history or "unavailable"), MUTED)
        if item.get("related"):
            note(
                "Other channels matching this phrase   ·   " + "   /   ".join(item["related"]),
                LILAC,
            )
        if item["same_channel"] is not None:
            note(f"Another match on this channel had {item['same_channel']:,} views.")
        line(body)
        label(body, "View readings   /   UTC", 15, LILAC, True).pack(anchor="w", pady=(9, 4))
        readings(item)
        if rival:
            score = "" if rival["score"] is None else f"   ·   estimated {rival['score']:.1f}×"
            note(
                f"First outside the list   ·   {rival['channel']}   ·   {rival['views']:,} views{score}",
                GOLD,
            )
            note(f"{rival['title']}   ·   posted {rival['posted']} UTC", TEXT)
            readings(rival)
        note(
            "Compare the times between readings. The ranking does not predict future growth.", MUTED
        )
        url = item["url"]
        if self.page != "Video search":
            link_preview.copy_button(actions, url)
        alt = rival and rival["url"]
        if alt and alt == watch_url(alt.rsplit("=", 1)[-1]):
            button(actions, "Watch alternative", lambda: webbrowser.open(alt)).pack(side="left")

    def preview(self):
        self.title(
            "FINDER   /   OFFLINE DEMO",
            "Message preview",
            "This simulated message uses fictional data. Real YouTube picks include watch links.",
            ("Back to finder", lambda: self.show("Finder")),
        )
        box = inset(card(self.body))
        paragraph(box, self.message, TEXT, 16)

    def changed(self):
        return any(v.get() != self.form_start[k] for k, v in self.fields.items())

    def filter_buttons(self):
        for child in self.filters_box.winfo_children():
            child.destroy()
        bar = frame(self.filters_box)
        bar.pack(fill="x")
        button(bar, "Save as…", self.save_filter).pack(side="left")
        button(bar, "Use examples", self.restore_defaults).pack(side="left", padx=8)
        try:
            saved = ws.searches()
        except (OSError, ws.SettingsError):
            self.hint = paragraph(
                self.filters_box, "Cannot read saved filters. Check data/searches.json.", BAD
            )
            return
        self.hint = paragraph(
            self.filters_box,
            "Saved searches stay on this PC. Choose one to reuse its settings.",
            MUTED,
            14,
            pady=(8, 0),
        )
        for name in saved:
            row = frame(self.filters_box)
            row.pack(fill="x", pady=(6, 0))
            button(row, "Remove", lambda n=name: self.delete_filter(n), flat=True).pack(
                side="right"
            )
            button(
                row,
                "Load   /   " + name,
                lambda n=name: self.load_filter(n),
                flat=True,
                active=True,
            ).pack(fill="x")

    def save_filter(self):
        name = simpledialog.askstring(
            "Save filters", "Name this set of search filters", parent=self.root
        )
        if name is None:
            return
        try:
            ws.save_search(name, {k: v.get() for k, v in self.fields.items()})
        except (OSError, ws.SettingsError) as exc:
            messagebox.showerror(
                "Cannot save filters",
                str(exc) if isinstance(exc, ws.SettingsError) else "Check folder access.",
                parent=self.root,
            )
            return
        self.filter_buttons()
        self.hint.config(
            text=f"Saved locally. Choose {self.save_label} to apply these filters.", fg=GOOD
        )

    def apply_filter(self, values):
        old_terms = [v for k, v in values.items() if k.startswith("topics.")]
        if old_terms and "keywords" not in values:
            values = {**values, "keywords": ", ".join(old_terms)}
        for key, value in values.items():
            if key in self.fields and key != "send_at":
                self.fields[key].set(value)
        self.hint.config(
            text=f"Review your changes, then choose {self.save_label} to apply them.", fg=GOLD
        )
        self.view.yview_moveto(0)

    def restore_defaults(self):
        cfg = tomllib.loads((run.ASSETS / "settings.toml").read_text(encoding="utf-8"))
        self.apply_filter(ws.filters(cfg["finder"]))

    def load_filter(self, name):
        try:
            self.apply_filter(ws.searches()[name])
        except (KeyError, OSError, ws.SettingsError):
            self.filter_buttons()

    def delete_filter(self, name):
        if messagebox.askyesno(
            "Remove saved filters", f"Remove “{name}” from your saved sets?", parent=self.root
        ):
            try:
                ws.remove_search(name)
                self.filter_buttons()
            except (OSError, ws.SettingsError):
                messagebox.showerror(
                    "Cannot remove filters", "Check folder access.", parent=self.root
                )

    def preferences(self):
        self.fields, self.initial = {}, {}
        try:
            self.original = run.settings_path().read_bytes()
            cfg = tomllib.loads(self.original.decode())["finder"]
            for required in (
                "items",
                "send_at",
                "min_views",
                "look_back_days",
                "min_subscribers",
                "max_subscribers",
                "topics",
            ):
                if required not in cfg:
                    raise ValueError()
        except Exception:
            self.title(
                "PREFERENCES",
                "Finder settings",
                "Restore settings.toml from the original ZIP and reopen this page.",
            )
            return
        self.title(
            "PREFERENCES",
            "Search settings",
            "Save your topics here. Open a section below to fine-tune your search.",
            (self.save_label, self.save),
        )
        try:
            groups = [
                ("items", "Picks per day  (1–5)"),
                ("send_at", "Daily time  (24-hour)"),
                ("min_views", "Minimum views"),
                ("look_back_days", "Days to search  (1–28)"),
                ("min_subscribers", "Minimum subscribers"),
                ("max_subscribers", "Maximum subscribers"),
            ]
            breadth = [
                ("keyword_hits", "Results per keyword  (1–50)"),
                ("uploads_per_channel", "Uploads per channel  (10–50)"),
                ("searches_per_day", "Daily searches  (0–30)"),
            ]
            if run.BUNDLED:
                groups = groups[2:]
            breadth.append(("preview_items", "Live picks to show  (1–20)"))
            self.initial = {**ws.filters(cfg), "send_at": cfg["send_at"]}
        except Exception:
            paragraph(
                self.body,
                "Cannot read settings.toml. Restore a valid settings file and reopen this page.",
                BAD,
            )
            return

        def field(parent, key, name, i, cols):
            f = frame(parent)
            f.grid(row=i // cols, column=i % cols, sticky="ew", padx=8, pady=6)
            parent.grid_columnconfigure(i % cols, weight=1, uniform="fields")
            label(f, name, 14, SOFT, True).pack(anchor="w", pady=(0, 5))
            var = self.fields[key] = tk.StringVar(self.root, value=self.initial[key])
            entry = tk.Entry(
                f,
                textvariable=var,
                bg=RAISED,
                fg=TEXT,
                insertbackground=GOLD,
                selectbackground=LILAC,
                selectforeground=INK,
                bd=0,
                highlightthickness=1,
                highlightcolor=GOLD,
                highlightbackground=LINE,
                font=(widgets.FACE, -16),
                width=10,
            )
            entry.pack(fill="x", ipady=6)
            entry.bind("<Return>", lambda e: self.save())
            return entry

        panel = inset(card(self.body), 12, 10)
        top = frame(panel)
        top.pack(fill="x", padx=8)
        label(top, "What should we look for?", 19, TEXT, True).pack(side="left")

        def clear():
            self.fields["keywords"].set("")
            terms.focus_set()

        button(top, "Start fresh", clear).pack(side="right")
        label(panel, "Keywords or phrases, separated by commas", 14, SOFT, True).pack(
            anchor="w", padx=8
        )
        value = self.fields["keywords"] = tk.StringVar(self.root, value=self.initial["keywords"])
        terms = tk.Text(
            panel,
            height=3,
            width=20,
            wrap="word",
            font=(widgets.FACE, -16),
            bg=RAISED,
            fg=TEXT,
            insertbackground=GOLD,
            bd=0,
            padx=9,
            pady=6,
        )
        terms.pack(fill="x", padx=8, pady=6)
        self.topic_error = label(panel, "", 14, BAD)
        if self.discovery.topic is not None:
            draft = self.discovery.topic.get().strip()
            if draft or run.BUNDLED:
                value.set(draft)
        self.form_start = {**self.initial, "keywords": value.get()}

        def display(*_):
            self.topic_error.pack_forget()
            if terms.get("1.0", "end-1c") != value.get():
                terms.delete("1.0", "end")
                terms.insert("1.0", value.get())
                terms.edit_modified(False)

        def sync(event):
            if terms.edit_modified():
                terms.edit_modified(False)
                value.set(terms.get("1.0", "end-1c").replace("\n", ", "))

        display()
        terms.bind("<<Modified>>", sync)
        terms.bind("<Tab>", lambda e: (terms.tk_focusNext().focus_set(), "break")[1])
        value.trace_add("write", display)
        paragraph(
            panel,
            "One topic is enough. Add more phrases with commas.",
            MUTED,
            14,
            padx=8,
        )
        self.filters_box = widgets.disclosure(self.body, "Saved searches")
        self.filter_buttons()
        self.limits = widgets.disclosure(self.body, "Search limits", expanded=False)
        grid = inset(self.limits, 0, 0)
        for i, (key, name) in enumerate(breadth):
            field(grid, key, name, i, 2)
        self.search_note = paragraph(self.limits, "", LILAC, 14, padx=8, pady=(0, 8))

        def update_scope(*_):
            try:
                words = ws.keyword_list(self.fields["keywords"].get())
                cap = int(self.fields["searches_per_day"].get())
                hits = int(self.fields["keyword_hits"].get())
                depth = int(self.fields["uploads_per_channel"].get())
                if not (0 <= cap <= 30 and 1 <= hits <= 50 and 10 <= depth <= 50):
                    raise ValueError
                n = min(
                    cap,
                    len(words)
                    * max(
                        1, len(tomllib.loads(self.original.decode())["general"]["topics_languages"])
                    ),
                )
                desc = (
                    f"Up to {n * hits} search results per scan ({n} searches × {hits}), then up to {depth} recent uploads per channel. Duplicates and daily limits can reduce the total."
                    if cap
                    else "Discovery paused. Only saved or pinned channels will be checked."
                )
            except ValueError:
                desc = "Enter your keywords and choose numbers in the ranges above."
            self.search_note.config(text=desc)

        for key in ("keywords", *(k for k, _ in breadth)):
            self.fields[key].trace_add("write", update_scope)
        update_scope()
        self.criteria = widgets.disclosure(
            self.body,
            "Video age, views and channel size" if run.BUNDLED else "Video filters and schedule",
            expanded=False,
        )
        grid = inset(self.criteria, 0, 0)
        for i, (key, name) in enumerate(groups):
            field(grid, key, name, i, 2)
        self.warning = label(self.body, "", 14, BAD, True, wraplength=490)
        self.warning.pack(anchor="w")
        bar = frame(self.body)
        bar.pack(fill="x", pady=(6, 10))
        if not run.BUNDLED:
            button(bar, self.save_label, self.save, primary=True).pack(side="left")
        button(bar, "Discard edits", lambda: self.show("Settings", True)).pack(side="left", padx=10)
        if not run.BUNDLED:
            paragraph(
                self.body,
                "If you already scheduled the finder, update its daily trigger in Task Scheduler too.",
                MUTED,
                14,
            )

    def save(self):
        try:
            ws.keyword_list(self.fields["keywords"].get())
        except ws.SettingsError as exc:
            self.topic_error.config(text=str(exc))
            self.topic_error.pack(anchor="w", padx=8)
            self.view.yview_moveto(0)
            return
        try:
            ws.edit(
                self.original,
                {k: v.get() for k, v in self.fields.items() if v.get() != self.initial[k]},
            )
        except (ws.SettingsError, OSError) as exc:
            self.limits.expand()
            self.criteria.expand()
            self.warning.config(
                text=str(exc)
                if isinstance(exc, ws.SettingsError)
                else "Cannot save. Check folder access."
            )
            self.root.update_idletasks()
            self.view.yview_moveto(1)
            return
        self.discovery.reset()
        if self.discovery.topic is not None:
            self.discovery.topic.set(self.fields["keywords"].get().strip())
        self.live_rows = []
        self.live_text = ""
        if run.BUNDLED:
            self.discovery.message = "Saved. Your search is ready."
            self.show("Video search", True)
        else:
            self.trial()

    def connections(self):
        self.title(
            "OWNER SETUP",
            "Connections",
            "The demo works without accounts. These steps are only for trying real YouTube results.",
        )
        state = ws.snapshot()
        box = inset(card(self.body))
        label(box, "1    Prepare Windows", 18, TEXT, True).pack(anchor="w")
        paragraph(
            box,
            "Use Python 3.12 or newer. Follow the setup guide to prepare a private Python environment with tzdata and keyring.",
            pady=(5, 12),
        )
        links = frame(box)
        links.pack(fill="x")
        button(links, "Open setup guide", lambda: self.document("README.md")).pack(side="left")
        button(links, "Privacy & terms", lambda: self.document("PRIVACY.md")).pack(
            side="left", padx=8
        )
        missing = [pkg for pkg in ("tzdata", "keyring") if pkg + "_missing" in state["readiness"]]
        readiness = (
            "Missing for live use: " + ", ".join(missing) if missing else "Live packages available"
        )
        paragraph(
            box,
            f"Python {sys.version_info.major}.{sys.version_info.minor}    /    {readiness}",
            LILAC,
            14,
            pady=(10, 0),
        )
        box = inset(card(self.body))
        label(box, "2    Connect your own accounts", 18, TEXT, True).pack(anchor="w")
        paragraph(
            box,
            "Use one restricted YouTube key and a private Telegram bot. Only the owner enters credentials in setup.py. Never paste them into a chat.",
            pady=(5, 8),
        )
        paragraph(
            box,
            "Preferences saved. Credentials have not been checked here."
            if state["preferences_set"]
            else "Setup is incomplete. Follow the guide before running a connection check.",
            LILAC,
            14,
        )
        box = inset(card(self.body))
        label(box, "3    Check and preview", 18, TEXT, True).pack(anchor="w")
        paragraph(
            box,
            "These buttons contact the services and use quota. They never send Telegram messages. Use the guide for scheduling after you review the results.",
            pady=(5, 12),
        )
        bar = frame(box)
        bar.pack(fill="x")
        for cmd, title in (("check", "Check connections"), ("preview", "Preview real picks")):
            b = button(bar, title, lambda c=cmd: self.read_live(c), primary=cmd == "check")
            b.pack(side="left", padx=(0, 12))
            if self.pending or state["readiness"]:
                b.config(state="disabled", disabledforeground=MUTED, bg=RAISED, cursor="arrow")
        if self.live_text:
            paragraph(box, self.live_text, TEXT, 15, pady=(12, 0))
        if self.live_rows:
            paragraph(
                self.body,
                "YouTube uploads up to 3 minutes. Shorts status unknown. Select a title for details.",
                LILAC,
                pady=(0, 10),
            )
            for row in self.live_rows:
                self.pick_row(row)

    def read_live(self, command):
        if self.pending or command not in ("check", "preview"):
            return
        if not messagebox.askokcancel(
            "Use real accounts?",
            "This reads live data with your saved credentials and uses quota. Nothing will be sent to Telegram.",
            parent=self.root,
        ):
            return
        self.pending = True
        self.live_rows = []
        self.live_text = "Reading… You can use the other pages while you wait."
        self.show("Connections")
        result = queue.Queue()

        def work():
            try:
                exe = sys.executable
                action = "preview-cards" if command == "preview" else command
                proc = subprocess.run(
                    [str(exe), "-X", "utf8", "-B", str(run.ROOT / "run.py"), action],
                    cwd=run.ROOT,
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=600,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                output = proc.stdout.decode("utf-8", errors="replace").strip()
                result.put(output or "Check the setup guide and network connection.")
            except Exception:
                result.put("No result. Check the setup guide and network connection.")

        def poll():
            if result.empty():
                self.root.after(150, poll)
                return
            self.pending = False
            self.live_text = result.get()
            if command == "preview":
                try:
                    response = json.loads(self.live_text)
                    self.live_rows = response["cards"]
                    searches, units = response["usage"]
                    self.live_text = "  ".join(
                        [
                            f"YouTube   /   {searches} searches   /   {units} units today",
                            *response["notes"],
                        ]
                    )
                    if not self.live_rows:
                        self.live_text += "\nNo video matches these filters yet."
                except (ValueError, KeyError, TypeError):
                    self.live_rows = []
                    self.live_text = "Preview unavailable. Check setup and your connection."
            if self.page == "Connections":
                self.show("Connections")
                self.root.update_idletasks()
                self.view.yview_moveto(0.6)

        threading.Thread(target=work, daemon=True).start()
        self.root.after(150, poll)

    def document(self, name):
        text = (run.ASSETS / name).read_text(encoding="utf-8")
        popup = tk.Toplevel(self.root)
        popup.title(name)
        popup.geometry("740x580")
        popup.configure(bg=PANEL)
        scroll = tk.Scrollbar(popup)
        scroll.pack(side="right", fill="y")
        field = tk.Text(
            popup,
            wrap="word",
            font=("Consolas", -15),
            bg=PANEL,
            fg=TEXT,
            padx=20,
            pady=20,
            bd=0,
            yscrollcommand=scroll.set,
        )
        field.insert("1.0", text)
        field.config(state="disabled")
        field.pack(fill="both", expand=True)
        scroll.configure(command=field.yview)
        popup.bind("<Escape>", lambda e: popup.destroy())

    def ai(self):
        self.handoff = ws.brief()
        if run.BUNDLED:
            snapshot = ws.snapshot()
            self.handoff = (
                "Viral Coach   /   Windows desktop\nExplain the offline check. Keep my account information private.\n\n"
                + json.dumps(
                    {
                        k: snapshot[k]
                        for k in ("schema", "settings_valid", "last_demo", "live_verified")
                    },
                    indent=2,
                )
            )
        self.title(
            "PRIVATE   /   OPTIONAL",
            "Ask an AI",
            "Pick a question, then paste it into the assistant you trust.",
        )
        prompts = [
            (
                "Choose keywords",
                "Ask me what audience I want to reach. Suggest five YouTube search phrases for Viral Coach, separated by commas, then explain which to try first.",
            ),
            (
                "Compare videos",
                "Help me compare two short videos. Ask about the topic, age, views and when I checked each one. Explain what the numbers support and suggest one follow-up check.",
            ),
            (
                "Understand my posts",
                "Help me interpret the numbered posts in my Viral Coach report. Compare views per hour and flag short intervals. Suggest one experiment to try next. Do not ask for names or sign-in details.",
            ),
        ]

        def copy_question(question):
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(question)
                self.feedback.config(text="Question copied. Paste it into your assistant.", fg=GOOD)
            except tk.TclError:
                self.feedback.config(text="Clipboard unavailable.", fg=BAD)

        for title, question in prompts:
            box = inset(card(self.body), 16, 12)
            button(box, "Copy question", lambda q=question: copy_question(q)).pack(
                side="right", padx=(10, 0)
            )
            label(box, title, 17, TEXT, True).pack(anchor="w")
            more = widgets.disclosure(box, "See question", compact=True)
            paragraph(more, question, SOFT, 14)
        self.feedback = label(
            self.body,
            "Questions contain no account details or video titles.",
            14,
            GOOD,
        )
        self.feedback.pack(anchor="w", pady=(0, 15))
        box = self.report_details = widgets.disclosure(
            self.body, "Preview report for technical help"
        )
        button(box, "Copy report", self.copy, primary=True).pack(anchor="w", pady=(0, 8))
        text = paragraph(box, self.handoff, SOFT, 14)
        text.config(font=("Consolas", -14))
        button(box, "Read AI instructions", lambda: self.document("AI-INSTRUCTIONS.md")).pack(
            anchor="w"
        )
        paragraph(
            self.body,
            "To share post numbers, go to My accounts → View posts → Preview AI report.",
            MUTED,
            14,
            pady=(12, 0),
        )

    def copy(self):
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.handoff)
            self.feedback.config(
                text="Copied. Paste the report into the assistant you choose.", fg=GOOD
            )
        except tk.TclError:
            self.feedback.config(text="Clipboard unavailable. Try copying again.", fg=BAD)


if __name__ == "__main__":
    import os

    root = tk.Tk()
    if os.environ.get("VC_WINDOW_CHECK") == "1":
        root.withdraw()
        app = App(root)
        for screen in (*app.navigation, "YouTube setup"):
            app.show(screen, True)
            root.update_idletasks()
        root.destroy()
        if sys.stdout:
            print("Finder window initialized.")
        raise SystemExit(bool(app.issue))
    app = App(root)
    root.protocol(
        "WM_DELETE_WINDOW",
        lambda: (
            root.destroy()
            if app.page != "Settings"
            or not app.changed()
            or messagebox.askyesno("Unsaved changes", "Discard edits and close?")
            else None
        ),
    )
    root.mainloop()
