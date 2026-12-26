"""SQLite boundary. UTC timestamps sort in chronological order."""

import sqlite3
from datetime import UTC, timedelta
from uuid import uuid4

SCHEMA = """
CREATE TABLE IF NOT EXISTS channels (
 channel_id TEXT PRIMARY KEY,title TEXT,topic TEXT,language TEXT,subscribers INTEGER,
 status TEXT NOT NULL,added_at TEXT NOT NULL,fetched_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS shorts (
 video_id TEXT PRIMARY KEY,channel_id TEXT NOT NULL,title TEXT,published_at TEXT NOT NULL,
 seconds INTEGER,views INTEGER,short_source TEXT NOT NULL,sent_at TEXT,fetched_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS view_readings (
 video_id TEXT NOT NULL, slot TEXT NOT NULL, fetched_at TEXT NOT NULL, views INTEGER NOT NULL,
 PRIMARY KEY(video_id,slot));
CREATE INDEX IF NOT EXISTS readings_expiry ON view_readings(fetched_at);
CREATE TABLE IF NOT EXISTS watch_start (
 video_id TEXT PRIMARY KEY,fetched_at TEXT NOT NULL,views INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS own_videos (
 account TEXT NOT NULL,video_id TEXT NOT NULL,published_at TEXT NOT NULL,seconds INTEGER,
 topic TEXT,caption TEXT,link TEXT,PRIMARY KEY(account,video_id));
CREATE TABLE IF NOT EXISTS own_numbers (
 account TEXT NOT NULL,video_id TEXT NOT NULL,day TEXT NOT NULL,views INTEGER,reach INTEGER,
 likes INTEGER,comments INTEGER,shares INTEGER,saves INTEGER,avg_watch REAL,skip_rate REAL,
 source TEXT NOT NULL,PRIMARY KEY(account,video_id,day));
CREATE TABLE IF NOT EXISTS tests (
 id INTEGER PRIMARY KEY,account TEXT NOT NULL,question TEXT NOT NULL,side_a TEXT NOT NULL,
 side_b TEXT NOT NULL,kept_same TEXT,started_on TEXT NOT NULL,ended_on TEXT,verdict TEXT);
CREATE TABLE IF NOT EXISTS runs (
 job TEXT NOT NULL,due_key TEXT NOT NULL,status TEXT NOT NULL,at TEXT NOT NULL,
 note TEXT,PRIMARY KEY(job,due_key));
CREATE TABLE IF NOT EXISTS budget (
 day TEXT PRIMARY KEY, searches INTEGER DEFAULT 0, units INTEGER DEFAULT 0,
 checked INTEGER DEFAULT 0, cursor INTEGER DEFAULT 0);
"""


def utc(now):
    return now.astimezone(UTC).isoformat()


