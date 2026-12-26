import unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import run
import video_feed as feed
from sources.samples import Sample
from tests.fixtures import defaults
from tests.test_base import NOW


class Feed(unittest.TestCase):
    def test_sources(self):
        vid = "aBcDefGhI_J"
        url = "https://i.ytimg.com/vi/" + vid + "/mqdefault.jpg"
        self.assertEqual(feed.image_url(vid, url), url)
        for bad in (
            "http://i.ytimg.com/vi/" + vid + "/default.jpg",
            url + "?key=test",
            url.replace(vid, "WrongVideo1"),
            url.replace("i.ytimg.com", "example.com"),
            "file:///D:/test.png",
            None,
        ):
            self.assertFalse(feed.image_url(vid, bad))

    def test_preview_and_follow_up(self):
        cfg, rules = defaults()
        moment = NOW

        def transport(resource, params):
            rows = Sample(NOW)(resource, params)
            if resource == "videos":
                for row in rows:
                    row["snippet"]["thumbnails"] = {
                        "medium": {"url": "https://i.ytimg.com/vi/" + row["id"] + "/mqdefault.jpg"}
                    }
                    row["statistics"].update(likeCount="300", commentCount="27")
            return rows

        with (
            TemporaryDirectory() as temp,
            patch.object(run, "ROOT", Path(temp)),
            patch("sources.connection.google", return_value=transport),
            patch("sources.connection.credentials", side_effect=AssertionError),
            patch("socket.socket.connect", side_effect=AssertionError),
        ):
            for i in range(4):
                data = feed.preview("demo", cfg, rules, ["en"], moment)
                row = data["cards"][0]
                self.assertEqual(len(data["cards"]), 5)
                self.assertEqual(row["likes"], 300)
                self.assertEqual(row["comments"], 27)
                self.assertIn("mqdefault.jpg", row["thumbnail"])
                self.assertGreater(data["reviewed"], 5)
                self.assertEqual(len(row["checkpoints"]), i + 1)
                moment += timedelta(days=1)

    def test_thumbnail_is_a_small_verified_jpeg(self):
        import io
        from unittest.mock import MagicMock

        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Optional Pillow")
        stream = io.BytesIO()
        Image.new("RGB", (320, 180), "blue").save(stream, "JPEG")
        mock = MagicMock()
        response = mock.open.return_value.__enter__.return_value
        response.headers.get_content_type.return_value = "image/jpeg"
        response.read.return_value = stream.getvalue()
        vid = "aBcDefGhI_J"
        with patch("video_feed.build_opener", return_value=mock):
            self.assertIsNone(feed.poster(vid, "file:///private.jpg"))
            mock.open.assert_not_called()
            image = feed.poster(vid, "https://i.ytimg.com/vi/" + vid + "/mqdefault.jpg")
            self.assertEqual(image.size, (176, 99))
            self.assertFalse(mock.open.call_args.args[0].headers)
            response.read.return_value = b"x" * 512001
            self.assertIsNone(feed.poster(vid, "https://i.ytimg.com/vi/" + vid + "/mqdefault.jpg"))

    def test_explicit_live_limit_is_separate_from_delivery(self):
        cfg, rules = defaults()
        cfg.update(items=1, preview_items=10)
        with (
            TemporaryDirectory() as temp,
            patch.object(run, "ROOT", Path(temp)),
            patch("sources.connection.google", return_value=lambda n, p: Sample(NOW)(n, p)),
        ):
            data = feed.preview("mock", cfg, rules, ["en"], NOW)
            self.assertEqual(len(data["cards"]), 6)
            self.assertEqual(len(run.simulate(cfg)[0]), 1)

    def test_link_preview_canonicalizes_and_drops_tracking(self):
        ident = "AbCdEfGhI_1"
        for link in (
            "https://www.youtube.com/watch?v=" + ident + "&list=drop",
            "https://youtu.be/" + ident + "?si=ignore",
            "https://youtube.com/shorts/" + ident + "?feature=share",
            "https://m.youtube.com/watch?v=" + ident,
        ):
            self.assertEqual(feed.public_id(link), ident)
        for link in (
            "http://youtu.be/" + ident,
            "https://youtu.be.evil.example/" + ident,
            "https://example.com@www.youtube.com/watch?v=" + ident,
            "https://www.youtube.com/watch?v=" + ident + "&v=" + ident,
            "https://youtu.be/bad",
            "file:///watch?v=" + ident,
        ):
            self.assertEqual(feed.public_id(link), "")

    def test_public_card_has_no_secrets_or_untrusted_html(self):
        vid = "AbCdEfGhI_1"
        metadata = {
            "thumbnail_url": "https://example.com/elsewhere.jpg",
            "title": "A test",
            "author_name": "Creator",
            "html": "<script>untrusted</script>",
        }
        with (
            patch("sources.connection.request", return_value=metadata) as request,
            patch("video_feed.poster", return_value=None) as poster,
            patch("sources.connection.credentials", side_effect=AssertionError),
        ):
            row, photo = feed.public_card(vid)
            self.assertIsNone(photo)
            self.assertEqual(row, dict(title="A test", channel="Creator", url=feed.watch_url(vid)))
            self.assertEqual(len(request.call_args.args), 1)
            self.assertIn("https://www.youtube.com/oembed?", request.call_args.args[0])
            self.assertNotIn("example.com", str(poster.call_args_list))
            with self.assertRaises(ValueError):
                feed.public_card("bad")
            request.assert_called_once()
