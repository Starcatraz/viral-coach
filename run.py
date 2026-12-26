"""Local schedule and delivery. No connection on import."""

import os
import sys
import tomllib
from contextlib import closing
from datetime import UTC, datetime, time, timedelta
from pathlib import Path

from finder import pick, select_channels, topic
from message import Rejected, render
from sources.youtube import Reader
from store import Store


def due(job, local, at):
    past = local.time() >= time.fromisoformat(at)
    day = local.date()
    if job == "finder":
        return day.isoformat() if past else None
    if job == "coach":
        sunday = day - timedelta(days=(day.weekday() + 1) % 7)
        if sunday == day and not past:
            sunday -= timedelta(days=7)
        return sunday.strftime("%G-W%V")
    raise ValueError("Unknown job")


def deliver(db, job, key, now, make, send):
    if not key or not (token := db.claim(job, key, now)):
        return False
    try:
        text, ids = make()
        text = "\n".join([text, *db.notes(job, key)])
        db.transition(job, key, token, "started", "sending", now, ids)
    except Exception:
        db.transition(job, key, token, "started", "failed", now)
        raise
    try:
        send(text)
    except Rejected:
        db.transition(job, key, token, "sending", "failed", now, ids)
        raise
    # Any other interruption leaves the reservation in place.
    db.transition(job, key, token, "sending", "done", now)
    return True


BUNDLED = bool(getattr(sys, "frozen", False))
ASSETS = Path(__file__).resolve().parent
ROOT = Path(os.environ["LOCALAPPDATA"]) / "ViralCoach" if BUNDLED else ASSETS


def settings_path(name="settings.toml"):
    local = ROOT / "data" / name
    return local if local.is_file() else (ASSETS if BUNDLED else ROOT) / name


def settings():
    with settings_path().open("rb") as f:
        config = tomllib.load(f)
    with settings_path("channels.toml").open("rb") as f:
        return config, tomllib.load(f)


def report(reader, db, cfg, rules, languages, now, display_time=None, capture=None):
    db.block(rules["block"])
    tracked = db.tracked()
    channels = reader.collect(tracked, rules, languages)
    channels = [c for c in channels if c.id not in reader.incomplete]
    # A single missing playlist provides no contrary evidence about recent posts.
    # Keep its slot until the known activity ages out. Never send from stale rows.
    fresh = {c.id for c in channels if c.videos}
    reserved = (set(tracked) - fresh - set(rules["keep"])) & db.recently_active(now)
    unavailable_pins = set(rules["keep"]) - set(rules["block"]) - {c.id for c in channels}
    room = max(0, cfg["max_channels"] - len(reserved) - len(unavailable_pins))
    active = select_channels(channels, tracked, rules, dict(cfg, max_channels=room), now)
    selected = {c.id for c in active}
    for c in channels:
        if c.id in selected:
            db.save(
                c,
                "kept" if c.id in rules["keep"] else "active",
                now,
                next((t for v in c.videos if (t := topic(v, c, cfg))), ""),
            )
        elif c.id not in reserved:
            db.save(c, "dropped", now)
    items = pick(active, db.sent(), cfg, now)
    db.watch(items, now)
    for item in items:
        item.observations = db.observations(item.video.id)
    if items and items[0].alternative:
        rival = items[0].alternative
        rival.observations = db.observations(rival.video.id)
    if capture is not None:
        capture.extend(items)
    return render(items, display_time or now, cfg, reader.notes), [p.video.id for p in items]


def simulate(cfg):
    from sources.samples import Sample

    now = datetime(2026, 12, 22, 10, tzinfo=UTC)

    # The frozen December fixture is always on Pacific standard time.
    # Live usage still requires the full time zone database.
    class SampleStore(Store):
        @staticmethod
        def pacific(stamp):
            return (stamp.astimezone(UTC) - timedelta(hours=8)).date().isoformat()

    with closing(SampleStore()) as db:
        # These are invented observations for the demo only. No live history is synthesized.
        from sources.samples import sample_readings

        db.record_readings(sample_readings(now))
        reader = Reader(Sample(now), db, cfg, now)
        inbox, picks = [], []

        def trial():
            return report(reader, db, cfg, {"keep": [], "block": []}, ["en"], now, capture=picks)

        for _ in range(2):
            deliver(db, "finder", due("finder", now, "00:00"), now, trial, inbox.append)
        return picks, inbox, reader.notes


def demo(cfg):
    _, inbox, _ = simulate(cfg)
    print("OFFLINE SAMPLE • Fictional channels, no links • Nothing sent\n")
    if inbox:
        print(inbox[0])
    print(f"\nTwo starts · {len(inbox)} simulated delivery")


