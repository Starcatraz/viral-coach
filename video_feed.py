"""Desktop-only YouTube reads. No account notebook or Telegram credentials."""

import io
import re
from contextlib import closing
from datetime import UTC, datetime
from urllib.request import Request, build_opener

import run
from message import cards, clean, scrub, watch_url
from sources.connection import NoRedirect
from sources.youtube import Reader
from store import Store


def image_url(vid, url):
    if not watch_url(vid) or not isinstance(url, str):
        return ""
    return (
        url
        if re.fullmatch(
            r"https://i\.ytimg\.com/vi/"
            + re.escape(vid)
            + r"/(?:mqdefault|default|hqdefault)\.jpg",
            url,
        )
        else ""
    )


def poster(vid, url, size=(176, 99)):
    """Read only a small YouTube JPEG for the exact video. No API key or disk cache."""
    from PIL import Image

    trusted = image_url(vid, url)
    if not trusted:
        return None
    with build_opener(NoRedirect()).open(Request(trusted), timeout=6) as r:
        if r.headers.get_content_type() != "image/jpeg":
            return None
        data = r.read(512001)
    if len(data) > 512000:
        return None
    with Image.open(io.BytesIO(data), formats=["JPEG"]) as img:
        if img.width > 1280 or img.height > 720:
            return None
        img.thumbnail(size)
        return img.convert("RGB")


def preview(key, cfg, rules, languages, now=None):
    from sources.connection import google

    now = now or datetime.now(UTC)
    cfg = dict(cfg, items=cfg.get("preview_items", cfg["items"]))
    with closing(Store(run.ROOT / "data")) as db:
        db.maintain(now)
        reader = Reader(google(key), db, cfg, now)
        picks = []
        run.report(reader, db, cfg, rules, languages, now, capture=picks)
        rows = cards(picks)
        history = [
            dict(url=watch_url(vid), title=scrub(clean(title, 112), [key]), readings=readings)
            for vid, title, readings in db.followups()
            if watch_url(vid)
        ]
        past = {item["url"]: item["readings"] for item in history}
        for row in rows:
            row["checkpoints"] = past.get(row["url"], [])
            for detail in (row, row["alternative"]):
                if detail:
                    for field in ("title", "channel", "keyword", "topic"):
                        detail[field] = scrub(detail[field], [key])
                    detail["thumbnail"] = image_url(
                        detail["url"].rsplit("=", 1)[-1], detail["thumbnail"]
                    )
        for row in rows:
            row["related"] = [
                r["channel"]
                for r in rows
                if r is not row and r["keyword"].casefold() == row["keyword"].casefold()
            ]
        return dict(
            cards=rows,
            history=history,
            notes=reader.notes,
            reviewed=reader.reviewed,
            hits=reader.hits,
            usage=db.usage(now)[:2],
        )


def public_id(link):
    """Accept only known YouTube link shapes. Never request a supplied URL."""
    from urllib.parse import parse_qs, urlsplit

    try:
        parts = urlsplit(link.strip())
        if parts.scheme != "https" or len(link) > 2048:
            return ""
        host = parts.netloc.lower()
        path = parts.path.rstrip("/")
        if host == "youtu.be":
            vid = path[1:]
        elif host in ("youtube.com", "www.youtube.com", "m.youtube.com"):
            if path == "/watch":
                ids = parse_qs(parts.query, max_num_fields=40, keep_blank_values=True).get("v", [])
                vid = ids[0] if len(ids) == 1 else ""
            elif path.startswith("/shorts/"):
                vid = path[len("/shorts/") :]
            else:
                return ""
        else:
            return ""
        return vid if watch_url(vid) else ""
    except (ValueError, AttributeError):
        return ""


def public_card(vid):
    """One opt-in oEmbed request. Ignore player HTML and never forward tracking parameters."""
    from urllib.parse import urlencode

    from sources.connection import request

    url = watch_url(vid)
    if not url:
        raise ValueError("Invalid YouTube ID")
    obj = request("https://www.youtube.com/oembed?" + urlencode({"url": url, "format": "json"}))
    row = dict(title=clean(obj["title"], 160), channel=clean(obj["author_name"], 64), url=url)
    img = None
    image = image_url(vid, obj.get("thumbnail_url"))
    if image:
        try:
            img = poster(vid, image, (208, 156))
        except (OSError, ValueError, ImportError):
            pass
    return row, img
