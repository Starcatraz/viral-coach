"""Read public upload metadata. The transport returns items, never footage."""

import re
from collections import Counter
from datetime import datetime, timedelta

from finder import Channel, Video, enabled, queries
from sources.samples import Sample


class Limit(Exception):
    """The daily read budget has been used."""


class Unavailable(Exception):
    """The transport could not supply a particular request."""


def batches(ids):
    for i in range(0, len(ids), 50):
        yield ",".join(ids[i : i + 50])


def seconds(value):
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value)
    if not match or value == "PT":
        return None
    hours, minutes, secs = (int(x or 0) for x in match.groups())
    return hours * 3600 + minutes * 60 + secs


def count(value):
    if value is None:
        return None
    if not re.fullmatch(r"[0-9]+", str(value)):
        raise ValueError("Invalid count")
    return int(value)


def as_video(row, channel_id, now, source):
    """Short duration is only a guess. Broadcasts can also have short durations."""
    snippet = row["snippet"]
    if snippet["channelId"] != channel_id:
        raise ValueError("Unexpected channel")
    if "liveStreamingDetails" in row or snippet.get("liveBroadcastContent", "none") != "none":
        return None
    duration = seconds(row["contentDetails"].get("duration", ""))
    if duration is None or not 1 <= duration <= 180:
        return None
    published = datetime.fromisoformat(snippet["publishedAt"])
    if published > now:
        return None
    title, description = snippet["title"], snippet.get("description", "")
    if not isinstance(title, str) or not isinstance(description, str):
        raise ValueError("Invalid text")
    views = count(row.get("statistics", {}).get("viewCount"))
    thumbs = snippet.get("thumbnails") or {}
    thumb = next(
        (
            thumbs[size].get("url", "")
            for size in ("medium", "default", "high")
            if isinstance(thumbs.get(size), dict)
        ),
        "",
    )
    stats = row.get("statistics", {})
    return Video(
        row["id"],
        title,
        published,
        duration,
        views,
        source,
        description,
        thumb,
        count(stats.get("likeCount")),
        count(stats.get("commentCount")),
    )