def validate(config, rules, connected=False):
    import re
    from zoneinfo import ZoneInfo

    from finder import queries

    cfg = config["finder"]
    for key, lo, hi in [
        ("preview_items", 1, 20),
        ("keyword_hits", 1, 50),
        ("uploads_per_channel", 10, 50),
    ]:
        if key in cfg and (type(cfg[key]) is not int or not lo <= cfg[key] <= hi):
            raise ValueError(key)
    terms = cfg.get("keywords", [])
    if (
        not isinstance(terms, list)
        or len(terms) > 100
        or any(not isinstance(w, str) or not w.strip() or len(w) > 100 for w in terms)
    ):
        raise ValueError("Invalid keywords")
    for key, lo, hi in [
        ("items", 1, 5),
        ("look_back_days", 1, 28),
        ("unit_stop", 1, 2000),
        ("searches_per_day", 0, 30),
        ("max_channels", 1, 200),
    ]:
        if type(cfg[key]) is not int or not lo <= cfg[key] <= hi:
            raise ValueError(key)
    if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d", cfg["send_at"]):
        raise ValueError("send_at")
    if not 0 <= cfg["min_subscribers"] <= cfg["max_subscribers"] or cfg["min_views"] < 0:
        raise ValueError("Invalid range")
    if len(rules["keep"]) > cfg["max_channels"] or any(
        not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", k) for k in rules["keep"] + rules["block"]
    ):
        raise ValueError("Invalid channels")
    if connected:
        general = config["general"]
        ZoneInfo(general["timezone"])
        if not general["topics_languages"] or not queries(cfg, general["topics_languages"]):
            raise ValueError("Language or topic words missing")


def check(keys, reader, call):
    from sources.connection import verify_chat

    key, token, chat = keys

    def probe(fn):
        try:
            return bool(fn())
        except Exception:
            return False

    youtube = bool(key) and probe(
        lambda: reader.read("channels", part="id", forHandle="@YouTube") is not None
    )
    telegram = bool(token) and probe(lambda: call("getMe", {})["ok"])
    private = telegram and verify_chat(call, chat)
    for label, value, ok in zip(
        ("YouTube key", "Telegram bot", "Private chat"), keys, (youtube, telegram, private)
    ):
        print(label, "OK" if ok else "present but unverified" if value else "missing")
    return 0 if youtube and telegram and private else 1


def connected(command, config, rules):
    if command not in ("check", "preview", "preview-cards", "send"):
        raise ValueError("Unsupported action")
    from zoneinfo import ZoneInfo

    from message import Telegram, cards, scrub
    from sources.connection import bot, credentials, google, verify_chat

    cfg = config["finder"]
    general = config["general"]
    zone = ZoneInfo(general["timezone"])
    now = datetime.now(UTC)
    local = now.astimezone(zone)
    with closing(Store(ROOT / "data")) as db:
        db.maintain(now)
        key = due("finder", local, cfg["send_at"])
        if command == "send" and not key:
            print("Not due yet.")
            return 0
        keys = credentials()
        reader = Reader(google(keys[0]), db, cfg, now, lambda: datetime.now(UTC))
        call = bot(keys[1])
        if command == "check":
            return check(keys, reader, call)
        if not keys[0] or command == "send" and not all(keys):
            print("Run setup.py first.")
            return 1
        if command == "send" and not verify_chat(call, keys[2]):
            print("Could not verify the saved private recipient. Nothing sent.")
            return 1
        picks = []

        def make():
            text, ids = report(
                reader, db, cfg, rules, general["topics_languages"], now, local, capture=picks
            )
            return scrub(text, keys), ids

        if command == "preview-cards":
            # Desktop-only response. Never part of the offline handoff.
            import json

            make()
            rows = cards(picks)
            for row in rows:
                for detail in (row, row["alternative"]):
                    if detail:
                        for field in ("title", "channel", "keyword", "topic"):
                            detail[field] = scrub(detail[field], keys)
            print(json.dumps(dict(cards=rows, notes=reader.notes, usage=db.usage(now)[:2])))
            return int(bool(reader.notes))
        if command == "preview":
            print(make()[0])
            print("Preview only. Nothing sent.")
        elif command == "send":
            sent = deliver(db, "finder", key, now, make, Telegram(call, keys[2]).send)
            print("Telegram confirmed delivery." if sent else "Already claimed. No repeat.")
        searches, units, checked, _ = db.usage(now)
        print(f"Pacific day · {searches} searches · {units} units · {checked} new channels checked")
        db.log(f"{now.isoformat()} {command} searches={searches} units={units}", keys)
        return int(bool(reader.notes))


def main(argv=None):
    import argparse

    from message import Uncertain

    parser = argparse.ArgumentParser(
        description="Offline demo by default. Only send can post to Telegram."
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="demo",
        choices=("demo", "status", "preview", "preview-cards", "check", "send"),
    )
    parser.add_argument("--json", action="store_true", help="Offline demo or status only")
    args = parser.parse_args(argv)
    command = args.command
    if command in ("demo", "status"):
        from workspace import offline

        return offline(command, args.json)
    if args.json:
        parser.error("--json supports only offline demo and status")
    try:
        config, rules = settings()
        validate(config, rules, True)
        return connected(command, config, rules)
    except ImportError:
        print("Missing dependency. See README for Windows setup.")
    except Rejected:
        print("Telegram refused this message. Check the private chat before trying again.")
    except Uncertain:
        print("Delivery unconfirmed. Check Telegram. No automatic repeat.")
    except (ValueError, KeyError):
        print("Check settings.toml and channels.toml. Connected commands require setup.py.")
    except Exception:
        print(
            "Run stopped. Check setup, time zone data, disk access and network. No automatic retry."
        )
    return 1


if __name__ == "__main__":
    import sys

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    raise SystemExit(main())
