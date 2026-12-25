from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import nts
import server

EPISODE = "https://www.nts.live/shows/example/episodes/example-1"
SCHEDULE = {"results": [{"broadcasts": [{
    "start_timestamp": "2026-12-24T13:00:00Z",
    "end_timestamp": "2026-12-24T14:00:00Z",
    "broadcast_title": "Example",
    "links": [{"rel": "details", "href": EPISODE.replace("/shows/", "/api/v2/shows/")}],
}]}]}
TRACK = {"artist": "Artist", "title": "Title", "offset": 60, "duration": 120}


class TestNTS(unittest.TestCase):
    def test_older_bookmark(self):
        with patch("now_playing.fetch", side_effect=[(SCHEDULE, {}), ({"results": [TRACK]}, {})]):
            result = nts.find_tracks({"source": "NTS 2", "created_at": "2026-12-24T14:02:00+01:00"})
        self.assertEqual(result["position"], 120)
        self.assertEqual(result["match"]["title"], "Title")

    def test_no_guessing(self):
        for entries in [[dict(TRACK, offset=None)], [TRACK, dict(TRACK, offset=90)],
                        [dict(TRACK, duration=None)]]:
            with patch("now_playing.fetch", return_value=({"results": entries}, {})):
                self.assertEqual(nts.tracklist(EPISODE, 100)["match"], {})
        with patch("now_playing.fetch", return_value=({"results": [TRACK]}, {})):
            self.assertEqual(nts.tracklist(EPISODE, 180)["match"], {})
            self.assertEqual(nts.tracklist(EPISODE, 60)["match"]["artist"], "Artist")
            self.assertEqual(nts.tracklist(EPISODE)["match"], {})

    def test_mixtape_uses_start_at_bookmark(self):
        record = {"mixtape_alias": {"stringValue": "memory-lane"},
                  "started_at": {"timestampValue": "2026-12-24T13:00:00Z"},
                  "title": {"stringValue": "Example"},
                  "show_alias": {"stringValue": "example"},
                  "episode_alias": {"stringValue": "example-1"}}
        at = nts.timestamp("2026-12-24T13:02:00Z")
        with patch("nts.mixtape_record", return_value=record) as lookup:
            info = nts.mixtape("Memory Lane", at)
            lookup.assert_called_once_with("memory-lane", at)
            self.assertEqual(info, {"source_url": EPISODE, "program": "Example", "position": 120})
            self.assertEqual(nts.mixtape("Memory Lane", at - 121), {})
            self.assertEqual(nts.mixtape("Memory Lane", at + 86400), {})
            record["episode_alias"]["stringValue"] = ""
            self.assertEqual(nts.mixtape("Memory Lane", at), {"program": "Example", "position": 120})

    def test_mixtape_needs_episode(self):
        with patch("now_playing.fetch") as fetch:
            with patch("nts.mixtape_record", return_value={}), self.assertRaises(ValueError):
                nts.find_tracks({"source": "Memory Lane", "created_at": "2026-12-24T13:02:00Z"})
            with self.assertRaises(ValueError):
                nts.tracklist("https://example.com/shows/a/episodes/b")
            fetch.assert_not_called()

    def test_late_publication_uses_original_episode(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(server, "DB", Path(temp) / "db"):
            at = datetime(2026, 12, 24, 13, 2, tzinfo=timezone.utc)
            with patch("server.datetime", wraps=datetime) as clock:
                clock.now.return_value = at
                with patch("now_playing.fetch", side_effect=[(SCHEDULE, {}), ({"results": []}, {})]):
                    item = server.save_discovery({"source": "NTS 1", "live": True, "context": "Note"})
            self.assertTrue(item["pending"])
            self.assertEqual(item["source_url"], EPISODE)
            with patch("now_playing.fetch", return_value=({"results": [TRACK]}, {})) as fetch:
                server.retry_tracks(at.timestamp() + 7200)
                fetch.assert_called_once_with(nts.API + "/shows/example/episodes/example-1/tracklist")
            with closing(server.connect()) as db:
                row = db.execute("SELECT * FROM discoveries").fetchone()
                self.assertEqual((row["artist"], row["title"], row["context"]), ("Artist", "Title", "Note"))
                self.assertEqual(row["created_at"], item["created_at"])
                self.assertEqual(db.execute("SELECT count(*) FROM pending_tracks").fetchone()[0], 0)