class Store:
    def __init__(self, root=None):
        self.root = root
        if root:
            root.mkdir(exist_ok=True, parents=True)
        self.db = sqlite3.connect(root / "coach.sqlite" if root else ":memory:", timeout=20)
        self.db.execute("PRAGMA secure_delete=ON")
        self.db.executescript(SCHEMA)

    def close(self):
        self.db.close()

    def log(self, line, secrets=()):
        from message import scrub

        if self.root:
            with (self.root / "events.log").open("a", encoding="utf-8") as out:
                print(scrub(line, secrets), file=out)

    def maintain(self, now):
        cutoff = utc(now - timedelta(days=29))
        with self.db as db:
            for name in ("channels", "shorts", "view_readings", "watch_start"):
                db.execute(f"DELETE FROM {name} WHERE fetched_at<=?", (cutoff,))
        if not self.root:
            return
        folder = self.root / "backups"
        folder.mkdir(exist_ok=True)
        dest = folder / now.strftime("%G-W%V.sqlite")
        if not dest.exists():
            # Build from an allowlist, never copy pages from the working database.
            temp = dest.with_suffix("." + uuid4().hex + ".partial")
            backup = sqlite3.connect(temp)
            try:
                backup.execute("ATTACH DATABASE ? AS src", (str(self.root / "coach.sqlite"),))
                with backup:
                    backup.execute("BEGIN")
                    for table in ("runs", "own_videos", "own_numbers", "tests"):
                        (sql,) = backup.execute(
                            "SELECT sql FROM src.sqlite_master WHERE name=?", (table,)
                        ).fetchone()
                        backup.execute(sql)
                        backup.execute(f"INSERT INTO main.{table} SELECT * FROM src.{table}")
            finally:
                backup.close()
            temp.replace(dest)
        for old in sorted(folder.glob("????-W??.sqlite"))[:-4]:
            old.unlink()

    def claim(self, job, key, now):
        token = uuid4().hex
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT status,at FROM runs WHERE job=? AND due_key=?", (job, key)
            ).fetchone()
            if row and (
                row[0] in ("done", "sending")
                or row[0] == "started"
                and row[1] > utc(now - timedelta(hours=1))
            ):
                return None
            db.execute(
                "REPLACE INTO runs VALUES (?,?,?,?,?)", (job, key, "started", utc(now), token)
            )
            return token

    def notes(self, job, key):
        from datetime import date

        lines = []
        last, uncertain = self.db.execute(
            "SELECT max(due_key), max(status='sending' AND note!='acknowledged') FROM runs WHERE job=? AND due_key<? AND status IN ('sending','done')",
            (job, key),
        ).fetchone()
        if uncertain:
            lines.append("An earlier delivery was unconfirmed. It was not repeated.")
        if job == "finder" and last:
            gap = (date.fromisoformat(key) - date.fromisoformat(last)).days - 1
            if gap:
                lines.append(f"Missed {gap} day{'s' if gap != 1 else ''}. Showing today only.")
        return lines

    def transition(self, job, key, token, before, after, now, ids=()):
        with self.db as db:
            changed = db.execute(
                "UPDATE runs SET status=?,at=? WHERE job=? AND due_key=? AND status=? AND note=?",
                (after, utc(now), job, key, before, token),
            ).rowcount
            if not changed:
                raise RuntimeError("Run claim expired")
            if after == "sending":
                for vid in ids:
                    if not db.execute(
                        "UPDATE shorts SET sent_at=? WHERE video_id=? AND sent_at IS NULL",
                        (utc(now), vid),
                    ).rowcount:
                        raise RuntimeError("Cannot reserve this Short")
            if after == "failed" and before == "sending":
                db.executemany(
                    "UPDATE shorts SET sent_at=NULL WHERE video_id=?", [(i,) for i in ids]
                )
            if after == "done":
                db.execute(
                    "UPDATE runs SET note='acknowledged' WHERE job=? AND due_key<? AND status='sending'",
                    (job, key),
                )

    def sent(self):
        return {
            r[0] for r in self.db.execute("SELECT video_id FROM shorts WHERE sent_at IS NOT NULL")
        }

    def counts(self):
        return tuple(
            self.db.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
            for t in ("channels", "shorts")
        )

    def tracked(self):
        return dict(
            self.db.execute(
                "SELECT channel_id,language FROM channels WHERE status IN ('active','kept')"
            )
        )

    def save(self, channel, status, now, topic=""):
        c, stamp = channel, utc(now)
        with self.db as db:
            db.execute(
                """INSERT INTO channels VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(channel_id) DO UPDATE SET title=excluded.title, topic=excluded.topic,
                language=excluded.language, subscribers=excluded.subscribers, status=excluded.status,
                fetched_at=excluded.fetched_at""",
                (c.id, c.title, topic, c.language, c.subscribers, status, stamp, stamp),
            )
            if status in ("active", "kept"):
                db.executemany(
                    """INSERT INTO shorts VALUES(?,?,?,?,?,?,?,NULL,?)
                    ON CONFLICT(video_id) DO UPDATE SET title=excluded.title, views=excluded.views,
                    seconds=excluded.seconds,short_source=excluded.short_source,fetched_at=excluded.fetched_at""",
                    [
                        (v.id, c.id, v.title, utc(v.published), v.seconds, v.views, v.source, stamp)
                        for v in c.videos
                    ],
                )

                self._record(db, ((v.id, stamp, v.views) for v in c.videos if v.views is not None))

    @staticmethod
    def _record(db, rows):
        # One reported value per video per UTC hour. A later scan can correct it.
        db.executemany(
            """INSERT INTO view_readings VALUES(?,?,?,?)
            ON CONFLICT(video_id,slot) DO UPDATE SET fetched_at=excluded.fetched_at,views=excluded.views
            WHERE excluded.fetched_at>=view_readings.fetched_at""",
            ((vid, stamp[:13], stamp, value) for vid, stamp, value in rows),
        )

    def record_readings(self, rows):
        with self.db as db:
            self._record(db, rows)

    def watch(self, picks, now):
        with self.db as db:
            db.executemany(
                "INSERT OR IGNORE INTO watch_start VALUES(?,?,?)",
                [(p.video.id, utc(now), p.video.views) for p in picks],
            )

    def followups(self):
        """Use the first reading in each later 24-hour window, preserving gaps."""
        from datetime import datetime

        result = []
        for vid, title, start, total in self.db.execute(
            """SELECT w.video_id,s.title,w.fetched_at,w.views FROM watch_start w
               JOIN shorts s ON w.video_id=s.video_id ORDER BY w.fetched_at DESC,w.rowid DESC LIMIT 100"""
        ):
            readings = [(0, start, total)]
            first = datetime.fromisoformat(start)
            for hours in (24, 48, 72):
                row = self.db.execute(
                    """SELECT fetched_at,views FROM view_readings
                    WHERE video_id=? AND fetched_at>=? AND fetched_at<? ORDER BY slot LIMIT 1""",
                    (
                        vid,
                        utc(first + timedelta(hours=hours)),
                        utc(first + timedelta(hours=hours + 24)),
                    ),
                ).fetchone()
                if row:
                    readings.append((hours, *row))
            result.append((vid, title, readings))
        return result

    def observations(self, video_id):
        rows = self.db.execute(
            """SELECT fetched_at,views FROM view_readings
            WHERE video_id=? ORDER BY slot DESC LIMIT 3""",
            (video_id,),
        ).fetchall()
        return tuple(reversed(rows))

    @staticmethod
    def pacific(now):
        from zoneinfo import ZoneInfo

        return now.astimezone(ZoneInfo("America/Los_Angeles")).date().isoformat()

    def usage(self, now):
        return self.db.execute(
            "SELECT searches,units,checked,cursor FROM budget WHERE day=?", (self.pacific(now),)
        ).fetchone() or (0, 0, 0, 0)

    def reserve(self, now, kind, cap):
        day = self.pacific(now)
        assert kind in ("searches", "units", "checked")
        with self.db as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                """INSERT OR IGNORE INTO budget(day,cursor)
                        VALUES(?,coalesce((SELECT cursor FROM budget ORDER BY day DESC LIMIT 1),0))""",
                (day,),
            )
            n = db.execute(f"SELECT {kind} FROM budget WHERE day=?", (day,)).fetchone()[0]
            if n >= cap:
                return None
            cursor = self.usage(now)[3]
            db.execute(
                f"UPDATE budget SET {kind}={kind}+1,cursor=cursor+? WHERE day=?",
                (int(kind == "searches"), day),
            )
            return cursor

    def block(self, ids):
        with self.db as db:
            db.executemany(
                "UPDATE channels SET status='blocked' WHERE channel_id=?", [(k,) for k in ids]
            )

    def recently_active(self, now):
        threshold = utc(now - timedelta(days=30))
        return {
            r[0]
            for r in self.db.execute(
                "SELECT DISTINCT channel_id FROM shorts WHERE published_at>?", (threshold,)
            )
        }
