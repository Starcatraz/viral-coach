"""A local Windows front end. Only the Connections screen can request a live read."""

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

import run
import widgets
import workspace as ws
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
        if "Jost" in font.families(root):
            widgets.FACE = "Jost"
        root.title("Viral Coach")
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
        label(footer, "Windows trial", 14, SOFT, True).pack(anchor="w", pady=(14, 3))
        label(footer, "No sending from app", 13, MUTED).pack(anchor="w")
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
        for i, name in enumerate(NAV, 1):
            root.bind(f"<Control-Key-{i}>", lambda e, n=name: self.show(n))
        root.bind("<Escape>", lambda e: self.show("Finder"))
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
            self.picks, inbox, notes = run.simulate(cfg["finder"])
            self.message = inbox[0]
            self.issue = " ".join(notes)
        except Exception:
            self.picks, self.message, self.issue = (
                [],
                "",
                "Check settings.toml before running the demo.",
            )
        self.show("Finder")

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
        for i, n in enumerate(NAV, 1):
            active = n == name or (n == "Finder" and name == "Message")
            b = button(self.menu, n, lambda v=n: self.show(v), flat=True, active=active)
            b.pack(fill="x", pady=3)
        self.body = inset(self.inner, 30, 28)
        {
            "Finder": self.finder,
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
            "Shorts finder",
            "Explore fictional Shorts and test delivery without contacting YouTube or Telegram.",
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
                "Run the demo to check that two starts produce just one message.",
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
        if self.message:
            button(row, "Message preview", lambda: self.show("Message")).pack(side="right")
        if not self.picks and not self.issue:
            paragraph(
                self.body,
                "No picks match. Check your English terms, view minimum and subscriber range.",
            )
            button(self.body, "Adjust filters", lambda: self.show("Settings")).pack(
                anchor="w", pady=10
            )
        for item in cards(self.picks):
            self.pick_row(item)
        paragraph(
            self.body,
            "Select Why to compare each pick with the first video left out. Real links appear in Connections.",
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
        icon = mark(content, topic)
        icon.pack(side="left", padx=(0, 14))
        url = item["url"]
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
            if len(readings) < 2:
                note("One reading cannot show growth. Preview again in a later hour.", MUTED)

        metric = (
            "reported views" if item["score"] is None else f"estimated score ({item['score']:.1f}×)"
        )
        note(
            f"#{item['position']} of {item['eligible']} eligible channels by {metric}   ·   One per channel",
            GOLD,
        )
        note(item["reason"], TEXT)
        subscribers = item["subscribers"]
        audience = "Subscribers unknown" if subscribers is None else f"{subscribers:,} subscribers"
        note(
            f"Matched “{item['keyword']}” in the {item['field']}   ·   {item['posted']} UTC   ·   {item['seconds']}s   ·   {audience}"
        )
        history = "   /   ".join("unknown" if v is None else f"{v:,}" for v in item["previous"])
        note("Previous video views   ·   " + (history or "unavailable"), MUTED)
        if item["same_channel"] is not None:
            note(f"Another match on this channel had {item['same_channel']:,} views.")
        line(body)
        label(body, "View readings   /   UTC", 15, LILAC, True).pack(anchor="w", pady=(9, 4))
        readings(item)
        rival = item["alternative"]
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
        actions = frame(body)
        actions.pack(fill="x")
        url = item["url"]
        if url and url == watch_url(url.rsplit("=", 1)[-1]):

            def copy_link():
                try:
                    self.root.clipboard_clear()
                    self.root.clipboard_append(url)
                    copy.config(text="Link copied")
                except tk.TclError:
                    copy.config(text="Copy failed")

            copy = button(actions, "Copy link", copy_link)
            copy.pack(side="left", padx=(0, 10))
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
        return any(v.get() != self.initial[k] for k, v in self.fields.items())

    def filter_buttons(self):
        for child in self.filters_box.winfo_children():
            child.destroy()
        bar = frame(self.filters_box)
        bar.pack(fill="x")
        button(bar, "Save filters as…", self.save_filter).pack(side="left")
        button(bar, "Reset filters", self.restore_defaults).pack(side="left", padx=8)
        try:
            saved = ws.searches()
        except (OSError, ws.SettingsError):
            self.hint = paragraph(
                self.filters_box, "Cannot read saved filters. Check data/searches.json.", BAD
            )
            return
        self.hint = paragraph(
            self.filters_box,
            "Saved filters stay on this PC. Loading a set leaves your daily time unchanged.",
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
            text="Saved locally. Choose Save & run demo to apply these filters.", fg=GOOD
        )

    def apply_filter(self, values):
        for key, value in values.items():
            if key in self.fields and key != "send_at":
                self.fields[key].set(value)
        self.hint.config(
            text="Review your changes, then choose Save & run demo to apply them.", fg=GOLD
        )
        self.view.yview_moveto(0)

    def restore_defaults(self):
        cfg = tomllib.loads((run.ROOT / "settings.toml").read_text(encoding="utf-8"))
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
            "Finder settings",
            "These settings affect sample picks and future searches. Saving runs an offline check.",
            ("Save & run demo", self.save),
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
            topics = [
                ("topics." + t, t.upper() if t == "ai" else t.capitalize()) for t in cfg["topics"]
            ]
            self.initial = {k: str(cfg[k]) for k, _ in groups}
            self.initial.update({k: ", ".join(cfg["topics"][k[7:]]) for k, _ in topics})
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

        self.filters_box = frame(self.body)
        self.filters_box.pack(fill="x", pady=(0, 12))
        self.filter_buttons()
        grid = inset(card(self.body), 10, 10)
        for i, (key, name) in enumerate(groups):
            field(grid, key, name, i, 2)
        label(self.body, "English search terms", 19, TEXT, True).pack(anchor="w")
        paragraph(
            self.body,
            "Separate words or phrases with commas. Extra languages are configured in setup.",
            MUTED,
            14,
            pady=(3, 10),
        )
        grid = inset(card(self.body), 10, 10)
        for i, (key, name) in enumerate(topics):
            field(grid, key, name, i, 1)
        self.warning = label(self.body, "", 14, BAD, True, wraplength=490)
        self.warning.pack(anchor="w")
        bar = frame(self.body)
        bar.pack(fill="x", pady=(6, 10))
        button(bar, "Save & run demo", self.save, primary=True).pack(side="left")
        button(bar, "Discard edits", lambda: self.show("Settings", True)).pack(side="left", padx=10)
        paragraph(
            self.body,
            "If you already scheduled the finder, update its daily trigger in Task Scheduler too.",
            MUTED,
            14,
        )

    def save(self):
        try:
            ws.edit(
                self.original,
                {k: v.get() for k, v in self.fields.items() if v.get() != self.initial[k]},
            )
        except (ws.SettingsError, OSError) as exc:
            self.warning.config(
                text=str(exc)
                if isinstance(exc, ws.SettingsError)
                else "Cannot save. Check folder access."
            )
            self.root.update_idletasks()
            self.view.yview_moveto(1)
            return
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
        text = (run.ROOT / name).read_text(encoding="utf-8")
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
        self.title(
            "LOCAL REPORT",
            "AI handoff",
            "Copy this report into your assistant or give it the clean project ZIP. Nothing is uploaded.",
            ("Copy report", self.copy),
        )
        self.feedback = label(
            self.body,
            "No credentials, paths, account names or video titles are included.",
            14,
            GOOD,
        )
        self.feedback.pack(anchor="w", pady=(0, 15))
        box = inset(card(self.body))
        label(box, "Report preview", 18, TEXT, True).pack(anchor="w", pady=(0, 10))
        text = paragraph(box, self.handoff, SOFT, 14)
        text.config(font=("Consolas", -14))
        button(self.body, "Read AI instructions", lambda: self.document("AI-INSTRUCTIONS.md")).pack(
            anchor="w"
        )
        paragraph(
            self.body,
            "For post analysis, open My accounts, choose View posts and preview its separate AI report.",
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
            self.feedback.config(
                text="Clipboard unavailable. Use python run.py status --json.", fg=BAD
            )


if __name__ == "__main__":
    import os

    root = tk.Tk()
    if os.environ.get("VC_WINDOW_CHECK") == "1":
        root.withdraw()
        app = App(root)
        root.update_idletasks()
        root.destroy()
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