class Reader:
    def __init__(self, call, db, cfg, now, clock=None):
        self.call, self.db, self.cfg, self.now = call, db, cfg, now
        self.clock = clock or (lambda: now)
        self.notes = []
        self.reviewed = self.hits = 0
        self.unit_limit = min(2000, cfg["unit_stop"])
        self.failures = 0
        # Missing data cannot establish inactivity. Callers can preserve these
        # channels without presenting stale statistics or evicting a good one.
        self.incomplete: set[str] = set()

    def _warn(self, note):
        if note not in self.notes:
            self.notes.append(note)

    def read(self, resource, **params):
        if self.db.reserve(self.clock(), "units", self.unit_limit) is None:
            raise Limit()
        return self.call(resource, params)

    def _items(self, resource, **params):
        """Spend each unit once. Skip isolated failures, stop a prolonged outage."""
        try:
            rows = self.read(resource, **params)
        except Unavailable:
            self.failures += 1
            if self.failures >= 3:
                raise
            self._warn("Some YouTube results were unavailable.")
            return None
        self.failures = 0
        if not isinstance(rows, list):
            self._warn("Some YouTube results were unavailable.")
            return None
        return rows

    def discover(self, tracked, rules, languages):
        blocked = set(rules["block"])
        pool = {
            k: v if v in languages else languages[0] for k, v in tracked.items() if k not in blocked
        }
        for k in rules["keep"]:
            if k not in blocked:
                pool.setdefault(k, languages[0])

        terms = queries(self.cfg, languages)
        cap = min(30, self.cfg["searches_per_day"])
        for _ in range(min(cap, len(terms))):
            stamp = self.clock()
            _, units, checked, _ = self.db.usage(stamp)
            if checked >= 50:
                break
            if units >= self.unit_limit:
                raise Limit()
            idx = self.db.reserve(stamp, "searches", cap)
            if idx is None:
                break
            lang, word = terms[idx % len(terms)]
            try:
                hits = self.call(
                    "search",
                    dict(
                        part="snippet",
                        type="video",
                        videoDuration="short",
                        q=word,
                        order="viewCount",
                        publishedAfter=(
                            self.now - timedelta(days=max(14, self.cfg["look_back_days"]))
                        ).isoformat(),
                        relevanceLanguage=lang,
                        maxResults=self.cfg.get("keyword_hits", 50),
                    ),
                )
            except Unavailable:
                hits = None
            if not isinstance(hits, list):
                self._warn("YouTube discovery was interrupted.")
                break
            hits = hits[: self.cfg.get("keyword_hits", 50)]
            self.hits += len(hits)
            for hit in hits:
                try:
                    k = hit["snippet"]["channelId"]
                except (KeyError, TypeError):
                    continue
                if (
                    not isinstance(k, str)
                    or not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", k)
                    or k in pool
                    or k in blocked
                ):
                    continue
                if self.db.reserve(stamp, "checked", 50) is None:
                    return pool
                pool[k] = lang
        return pool

    def _channels(self, pool, channels):
        uploads = {}
        for ids in batches(list(pool)):
            rows = self._items("channels", part="snippet,statistics,contentDetails", id=ids)
            requested = set(ids.split(","))
            for row in rows or []:
                try:
                    k, stats = row["id"], row["statistics"]
                    if k not in requested or k in channels:
                        continue
                    title = row["snippet"]["title"]
                    playlist = row["contentDetails"]["relatedPlaylists"]["uploads"]
                    if not isinstance(title, str) or not isinstance(playlist, str) or not playlist:
                        raise ValueError("Invalid channel")
                    subs = (
                        None
                        if stats.get("hiddenSubscriberCount")
                        else count(stats.get("subscriberCount"))
                    )
                    channels[k] = Channel(k, title, subs, pool[k], [])
                    uploads[k] = playlist
                    requested.remove(k)
                except (KeyError, TypeError, ValueError, AttributeError):
                    self._warn("Some channel details were missing.")
            if requested:
                self._warn("Some channel details were missing.")
        return uploads

    def _uploads(self, uploads):
        owners = {}
        size = self.cfg.get("uploads_per_channel", 50 if enabled(self.cfg, self.now) else 20)
        for channel_id, playlist in uploads.items():
            rows = self._items(
                "playlistItems", part="contentDetails", playlistId=playlist, maxResults=size
            )
            if rows is None:
                continue
            if not rows:
                self.incomplete.discard(channel_id)
                continue
            valid = {}
            for row in rows:
                try:
                    vid = row["contentDetails"]["videoId"]
                    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid) or vid in owners:
                        raise ValueError("Invalid upload")
                    valid[vid] = channel_id
                except (KeyError, TypeError, ValueError):
                    self._warn("Some upload details were missing.")
                    break
            else:
                # Keep the playlist order so batches are deterministic.
                owners.update(valid)
        return owners

    def _videos(self, channels, owners):
        remaining = Counter(owners.values())
        source = "sample" if isinstance(self.call, Sample) else "length_guess"
        for ids in batches(list(owners)):
            rows = self._items(
                "videos", part="snippet,contentDetails,statistics,liveStreamingDetails", id=ids
            )
            pending = set(ids.split(","))
            for row in rows or []:
                try:
                    vid = row["id"]
                    if vid not in pending:
                        continue
                    owner = owners[vid]
                    video = as_video(row, owner, self.now, source)
                    self.reviewed += 1
                    pending.remove(vid)
                    remaining[owner] -= 1
                    if not remaining[owner]:
                        self.incomplete.discard(owner)
                    if video:
                        channels[owner].videos.append(video)
                except (KeyError, TypeError, ValueError, AttributeError, OverflowError):
                    self._warn("Some video details were missing.")
            if pending:
                self._warn("Some video details were missing.")

    def collect(self, tracked, rules, languages):
        channels = {}
        self.incomplete = (set(tracked) | set(rules["keep"])) - set(rules["block"])
        try:
            pool = self.discover(tracked, rules, languages)
            self.incomplete.update(pool)
            uploads = self._channels(pool, channels)
            owners = self._uploads(uploads)
            self._videos(channels, owners)
        except Limit:
            self._warn("YouTube daily unit limit reached. Reading stopped.")
        except Unavailable:
            self._warn("YouTube could not be read today.")
        else:
            if self.notes and not channels:
                self.notes = ["YouTube could not be read today."]
        for c in channels.values():
            c.videos.sort(key=lambda v: v.published, reverse=True)
        return list(channels.values())
