"""Private creator workspace. Only the reviewed numeric report can be copied here."""

import tkinter as tk
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import accounts as data
import widgets as w


def row(parent):
    box = w.frame(parent)
    box.pack(fill="x", pady=(5, 7))
    return box


def entry(parent, title, width, choices=None, value=""):
    col = w.frame(parent)
    col.pack(side="left", fill="x", expand=True, padx=(0, 10))
    w.label(col, title, 13, w.MUTED, True).pack(anchor="w", pady=(0, 5))
    if choices is None:
        field = tk.Entry(
            col,
            width=width,
            bg=w.RAISED,
            fg=w.TEXT,
            insertbackground=w.TEXT,
            relief="flat",
            font=(w.FACE, -16),
        )
        field.pack(fill="x", ipady=7)
    else:
        field = ttk.Combobox(col, values=choices, width=width, font=(w.FACE, -15))
        field.pack(fill="x", ipady=4)
    field.insert(0, value)
    return field


class AccountsPage:
    def __init__(self, app, folder):
        self.app = app
        self.root = app.root
        self.body = app.body
        try:
            self.vault = data.Vault(folder)
        except (OSError, data.Invalid):
            app.title(
                "PRIVATE   /   OFFLINE",
                "My accounts",
                "Cannot unlock local data. Use the original Windows sign-in and check the file. Nothing was changed.",
            )
            return
        self.show()

    def show(self, index=None, message=""):
        for child in self.body.winfo_children():
            child.destroy()
        self.app.title(
            "PRIVATE   /   OFFLINE",
            "My accounts",
            "Track your own posts privately. Use a nickname and keep passwords out.",
        )
        self.notice = w.paragraph(
            self.body,
            message or "Saved on this PC with Windows encryption.",
            w.GOOD,
            14,
            pady=(0, 12),
        )
        profiles = self.vault.items
        if index is None:
            add = w.inset(w.card(self.body))
            w.label(add, "Add an account", 18, w.TEXT, True).pack(anchor="w")
            fields = row(add)
            self.site = entry(fields, "Choose or type a platform", 14, data.PLATFORMS, "Instagram")
            self.handle = entry(fields, "Handle or alias", 12)
            w.button(fields, "Add account", self.add, primary=True).pack(side="right", anchor="s")
            self.handle.bind("<Return>", lambda e: self.add())
            w.paragraph(
                add, "Instagram, TikTok, YouTube or any platform you type here.", w.MUTED, 14
            )
            if not profiles:
                w.paragraph(
                    self.body,
                    "Add an account, then enter a view count. Check back later to see how fast it grew.",
                )
            for i, p in enumerate(profiles):
                box = w.inset(w.card(self.body), 16, 12)
                w.button(box, "View posts", lambda n=i: self.show(n)).pack(side="right")
                w.paragraph(box, p["site"] + "    /    @" + p["handle"], w.TEXT, 17)
                w.paragraph(box, f"{len(p['posts'])} posts", w.MUTED, 14)
        else:
            self.detail(index)
        self.app.view.yview_moveto(0)

    def error(self, text):
        self.notice.config(text=text, fg=w.BAD)
        self.app.view.yview_moveto(0)

    def commit(self, action):
        items = deepcopy(self.vault.items)
        try:
            index, message = action(items)
            self.vault.save(items)
        except data.Invalid as exc:
            self.error(str(exc))
            return
        except OSError:
            self.error("Could not save securely. Check Windows access and reopen My accounts.")
            return
        self.show(index, message)

    def add(self):
        def change(items):
            data.add(items, self.site.get(), self.handle.get())
            return len(items) - 1, "Account added. Your readings stay on this PC."

        self.commit(change)

    def detail(self, index):
        self.index = index
        p = self.vault.items[index]
        top = row(self.body)
        w.button(top, "All accounts", self.show).pack(side="left", padx=(0, 10))
        w.button(top, "Remove account", self.remove, flat=True).pack(side="right")
        w.paragraph(top, p["site"] + "   /   @" + p["handle"], w.TEXT, 17, pady=7)
        panel = w.inset(w.card(self.body), 14, 12)
        w.label(panel, "Record total views", 18, w.TEXT, True).pack(anchor="w")
        fields = row(panel)
        self.post = entry(fields, "Post label", 10, list(p["posts"]))

        self.views = entry(fields, "Views", 7)
        w.button(fields, "Save", self.record, primary=True).pack(side="right", anchor="s")
        self.views.bind("<Return>", lambda e: self.record())
        w.paragraph(
            panel,
            "Reuse a label to track growth. The time is filled in when you save.",
            w.MUTED,
            14,
        )
        panel = w.disclosure(panel, "Past reading or spreadsheet", compact=True)
        stamp_row = row(panel)
        self.stamp = entry(stamp_row, "Earlier time in UTC (optional)    ·    YYYY-MM-DD HH:MM", 16)
        w.paragraph(
            panel,
            "For a spreadsheet, use these three columns in order.",
            w.MUTED,
            14,
        )
        bar = row(panel)
        w.button(bar, "Import CSV", self.load).pack(side="right")
        w.paragraph(bar, "post,utc,views\nReel 1,2025-03-06 18:00,1200", w.LILAC, 14)
        if not p["posts"]:
            return
        bar = row(self.body)
        w.label(bar, "Latest readings", 20, w.TEXT, True).pack(side="left")
        w.button(bar, "Preview AI report", self.preview, primary=True).pack(side="right")
        w.paragraph(
            self.body,
            "Compare the pace between checks. Short gaps can exaggerate changes.",
            w.MUTED,
            14,
            pady=(0, 12),
        )
        tips = data.insights(p)
        if tips["fastest_post"]:
            winner = tips["fastest_post"]
            box = w.inset(w.card(self.body), 14, 12)
            w.label(
                box, f"Fastest of {tips['compared']} posts   /   Post {winner}", 17, w.GOOD, True
            ).pack(anchor="w")
            ratio = tips["pace_vs_others"]
            if ratio is not None:
                w.paragraph(
                    box, f"{ratio:g}× the median hourly pace of the other posts.", w.TEXT, 15
                )
            if winner in tips["accelerating"]:
                w.paragraph(
                    box,
                    "The pace also increased. Check again in the same amount of time to see if it holds.",
                    w.GOLD,
                    14,
                )
            w.paragraph(
                box,
                "Uses each post’s latest interval of at least an hour. Timing and post ages can differ. Falling counts are excluded.",
                w.MUTED,
                14,
                pady=(6, 0),
            )
        for n, (post, series) in enumerate(p["posts"].items(), 1):
            box = w.inset(w.card(self.body), 14, 12)
            head = row(box)
            w.button(head, "Undo latest", lambda key=post: self.undo(key), flat=True).pack(
                side="right"
            )
            w.paragraph(head, f"Post {n}   /   {post}", w.TEXT, 17, pady=5)
            rates = data.speeds(series)
            summary = "Add a later reading to measure growth."
            if rates:
                summary = "   →   ".join(f"{v:,.2f}" for v in rates) + " views/hour"
                if len(rates) == 2:
                    summary += (
                        "   ·   "
                        + (
                            "Faster"
                            if rates[1] > rates[0]
                            else "Slower"
                            if rates[1] < rates[0]
                            else "Steady"
                        )
                        if min(rates) >= 0
                        else "   ·   Check declining views"
                    )
            w.paragraph(box, summary, w.GOLD, 16, pady=(0, 6))
            w.paragraph(box, f"{series[max(series)]:,} views at last check", w.SOFT, 14)
            box = w.disclosure(box, "Reading history", compact=True)
            for t in sorted(series, reverse=True):
                w.paragraph(box, f"{t} UTC     ·     {series[t]:,} views", w.SOFT, 14)

    def remove(self):
        if messagebox.askyesno(
            "Remove account",
            "Remove this local profile and all its readings? This leaves the platform account untouched.",
            parent=self.root,
            default="no",
        ):

            def change(items):
                items.pop(self.index)
                return None, "Local account removed."

            self.commit(change)

    def undo(self, key):
        def change(items):
            posts = items[self.index]["posts"]
            posts[key].pop(max(posts[key]))
            if not posts[key]:
                del posts[key]
            return self.index, "Latest reading removed."

        if messagebox.askyesno(
            "Undo latest",
            "Remove the most recent reading for this post?",
            parent=self.root,
            default="no",
        ):
            self.commit(change)

    def record(self):
        def change(items):
            added = data.observe(
                items[self.index],
                self.post.get(),
                self.stamp.get().strip() or datetime.now(UTC).strftime(data.FORMAT),
                self.views.get(),
            )
            return self.index, "Reading saved." if added else "Already recorded."

        self.commit(change)

    def load(self):
        filename = filedialog.askopenfilename(
            parent=self.root, title="Local post readings", filetypes=[("CSV", "*.csv")]
        )
        if not filename:
            return

        def change(items):
            with Path(filename).open("rb") as f:
                raw = f.read(500001)
            if len(raw) > 500000:
                raise data.Invalid("Use a CSV under 500 KB.")
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeError:
                raise data.Invalid("Save the CSV as UTF-8.") from None
            count = data.import_rows(items[self.index], text)
            return self.index, f"Added {count} readings. Skipped any repeats."

        self.commit(change)

    def preview(self):
        report = data.brief(self.vault.items[self.index])
        popup = tk.Toplevel(self.root, bg=w.PANEL)
        popup.title("Review before sharing")
        popup.transient(self.root)
        popup.geometry("620x520")
        popup.grab_set()
        popup.bind("<Escape>", lambda e: popup.destroy())
        box = w.inset(popup)
        w.label(box, "One account   /   Numbers only", 20, w.TEXT, True).pack(anchor="w")
        warning = w.paragraph(
            box,
            "No names, dates or links. Counts may identify a post. Your clipboard may sync. Copy only if you want to share these numbers.",
            w.GOLD,
            15,
            pady=(7, 0),
        )

        def copy():
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(report)
                warning.config(text="Copied. Paste only into an assistant you trust.", fg=w.GOOD)
            except tk.TclError:
                warning.config(text="Clipboard unavailable.", fg=w.BAD)

        actions = w.frame(popup)
        actions.pack(side="bottom", fill="x", padx=20, pady=15)
        w.button(actions, "Close", popup.destroy).pack(side="left")
        w.button(actions, "Copy numbers", copy, primary=True).pack(side="right")
        text = tk.Text(
            popup, bg=w.BG, fg=w.TEXT, font=("Consolas", -15), wrap="word", padx=12, pady=10, bd=0
        )
        scroll = tk.Scrollbar(popup, command=text.yview)
        scroll.pack(side="right", fill="y")
        text.configure(yscrollcommand=scroll.set)
        text.insert("1.0", report)
        text.config(state="disabled")
        text.pack(fill="both", expand=True, padx=(20, 0))
