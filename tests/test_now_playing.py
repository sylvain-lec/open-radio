from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import now_playing
import server


def fip(start, end):
    return {"stationId": 7, "steps": {"song": {
        "start": start, "end": end, "embedType": "song",
        "highlightedArtists": ["Artist"], "title": "Title"}}}


class TestMetadata(unittest.TestCase):
    def test_exact_intervals_and_station(self):
        data = fip(100, 200)
        self.assertEqual(now_playing.parse("FIP", data, {}, 100),
                         {"artist": "Artist", "title": "Title"})
        self.assertEqual(now_playing.parse("FIP", data, {}, 200), {})
        self.assertEqual(now_playing.parse("FIP Jazz", data, {}, 120), {})
        data["steps"]["other"] = fip(110, 150)["steps"]["song"]
        self.assertEqual(now_playing.parse("FIP", data, {}, 120), {})

    def test_meuh_midnight_and_expiry(self):
        headers = {"Last-Modified": "Thu, 24 Dec 2026 23:00:10 GMT"}
        song = [{"time": "23:59:50", "expire": 20, "artist": "A", "titre": "T"}]
        midnight = datetime(2026, 12, 24, 23, tzinfo=timezone.utc).timestamp()
        self.assertEqual(now_playing.parse("Radio Meuh", song, headers, midnight)["title"], "T")
        self.assertEqual(now_playing.parse("Radio Meuh", song, headers, midnight + 30), {})

    def test_airbreak_and_stale_play(self):
        play = {"airdate": "2026-12-24T06:00:00-08:00", "play_type": "airbreak",
                "song": "Previous", "artist": "Artist"}
        at = datetime.fromisoformat(play["airdate"]).timestamp()
        self.assertEqual(now_playing.parse("KEXP (Seattle)", {"results": [play]}, {}, at), {})
        play["play_type"] = "trackplay"
        self.assertEqual(now_playing.parse("KEXP (Seattle)", {"results": [play]}, {}, at + 301), {})


class TestDeferredSave(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        db = patch.object(server, "DB", Path(temp.name) / "radio.sqlite3")
        db.start()
        self.addCleanup(db.stop)
        now_playing.cache.clear()
        self.addCleanup(now_playing.cache.clear)

    def saved(self):
        with closing(server.connect()) as db:
            return dict(db.execute("SELECT * FROM discoveries").fetchone())

    def test_delayed_match_preserves_original_bookmark(self):
        def feed(url):
            at = datetime.fromisoformat(item["created_at"]).timestamp()
            return fip(at - 1, at + 2), {}

        with patch("now_playing.fetch", side_effect=[TimeoutError(), (fip(0, 1), {}), (fip(0, 1), {})]):
            item = server.save_discovery({"source": "FIP", "context": "Note", "live": True})
            self.assertTrue(item["pending"])
            at = datetime.fromisoformat(item["created_at"]).timestamp()
            server.retry_tracks(at + 10)
            server.retry_tracks(at + 30)
            self.assertEqual(self.saved()["title"], "")
        with patch("now_playing.fetch", side_effect=feed):
            server.retry_tracks(at + 60)
        saved = self.saved()
        self.assertEqual((saved["artist"], saved["title"]), ("Artist", "Title"))
        self.assertEqual((saved["id"], saved["created_at"], saved["context"]),
                         (item["id"], item["created_at"], "Note"))

    def test_next_track_never_replaces_unresolved_bookmark(self):
        with patch("now_playing.fetch", return_value=(fip(0, 1), {})):
            item = server.save_discovery({"source": "FIP", "live": True})
        at = datetime.fromisoformat(item["created_at"]).timestamp()
        with patch("now_playing.fetch", return_value=(fip(at + 1, at + 300), {})):
            for delay in (10, 30, 60, 120):
                server.retry_tracks(at + delay)
        self.assertEqual(self.saved()["title"], "")
        with closing(server.connect()) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM pending_tracks").fetchone()[0], 0)

    def test_manual_and_unsupported_stations(self):
        with patch("now_playing.fetch") as fetch:
            item = server.save_discovery({"source": "FIP", "title": "Manual", "live": True})
            self.assertEqual(item["title"], "Manual")
            self.assertNotIn("pending", server.save_discovery({"source": "Dublab", "live": True}))
            fetch.assert_not_called()
