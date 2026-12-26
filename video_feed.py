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


def poster(vid, url):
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
        img.thumbnail((176, 99))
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
