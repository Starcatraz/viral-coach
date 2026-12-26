"""Pure finder rules. The data source supplies each channel's newest videos first."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from itertools import zip_longest


@dataclass
class Video:
    id: str
    title: str
    published: datetime
    seconds: int | None
    views: int | None
    source: str = "length_guess"
    description: str = ""
    thumbnail: str = ""
    likes: int | None = None
    comments: int | None = None


@dataclass
class Channel:
    id: str
    title: str
    subscribers: int | None
    language: str
    videos: list[Video]


@dataclass
class Pick:
    channel: Channel
    video: Video
    topic: str
    previous: list[int | None]
    score: float | None = None
    keyword: str = ""
    field: str = ""
    position: int = 0
    eligible: int = 0
    same_channel: int | None = None
    alternative: "Pick | None" = None
    observations: tuple[tuple[str, int], ...] = ()


def words(cfg, language):
    if cfg.get("keywords"):
        return {"custom": cfg["keywords"]}
    topics = cfg["topics"] if language == "en" else cfg.get("translations", {}).get(language, {})
    for name in cfg["topics"]:
        terms = topics.get(name)
        if (
            not isinstance(terms, list)
            or not terms
            or not all(isinstance(w, str) and w.strip() for w in terms)
        ):
            raise ValueError("Provide topic words for every selected language")
    return topics


def queries(cfg, languages):
    """Take turns across topics and languages, even with uneven word lists."""
    vocab = {language: words(cfg, language) for language in languages}
    order = [vocab[lang][name] for name in next(iter(vocab.values()), {}) for lang in languages]
    return [
        (languages[i % len(languages)], word)
        for row in zip_longest(*order)
        for i, word in enumerate(row)
        if word
    ]


def match(video, channel, cfg):
    """Return direct evidence only. Titles take precedence over descriptions."""
    topics = words(cfg, channel.language)
    for field, text in (("title", video.title), ("description", video.description)):
        folded = text.casefold()
        for name in topics:
            for term in topics[name]:
                keyword = term.strip()
                pattern = r"(?<!\w)" + re.escape(keyword.casefold()) + r"(?!\w)"
                if re.search(pattern, folded):
                    return name, keyword, field
    return "", "", ""


def topic(video, channel, cfg):
    return match(video, channel, cfg)[0]


def status(channel, existing, rules, cfg, now):
    if channel.id in rules["block"]:
        return "blocked"
    if channel.id in rules["keep"]:
        return "kept"
    if cfg.get("keywords"):
        # A newly chosen subject should also find one-off uploads on mixed channels.
        return (
            "active"
            if any(
                now - timedelta(days=cfg["look_back_days"]) <= v.published <= now
                and topic(v, channel, cfg)
                for v in channel.videos
            )
            else "dropped"
        )
    sample = channel.videos[:10]
    matches = sum(bool(topic(v, channel, cfg)) for v in sample)
    recent = sum(now - timedelta(days=30) < v.published <= now for v in channel.videos)
    if existing:
        return "active" if recent and matches >= 3 else "dropped"
    if len(sample) >= 8 and recent >= 3 and 2 * matches >= len(sample):
        return "active"
    return "dropped"


def select_channels(channels, tracked, rules, cfg, now):
    selected, new = [], []
    for channel in channels:
        state = status(channel, channel.id in tracked, rules, cfg, now)
        if state == "kept" or (state == "active" and channel.id in tracked):
            selected.append(channel)
        elif state == "active":
            new.append(channel)

    def evict():
        removable = [c for c in selected if c.id not in rules["keep"]]
        if not removable:
            return False
        selected.remove(min(removable, key=lambda c: c.videos[0].published))
        return True

    while len(selected) > cfg["max_channels"] and evict():
        pass
    for channel in new:
        if len(selected) < cfg["max_channels"] or evict():
            selected.append(channel)
    return selected


def enabled(cfg, now):
    if cfg.get("score_mode") is not True:
        return False
    value = cfg.get("youtube_permission_confirmed_on")
    try:
        confirmed = value if type(value) is date else date.fromisoformat(value)
        return confirmed <= now.date() and str(value) == confirmed.isoformat()
    except (ValueError, TypeError):
        return False


def score(target, ordered, now):
    from statistics import median

    sample = [
        v.views for v in ordered if v.id != target.id and v.published <= now - timedelta(days=7)
    ][:20]
    known = [v for v in sample if v is not None]
    if len(known) < 8 or target.views is None:
        return None
    normal = median(known)
    return target.views / normal if normal else None


def pick(channels, sent, cfg, now):
    scoring = enabled(cfg, now)
    earliest = now - timedelta(days=cfg["look_back_days"])
    candidates = []
    for c in channels:
        if (
            c.subscribers is None
            or not cfg["min_subscribers"] <= c.subscribers <= cfg["max_subscribers"]
        ):
            continue
        for i, v in enumerate(c.videos):
            if v.id in sent or v.views is None or v.views < cfg["min_views"]:
                continue
            if not earliest <= v.published <= now:
                continue
            label, keyword, field = match(v, c, cfg)
            if not label:
                continue
            value = score(v, c.videos, now) if scoring else None
            if scoring and (value is None or value < cfg["min_score"]):
                continue
            earlier = [x.views for x in c.videos[i + 1 : i + 6]]
            candidates.append(Pick(c, v, label, earlier, value, keyword, field))

    # Stable ties make the shortlist independent of provider pagination.
    candidates.sort(key=lambda p: p.video.id)
    candidates.sort(key=lambda p: p.video.published, reverse=True)
    candidates.sort(key=lambda p: p.score if scoring else p.video.views, reverse=True)
    winners = {}
    for item in candidates:
        winner = winners.setdefault(item.channel.id, item)
        if winner is not item and winner.same_channel is None:
            winner.same_channel = item.video.views

    finalists = list(winners.values())
    limit = cfg["items"]
    first_out = finalists[limit] if len(finalists) > limit else None
    chosen = finalists[:limit]
    for index, item in enumerate(chosen, 1):
        item.position = index
        item.eligible = len(finalists)
        item.alternative = first_out
    return chosen
