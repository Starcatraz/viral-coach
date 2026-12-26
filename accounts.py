"""Owner-entered post observations. No provider, credential or network access."""

import csv
import ctypes as ct
import io
import json
import re
import sys
from copy import deepcopy
from datetime import UTC, datetime

PLATFORMS = (
    "Instagram",
    "TikTok",
    "YouTube",
    "Facebook",
    "Threads",
    "LinkedIn",
    "Pinterest",
    "X",
    "Bluesky",
)
FORMAT = "%Y-%m-%d %H:%M"
MAX_BYTES = 2_000_000


class Invalid(ValueError):
    """Safe message for the owner."""


def protect(data, *, decrypt=False):
    """Use Windows DPAPI with current-user protection. Never fall back to plaintext."""
    if sys.platform != "win32":
        raise OSError("Windows required")

    class Blob(ct.Structure):
        _fields_ = [("length", ct.c_uint32), ("buffer", ct.c_void_p)]

    crypt = ct.WinDLL("crypt32.dll", winmode=0x800, use_last_error=True)
    call = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    call.argtypes = [
        ct.POINTER(Blob),
        ct.c_void_p,
        ct.c_void_p,
        ct.c_void_p,
        ct.c_void_p,
        ct.c_uint32,
        ct.POINTER(Blob),
    ]
    call.restype = ct.c_int
    free = ct.WinDLL("kernel32.dll", winmode=0x800).LocalFree
    free.argtypes = [ct.c_void_p]
    free.restype = ct.c_void_p
    buf = ct.create_string_buffer(data)
    src = Blob(len(data), ct.addressof(buf))
    dest = Blob()
    ui_forbidden = 1
    if not call(ct.byref(src), None, None, None, None, ui_forbidden, ct.byref(dest)):
        raise OSError("Windows protection unavailable")
    try:
        return ct.string_at(dest.buffer, dest.length)
    finally:
        ct.memset(dest.buffer, 0, dest.length)
        free(dest.buffer)


