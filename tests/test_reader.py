"""Exercise the source boundary without network, credentials or files."""

import unittest
from unittest.mock import Mock

import finder
from run import report
from sources.samples import Sample, cid
from sources.youtube import Reader, Unavailable
from store import Store
from tests.fixtures import defaults
from tests.test_base import NOW
from tests.test_finder import channel


class MatchTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.rules = defaults()
        self.c = channel(hits=7)
        self.first = self.c.videos[0]

    def test_topic_is_specific_to_this_video(self):
        self.first.title = "Gardening"
        picks = finder.pick([self.c], set(), self.cfg, NOW)
        self.assertEqual(picks[0].video, self.c.videos[1])
        self.assertEqual(
            (picks[0].topic, picks[0].keyword, picks[0].field), ("crypto", "bitcoin", "title")
        )

    def test_words_do_not_cross_fields_or_match_substrings(self):
        self.first.title = "Microstocks and digital"
        self.first.description = "bank"
        self.assertFalse(finder.topic(self.first, self.c, self.cfg))
        self.assertEqual(finder.match(self.first, self.c, self.cfg), ("", "", ""))

    def test_title_priority_and_description_fallback(self):
        self.first.title = "New AI AGENT"
        self.first.description = "Bitcoin prices"
        self.assertEqual(finder.match(self.first, self.c, self.cfg), ("ai", "ai agent", "title"))
        self.first.title = "Market recap"
        self.assertEqual(
            finder.match(self.first, self.c, self.cfg), ("crypto", "bitcoin", "description")
        )

    def test_block_overrides_keep_even_when_full(self):
        self.cfg["max_channels"] = 1
        self.rules.update(keep=[cid(0), cid(1)], block=[cid(1)])
        candidates = [self.c, channel(1), channel(2)]
        result = finder.select_channels(candidates, set(), self.rules, self.cfg, NOW)
        self.assertEqual([c.id for c in result], [cid(0)])

    def test_keep_does_not_force_off_topic_picks(self):
        other = channel(hits=0)
        self.rules["keep"] = [other.id]
        active = finder.select_channels([other], set(), self.rules, self.cfg, NOW)
        self.assertEqual(active, [other])
        self.assertEqual(finder.pick(active, set(), self.cfg, NOW), [])


class UploadTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.rules = defaults()
        self.db = Store()
        self.addCleanup(self.db.close)
        self.sample = Sample(NOW)

    def read(self, call):
        reader = Reader(call, self.db, self.cfg, NOW)
        picks = []
        report(reader, self.db, self.cfg, self.rules, ["en"], NOW, capture=picks)
        return reader, picks

    def test_documented_upload_playlist_and_probability(self):
        def transport(resource, params):
            if resource == "channels":
                self.assertIn("contentDetails", params["part"].split(","))
            if resource == "playlistItems":
                self.assertTrue(params["playlistId"].startswith("sample-uploads-"))
            if resource == "videos":
                self.assertIn("liveStreamingDetails", params["part"].split(","))
            return self.sample(resource, params)

        reader, picks = self.read(transport)
        self.assertFalse(reader.notes)
        self.assertEqual(len(picks), 5)
        self.assertTrue(all(p.video.source == "length_guess" for p in picks))
        self.assertTrue(all(p.video.source == "sample" for p in self.read(self.sample)[1]))

    def test_only_known_short_durations_and_no_broadcasts(self):
        def transport(resource, params):
            rows = self.sample(resource, params)
            if resource == "videos":
                for row in rows:
                    index = int(row["id"][6:])
                    if index < 4:
                        row["contentDetails"]["duration"] = ("PT3M", "PT3M1S", "PT0S", "")[index]
                    if index in (4, 5):
                        row["snippet"]["liveBroadcastContent"] = (
                            "live" if index == 4 else "upcoming"
                        )
                    if index == 6:
                        row["liveStreamingDetails"] = {"actualEndTime": NOW.isoformat()}
            return rows

        channels = Reader(transport, self.db, self.cfg, NOW).collect({}, self.rules, ["en"])
        ids = {int(v.id[6:]) for v in channels[0].videos}
        self.assertIn(0, ids)
        self.assertTrue(ids.isdisjoint({1, 2, 3, 4, 5, 6, 19}))

    def test_search_outage_keeps_tracked_channels(self):
        self.read(self.sample)

        def no_search(resource, params):
            if resource == "search":
                raise Unavailable()
            return self.sample(resource, params)

        reader, picks = self.read(no_search)
        self.assertTrue(reader.notes)
        self.assertEqual(reader.incomplete, set())
        self.assertEqual(len(picks), 5)
        self.assertEqual(len(self.db.tracked()), 6)

    def test_one_bad_playlist_preserves_other_picks(self):
        def outage(resource, params):
            if resource == "playlistItems" and params["playlistId"].endswith("03"):
                raise Unavailable()
            return self.sample(resource, params)

        reader, picks = self.read(outage)
        self.assertTrue(reader.notes)
        self.assertEqual(reader.incomplete, {cid(3)})
        self.assertEqual(len(picks), 5)
        self.assertNotIn(cid(3), {p.channel.id for p in picks})

    def test_video_batch_outage_preserves_later_batches(self):
        failed = False

        def transport(resource, params):
            nonlocal failed
            if resource == "videos" and not failed:
                failed = True
                raise Unavailable()
            return self.sample(resource, params)

        reader, picks = self.read(transport)
        self.assertTrue(reader.notes)
        self.assertEqual(reader.incomplete, {cid(0), cid(1), cid(2)})
        self.assertGreaterEqual(len(picks), 3)
        self.assertNotIn(cid(0), {p.channel.id for p in picks})

    def test_one_invalid_row_does_not_poison_batch(self):
        def transport(resource, params):
            rows = self.sample(resource, params)
            if resource == "channels":
                del rows[3]["contentDetails"]
            if resource == "videos":
                rows.insert(0, {})
                rows.append(rows[1])
            return rows

        reader, picks = self.read(transport)
        self.assertTrue(reader.notes)
        self.assertEqual(reader.incomplete, {cid(3)})
        self.assertEqual(len(picks), 5)
        self.assertEqual(len({v.id for v in picks[0].channel.videos}), len(picks[0].channel.videos))

    def test_failed_lookup_respects_unit_limit(self):
        self.cfg["unit_stop"] = 3

        def outage(resource, params):
            if resource == "playlistItems":
                raise Unavailable()
            return self.sample(resource, params)

        call = Mock(side_effect=outage)
        reader, picks = self.read(call)
        self.assertIn("limit", " ".join(reader.notes))
        self.assertFalse(picks)
        self.assertEqual(self.db.usage(NOW)[1], 3)
        previous = call.call_count
        self.read(call)
        self.assertEqual(call.call_count, previous)

    def test_empty_channel_is_complete_but_missing_uploads_are_unknown(self):
        self.sample.missing.add(1)
        reader, _ = self.read(self.sample)
        self.assertEqual(reader.incomplete, {cid(1)})
        self.assertNotIn(cid(8), reader.incomplete)

    def test_missing_video_and_channel_records_are_incomplete(self):
        def transport(resource, params):
            rows = self.sample(resource, params)
            if resource == "channels":
                rows = [r for r in rows if r["id"] != cid(3)]
            if resource == "videos":
                rows = [r for r in rows if r["id"] != "demo0000000"]
            return rows

        reader, _ = self.read(transport)
        self.assertEqual(reader.incomplete, {cid(0), cid(3)})

    def test_global_outage_and_cap_keep_existing_channel_slots(self):
        self.read(self.sample)
        previous = set(self.db.tracked())
        for cap in (2000, 1):
            self.cfg["unit_stop"] = cap
            reader, picks = self.read(Mock(side_effect=Unavailable))
            self.assertEqual(reader.incomplete, previous)
            self.assertFalse(picks)
            self.assertEqual(set(self.db.tracked()), previous)

    def test_always_failing_playlists_stop_after_three_consecutive_errors(self):
        def transport(resource, params):
            if resource == "playlistItems":
                raise Unavailable()
            return self.sample(resource, params)

        reader, _ = self.read(transport)
        self.assertEqual(self.db.usage(NOW)[1], 4)
        self.assertEqual(len(reader.incomplete), 10)

    def test_unavailable_pin_keeps_place_and_blocked_pin_does_not(self):
        self.cfg["max_channels"] = 2
        self.rules.update(keep=[cid(0), cid(1)], block=[cid(1)])
        self.sample.missing.add(0)
        reader, picks = self.read(self.sample)
        self.assertIn(cid(0), reader.incomplete)
        self.assertNotIn(cid(1), reader.incomplete)
        self.assertEqual(len(picks), 1)
        self.assertNotIn(picks[0].channel.id, self.rules["keep"])

    def test_absent_channel_does_not_spend_an_extra_slot(self):
        self.cfg["max_channels"] = 3
        self.read(self.sample)
        tracked = set(self.db.tracked())
        absent = next(iter(tracked))
        self.sample.missing.add(int(absent[2:]))
        reader, picks = self.read(self.sample)
        self.assertIn(absent, reader.incomplete)
        self.assertIn(absent, self.db.tracked())
        self.assertEqual(len(self.db.tracked()), 3)
        self.assertEqual(len(picks), 2)

    def test_daily_discovery_ceiling_persists_for_new_readers(self):
        def transport(resource, params):
            self.assertEqual(resource, "search")
            return [{"snippet": {"channelId": cid(i)}} for i in range(50)]

        call = Mock(side_effect=transport)
        for expected in (50, 0):
            reader = Reader(call, self.db, self.cfg, NOW)
            self.assertEqual(len(reader.discover({}, self.rules, ["en"])), expected)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(self.db.usage(NOW)[:3], (1, 0, 50))
