"""Shared Windows controls and palette."""

import tkinter as tk

BG, PANEL, RAISED, LINE = "#06070b", "#0e0f18", "#181a28", "#2a2c3d"
TEXT, SOFT, MUTED = "#f2ede3", "#cbc6bc", "#aaaabd"
GOLD, INK, LILAC, GOOD, BAD = "#f7c557", "#121318", "#b9a0e8", "#6fd6a0", "#ff8282"
FACE = "Segoe UI"
NAV = ("Finder", "Settings", "Connections", "AI handoff", "My accounts", "Video search")
COLORS = {"crypto": GOLD, "stocks": GOOD, "fintech": "#83c8ff", "ai": LILAC}


def frame(parent, bg=None, **kw):
    return tk.Frame(parent, bg=bg or parent["bg"], **kw)


def label(parent, text, size=15, color=TEXT, bold=False, **kw):
    return tk.Label(
        parent,
        text=text,
        font=(FACE, -size, "bold" if bold else "normal"),
        bg=parent["bg"],
        fg=color,
        bd=0,
        padx=0,
        pady=0,
        anchor="w",
        justify="left",
        **kw,
    )


def line(parent):
    frame(parent, LINE, height=1).pack(fill="x")


def button(parent, title, action, primary=False, flat=False, active=False):
    normal = GOLD if primary else "#261f39" if active else parent["bg"] if flat else RAISED
    hover = "#ffda85" if primary else "#302944" if active else "#26283b"
    fg = INK if primary else LILAC if active else TEXT
    b = tk.Button(
        parent,
        text=title,
        command=action,
        relief="flat",
        bd=0,
        overrelief="flat",
        highlightthickness=0,
        font=(FACE, -15, "bold" if primary or active else "normal"),
        padx=18,
        pady=9,
        bg=normal,
        fg=fg,
        activebackground=hover,
        activeforeground=fg,
        takefocus=1,
        cursor="hand2",
        anchor="w" if flat else "center",
    )
    b.bind("<Enter>", lambda e: b.config(bg=hover))
    b.bind("<Leave>", lambda e: b.config(bg=normal))
    b.bind("<Return>", lambda e: b.invoke())
    b.bind("<FocusIn>", lambda e: b.config(underline=0))
    b.bind("<FocusOut>", lambda e: b.config(underline=-1))
    return b


def card(parent):
    f = frame(parent, PANEL, highlightbackground=LINE, highlightthickness=1)
    f.pack(fill="x", pady=(0, 14))
    return f


def inset(parent, x=20, y=16):
    f = frame(parent)
    f.pack(fill="x", padx=x, pady=y)
    return f


def paragraph(parent, text, color=SOFT, size=15, **pack):
    p = label(parent, text, size, color)
    p.pack(fill="x", **pack)
    p.bind("<Configure>", lambda e: p.configure(wraplength=max(200, e.width - 3)))
    return p


def mark(parent, topic=None):
    shade = COLORS.get(topic, GOLD)
    canvas = tk.Canvas(parent, width=42, height=42, bg=parent["bg"], highlightthickness=0)
    canvas.create_oval(1, 1, 40, 40, outline=shade, width=1, fill="#1a1c29")
    if topic == "stocks":
        canvas.create_line(10, 28, 18, 19, 23, 23, 32, 12, fill=shade, width=2, arrow="last")
    elif topic == "fintech":
        canvas.create_rectangle(9, 14, 32, 28, outline=shade, width=2)
        canvas.create_line(9, 19, 31, 19, width=2, fill=shade)
        canvas.create_line(13, 24, 18, 24, width=2, fill=shade)
    elif topic == "ai":
        canvas.create_polygon(
            21, 8, 24, 18, 34, 21, 24, 24, 21, 34, 18, 24, 8, 21, 18, 18, fill=shade
        )
    elif topic == "crypto":
        canvas.create_polygon(
            21, 8, 31, 14, 31, 27, 21, 33, 11, 27, 11, 14, fill="", outline=shade, width=2
        )
        canvas.create_line(11, 14, 21, 20, 31, 14, fill=shade, width=2)
        canvas.create_line(21, 20, 21, 33, fill=shade, width=2)
    else:
        canvas.create_arc(5, 5, 36, 36, start=10, extent=245, outline=shade, style="arc", width=2)
        canvas.create_polygon(17, 13, 30, 21, 17, 29, fill=shade)
    return canvas
