"""Small locally drawn topic shortcuts. No remote images, tracking or fonts."""

import tkinter as tk

import widgets as w

CHOICES = (
    ("Travel", "budget travel", "#354758"),
    ("Food", "quick recipes", "#6e3341"),
    ("Tech", "AI tools", "#393065"),
    ("Money", "personal finance", "#124943"),
)


def suggestions(parent, on_choose):
    strip = w.frame(parent)
    strip.pack(fill="x", pady=(10, 18))
    for i, (label, phrase, color) in enumerate(CHOICES):
        strip.columnconfigure(i, weight=1, uniform="topics")
        tile = tk.Canvas(
            strip,
            width=80,
            height=108,
            bg=color,
            bd=0,
            highlightthickness=2,
            highlightbackground=parent["bg"],
            highlightcolor=w.GOLD,
            cursor="hand2",
            takefocus=1,
        )
        tile.grid(row=0, column=i, sticky="ew", padx=(0, 8 if i < 3 else 0))
        tile.bind("<Configure>", lambda e, n=i: draw(e.widget, n))
        tile.bind("<Enter>", lambda e: e.widget.config(highlightbackground=w.GOLD))
        tile.bind("<Leave>", lambda e: e.widget.config(highlightbackground=parent["bg"]))
        for event in ("<Return>", "<space>", "<Button-1>"):
            tile.bind(event, lambda e, s=phrase: on_choose(s))


def draw(c, index):
    c.delete("all")
    width = c.winfo_width() - 4
    x = width // 2 + 2

    def circle(a, b, r, fill):
        c.create_oval(a - r, b - r, a + r, b + r, outline="", fill=fill)

    def shape(*p, fill):
        c.create_polygon(*p, fill=fill, outline="")

    if index == 0:
        circle(x + 29, 30, 19, "#ffd191")
        shape(
            0,
            80,
            0,
            54,
            x - 33,
            25,
            x,
            54,
            x + 9,
            42,
            x + 26,
            57,
            width + 5,
            35,
            width + 5,
            94,
            fill="#8496ac",
        )
        shape(0, 83, 0, 63, x - 5, 18, x + 52, 85, fill="#29365a")
        shape(x - 21, 35, x - 5, 18, x + 12, 38, x, 34, x - 5, 38, x - 10, 32, fill="#fff3df")
        shape(0, 80, x + 31, 54, width + 4, 69, width + 4, 99, 0, 99, fill="#171e32")
    elif index == 1:
        for a, b in [(-13, 20), (1, 16), (15, 20)]:
            c.create_line(
                x + a,
                b + 11,
                x + a - 6,
                b + 5,
                x + a + 3,
                b - 3,
                x + a,
                b - 8,
                width=2,
                smooth=True,
                fill="#fdcdad",
            )
        c.create_line(x + 8, 46, x + 49, 12, width=3, fill="#ffc976")
        c.create_line(x + 12, 49, x + 54, 20, width=3, fill="#ffc976")
        c.create_oval(x - 40, 34, x + 40, 54, fill="#ffdfa8", outline="")
        c.create_oval(x - 32, 39, x + 32, 53, fill="#bb4f38", outline="")
        circle(x - 11, 41, 10, "#fff2cd")
        circle(x - 11, 41, 5, "#ffac37")
        for off in (2, 11, 19):
            circle(x + off, 43 - off % 4, 4, "#72bd84")
        c.create_arc(x - 40, 12, x + 40, 76, start=180, extent=180, fill="#f68c6a", outline="")
        c.create_line(x - 14, 75, x + 14, 75, fill="#ffdfb2", width=4)
    elif index == 2:
        for a, b in [(-42, 23), (40, 13), (46, 52)]:
            shape(
                x + a - 6,
                b,
                x + a - 2,
                b - 2,
                x + a,
                b - 8,
                x + a + 2,
                b - 2,
                x + a + 6,
                b,
                x + a + 2,
                b + 2,
                x + a,
                b + 8,
                x + a - 2,
                b + 2,
                fill="#d6c4fe",
            )
        c.create_line(x, 30, x + 7, 14, fill="#b1a4df", width=3)
        circle(x + 7, 13, 5, "#ffda76")
        c.create_line(x - 15, 48, x + 15, 48, fill="#d7caff", width=43, capstyle="round")
        c.create_line(x - 14, 48, x + 14, 48, fill="#171632", width=29, capstyle="round")
        for d in (-11, 11):
            c.create_line(x + d, 44, x + d, 52, fill="#80e6dd", width=5, capstyle="round")
    else:
        for d, h in [(-34, 12), (-15, 26), (4, 20), (23, 40)]:
            c.create_rectangle(x + d, 73 - h, x + d + 12, 73, fill="#328b79", outline="")
        c.create_line(
            x - 40,
            46,
            x - 17,
            28,
            x + 3,
            35,
            x + 35,
            12,
            width=3,
            fill="#87efbd",
            arrow="last",
            arrowshape=(10, 12, 5),
        )
        circle(x + 28, 55, 17, "#d7812e")
        circle(x + 28, 53, 16, w.GOLD)
        c.create_text(x + 28, 53, text="$", fill="#693e1b", font=(w.FACE, -20, "bold"))
    c.create_rectangle(0, 81, width + 5, 115, outline="", fill="#161927")
    c.create_text(
        13, 95, text=CHOICES[index][0], font=(w.FACE, -15, "bold"), anchor="w", fill=w.TEXT
    )
    c.create_text(width - 12, 95, text="↗", font=(w.FACE, -15), anchor="e", fill=w.MUTED)
