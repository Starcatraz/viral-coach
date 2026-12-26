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


def reason(item):
    rival = item.alternative
    if not rival:
        return "All eligible channels in this scan fit the list."
    ranking = "views" if item.score is None else "score"
    if (item.video.views if item.score is None else item.score) != (
        rival.video.views if item.score is None else rival.score
    ):
        return (
            "More reported views" if item.score is None else "Higher estimated score"
        ) + " than the first video outside the list."
    if item.video.published != rival.video.published:
        return f"Tied on {ranking}. The newer upload wins."
    return f"Tied on {ranking} and time. Video ID breaks the tie."


def render(items, now, cfg, notes):
    def number(n):
        return "unknown" if n is None else f"{n:,}"

    real = any(p.video.source == "length_guess" for p in items)
    noun = ("video" if real else "Short") + ("" if len(items) == 1 else "s")
    lines = [f"{len(items)} {noun} worth a look · {now:%a} {now.day} {now:%b}"]
    if items:
        metric = "estimated score" if items[0].score is not None else "reported views"
        lines.append(
            f"By {metric} · one per channel · {items[0].eligible} eligible channels in this scan"
        )
    for i, p in enumerate(items, 1):
        v = p.video
        when = v.published.astimezone(now.tzinfo).strftime("%d %b %H:%M %Z")
        lines += [
            "",
            f"{i}. {clean(v.title, 96)}",
            f"{clean(p.channel.title, 40)} · {when}",
            f"“{clean(p.keyword or p.topic, 24)}” in {p.field} · {v.seconds}s",
            "Views: " + number(v.views),
            "Previous five: " + (" / ".join(map(number, p.previous)) or "unavailable"),
        ]
        if p.score is not None:
            lines.append(
                f"About {p.score:.1f} times this channel's usual views (our own estimate, not a YouTube number)"
            )
        if v.source == "length_guess":
            lines.extend(["Shorts status unknown", watch_url(v.id)])
        else:
            lines.append("Sample only · no public link")
    if items and items[-1].alternative:
        rival = items[-1].alternative
        lines.extend(
            [
                "",
                f"First outside the list · {clean(rival.channel.title, 40)} · {number(rival.video.views)} views",
                reason(items[-1]),
            ]
        )
    if len(items) < cfg["items"]:
        lines.append(f"Only {len(items)} qualified today.")
    lines.extend(notes)
    lines += [
        "",
        "Source: YouTube. Ideas to learn from, not investment advice."
        if real
        else "Offline example · fictional data."
        if items
        else "No qualifying results to show.",
    ]
    return "\n".join(lines)


def watch_url(video_id):
    if isinstance(video_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        return "https://www.youtube.com/watch?v=" + video_id
    return ""


def detail(p):
    from datetime import UTC

    return dict(
        title=clean(p.video.title, 112),
        channel=clean(p.channel.title, 48),
        views=p.video.views,
        likes=p.video.likes,
        comments=p.video.comments,
        thumbnail=p.video.thumbnail,
        previous=p.previous,
        seconds=p.video.seconds,
        posted=p.video.published.astimezone(UTC).strftime("%d %b %Y %H:%M"),
        field=p.field,
        keyword=clean(p.keyword, 48),
        topic=p.topic,
        url=watch_url(p.video.id) if p.video.source == "length_guess" else "",
        observations=p.observations,
        score=p.score,
        subscribers=p.channel.subscribers,
    )


def cards(items):
    """Compare each finalist with the first eligible channel below the cutoff."""
    return [
        dict(
            **detail(p),
            position=p.position,
            eligible=p.eligible,
            reason=reason(p),
            same_channel=p.same_channel,
            alternative=detail(p.alternative) if p.alternative else None,
        )
        for p in items
    ]