class Vault:
    def __init__(self, folder):
        self.path = folder / "accounts.dpapi"
        self.original = self.read()
        self.items = []
        if self.original is not None:
            try:
                data = json.loads(protect(self.original, decrypt=True))
                if data["version"] != 1 or not isinstance(data["profiles"], list):
                    raise ValueError
                for row in data["profiles"]:
                    p = add(self.items, row["site"], row["handle"])
                    for post, readings in row["posts"].items():
                        for stamp, views in readings.items():
                            observe(p, post, stamp, str(views))
                if data["profiles"] != self.items:
                    raise ValueError
            except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
                raise Invalid("Cannot read local accounts. The file was left unchanged.") from None

    def read(self):
        try:
            with self.path.open("rb") as f:
                data = f.read(MAX_BYTES + 1)
        except FileNotFoundError:
            return None
        if len(data) > MAX_BYTES or not data:
            raise Invalid("Check the local account file.")
        return data

    def save(self, items):
        raw = json.dumps({"version": 1, "profiles": items}).encode()
        blob = protect(raw)
        if len(blob) > MAX_BYTES:
            raise Invalid("Local file limit reached. Remove older entries first.")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".dpapi.tmp")
        stream = tmp.open("xb")
        try:
            with stream:
                if self.read() != self.original:
                    raise Invalid("Another window made changes. Reopen My accounts.")
                stream.write(blob)
            tmp.replace(self.path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
        self.original = blob
        self.items = items


def add(items, site, handle):
    site = site.strip()
    handle = handle.strip().removeprefix("@")
    if not re.fullmatch(r"[\w][\w .-]{0,29}", site) or not re.fullmatch(
        r"[\w][\w.-]{0,63}", handle
    ):
        raise Invalid(
            "Enter a platform and a short handle or alias. Leave out links, email and passwords."
        )
    if any(
        p["site"].casefold() == site.casefold() and p["handle"].casefold() == handle.casefold()
        for p in items
    ):
        raise Invalid("That account already exists.")
    p = {"site": site, "handle": handle, "posts": {}}
    items.append(p)
    return p


def observe(profile, post, stamp, views):
    post = post.strip()
    if not re.fullmatch(r"[\w][\w .-]{0,59}", post):
        raise Invalid("Use a short post label such as Reel 1. Leave out links.")
    if not re.fullmatch(r"[0-9]{1,15}", views.strip()):
        raise Invalid("Enter total views as whole digits.")
    try:
        moment = datetime.strptime(stamp, FORMAT).replace(tzinfo=UTC)
        if moment.strftime(FORMAT) != stamp or moment > datetime.now(UTC) or moment.year < 2000:
            raise ValueError
    except ValueError:
        raise Invalid("Enter a past or current UTC time as YYYY-MM-DD HH:MM.") from None
    series = profile["posts"].setdefault(post, {})
    if stamp in series:
        if series[stamp] != int(views):
            raise Invalid(
                "Two different counts for one minute. Check the time or undo the last reading."
            )
        return 0
    series[stamp] = int(views)
    return 1


def import_rows(profile, text):
    if len(text) > 500_000:
        raise Invalid("Use a CSV under 500 KB.")
    draft = deepcopy(profile)
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    count = 0
    try:
        if next(reader, None) != ["post", "utc", "views"]:
            raise Invalid("Expected only three columns in order — post,utc,views")
        seen = False
        for row in reader:
            if not row:
                continue
            if len(row) != 3:
                raise Invalid("Each row needs three fields.")
            seen = True
            count += observe(draft, *row)
        if not seen:
            raise Invalid("No readings found.")
    except (Invalid, csv.Error) as exc:
        why = str(exc) if isinstance(exc, Invalid) else "Invalid CSV."
        raise Invalid(f"Line {reader.line_num}. {why}") from None
    profile.update(draft)
    return count


def intervals(series):
    times = sorted(series)[-3:]
    return [
        int((datetime.strptime(b, FORMAT) - datetime.strptime(a, FORMAT)).total_seconds() / 60)
        for a, b in zip(times, times[1:])
    ]


def speeds(series):
    totals = [series[t] for t in sorted(series)[-3:]]
    return [
        round((b - a) * 60 / duration, 2)
        for a, b, duration in zip(totals, totals[1:], intervals(series))
    ]


def insights(profile):
    """Compare owner-supplied post counts only. Ignore declines and sub-hour noise."""
    from statistics import median

    latest = {}
    faster = []
    slower = []
    for i, series in enumerate(profile["posts"].values(), 1):
        rates = speeds(series)
        gaps = intervals(series)
        if not rates or gaps[-1] < 60 or rates[-1] < 0:
            continue
        latest[i] = rates[-1]
        if len(rates) == 2 and gaps[0] >= 60 and rates[0] >= 0:
            if rates[1] > rates[0]:
                faster.append(i)
            elif rates[1] < rates[0]:
                slower.append(i)
    winner = max(latest, key=latest.get) if latest else None
    if winner and (not latest[winner] or list(latest.values()).count(latest[winner]) > 1):
        winner = None
    rest = [v for i, v in latest.items() if i != winner]
    baseline = median(rest) if len(rest) >= 3 else None
    return dict(
        fastest_post=winner if len(latest) >= 2 else None,
        compared=len(latest),
        accelerating=faster,
        slowing=slower,
        pace_vs_others=round(latest[winner] / baseline, 2) if winner and baseline else None,
    )


def brief(profile):
    """Build from numeric fields only. Labels and absolute dates stay local."""
    posts = []
    for i, series in enumerate(profile["posts"].values(), 1):
        posts.append(
            dict(
                post=i,
                views=[series[t] for t in sorted(series)[-3:]],
                minutes_between=intervals(series),
                views_per_hour=speeds(series),
            )
        )
    return json.dumps(
        dict(
            schema=1,
            source="owner entered totals for one account",
            order="oldest to latest",
            task="Compare views per hour within each post. Flag short intervals and declines. Suggest one next check. Do not predict virality.",
            posts=posts,
            comparison=insights(profile),
        ),
        indent=2,
    )
