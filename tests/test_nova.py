import unittest
from unittest.mock import patch

import nova
import now_playing


class TestNova(unittest.TestCase):
    def test_backup_only_when_it_covers_the_saved_time(self):
        play = {"radio": "nova-classics", "artist": "Artist", "title": "Title",
                "played_at_epoch": 1000, "duration": 120}
        now_playing.cache.clear()
        self.addCleanup(now_playing.cache.clear)
        with patch("now_playing.fetch", side_effect=[TimeoutError(), ({"nova-classics": play}, {})]) as fetch:
            self.assertEqual(now_playing.lookup("Nova Classics", 1020),
                             {"artist": "Artist", "title": "Title"})
            self.assertEqual([call.args[0] for call in fetch.call_args_list], [nova.LIVE, nova.BACKUP])
        with patch("now_playing.fetch", side_effect=TimeoutError()):
            self.assertEqual(now_playing.lookup("Nova Classics", 1120), {})

    def test_last_play_is_display_only(self):
        play = {"radio": "nova-classics", "artist": "Artist", "title": "Title",
                "played_at_epoch": 1000, "duration": 120}
        now_playing.cache.clear()
        self.addCleanup(now_playing.cache.clear)
        with patch("now_playing.fetch", return_value=({"nova-classics": play}, {})):
            self.assertEqual(now_playing.lookup("Nova Classics", 1200, display=True),
                             {"artist": "Artist", "title": "Title", "lastPlayed": 1000})
            self.assertEqual(now_playing.lookup("Nova Classics", 1200), {})
            self.assertEqual(now_playing.lookup("Nova Classics", 2020, display=True), {})
        with patch("now_playing.fetch", side_effect=TimeoutError()):
            self.assertEqual(now_playing.lookup("Nova Classics", 1100, fresh=True, display=True)["title"], "Title")

    def test_timing_and_station(self):
        play = {"radio": "nova-classics", "artist": "Artist", "title": "Title",
                "played_at_epoch": 1000, "duration": 120}
        data = {"nova-classics": play}
        for at in (1000, 1119.9):
            self.assertEqual(now_playing.parse("Nova Classics", data, {}, at),
                             {"artist": "Artist", "title": "Title"})
        for at in (999, 1120):
            self.assertEqual(now_playing.parse("Nova Classics", data, {}, at), {})
        self.assertEqual(now_playing.parse("Nova Soul", data, {}, 1005), {})
        play["radio"] = "nova-soul"
        self.assertEqual(now_playing.parse("Nova Classics", data, {}, 1005), {})

    def test_history_uses_paris_date_and_real_rows(self):
        html = """<section class="wwt-page" data-radio="nova-classics">
        <div class="wwt-play-item"><span class="wwt-play-time">00:27</span>
        <a class="wwt-play-title wwt-track-link">A &amp; B</a>
        <span class="wwt-play-artist">Some Artist</span></div>
        <script>const template = '<div class="wwt-play-item">fake</div>';</script></section>"""
        with patch("nova.urlopen") as fetch:
            fetch.return_value.__enter__.return_value.read.return_value = html.encode()
            data = nova.history("Nova Classics", "2026-07-14T22:30:00Z")
        self.assertIn("date=2026-07-15&time=00%3A30", data["url"])
        self.assertEqual(data["tracks"], [{"artist": "Some Artist", "title": "A & B", "time": "00:27"}])

    def test_unknown_station(self):
        with patch("nova.urlopen") as fetch, self.assertRaises(ValueError):
            nova.history("Other", "2026-07-14T22:30:00Z")
        fetch.assert_not_called()
