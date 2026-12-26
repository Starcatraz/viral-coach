"""Plain Telegram messages. Only an explicit rejection is safe to retry."""

import re
from time import sleep


def scrub(text, secrets):
    for secret in sorted(filter(None, secrets), key=len, reverse=True):
        text = text.replace(secret, "[hidden]")
    return text


class Rejected(Exception):
    pass


class Uncertain(Exception):
    pass


class Telegram:
    def __init__(self, call, chat, wait=sleep):
        self.call, self.chat, self.wait = call, chat, wait

    def send(self, text):
        if not 0 < len(text.encode("utf-16-le")) // 2 < 4000:
            raise Rejected("Invalid message length")
        for attempt in range(3):
            try:
                result = self.call(
                    "sendMessage",
                    {
                        "chat_id": self.chat,
                        "text": text,
                        "link_preview_options": {"is_disabled": True},
                    },
                )
                if result.get("ok") is True and result["result"]["message_id"]:
                    return
                code = result.get("error_code", 0)
                if result.get("ok") is not False or not 400 <= code < 500:
                    raise Uncertain()
                if code == 429 and attempt < 2:
                    self.wait(result["parameters"]["retry_after"])
                    continue
            except Exception:
                raise Uncertain("Delivery unconfirmed") from None
            raise Rejected("Telegram refused the message")


def clean(value, limit):
    value = " ".join(value.split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


def render(items, now, cfg, notes):
    def number(n):
        return "unknown" if n is None else f"{n:,}"

    real = any(p.video.source == "length_guess" for p in items)
    noun = ("video" if real else "Short") + ("" if len(items) == 1 else "s")
    lines = [f"{len(items)} {noun} worth a look · {now:%a} {now.day} {now:%b}"]
    for i, p in enumerate(items, 1):
        v = p.video
        days = (now.date() - v.published.astimezone(now.tzinfo).date()).days
        age = "today" if not days else "yesterday" if days == 1 else f"{days} days ago"
        lines += [
            "",
            f"{i}. {clean(v.title, 112)}",
            f"{clean(p.keyword or p.topic, 24)} · {clean(p.channel.title, 48)} · posted {age}",
            "Views: " + number(v.views),
            "Previous five: " + (" / ".join(map(number, p.previous)) or "unavailable"),
        ]
        if p.score is not None:
            lines.append(
                f"About {p.score:.1f} times this channel's usual views (our own estimate, not a YouTube number)"
            )
        if v.source == "length_guess":
            lines.append(f"{v.seconds}s · Shorts status unknown")
            lines.append(watch_url(v.id))
        else:
            lines.append("https://www.youtube.com/shorts/" + v.id)
    if len(items) < cfg["items"]:
        lines.append(f"Only {len(items)} qualified today.")
    lines.extend(notes)
    lines += ["", "Source: YouTube. Ideas to learn from, not investment advice."]
    return "\n".join(lines)


def watch_url(video_id):
    if isinstance(video_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return "https://www.youtube.com/watch?v=" + video_id
    return ""


def cards(items):
    """Only the fields displayed in one interactive preview, never descriptions."""
    return [
        dict(
            title=clean(p.video.title, 112),
            channel=clean(p.channel.title, 48),
            views=p.video.views,
            previous=p.previous,
            seconds=p.video.seconds,
            posted=p.video.published.date().isoformat(),
            field=p.field,
            keyword=clean(p.keyword, 48),
            topic=p.topic,
            url=watch_url(p.video.id) if p.video.source == "length_guess" else "",
        )
        for p in items
    ]
