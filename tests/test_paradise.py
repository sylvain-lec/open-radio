import unittest
from unittest.mock import patch

import now_playing
import paradise


def play(start, duration, title="Song", channel=0):
    return {"chan": channel, "play_time": start * 1000, "duration": str(duration * 1000),
            "artist": "Artist", "title": title}


class TestParadise(unittest.TestCase):
    def test_crossfade_and_boundaries(self):
        data = {"chan": 0, "song": [play(100, 120), play(215, 200, "Next")]}
        for at, title in [(99, None), (100, "Song"), (214, "Song"), (215, "Next"), (415, None)]:
            with self.subTest(at=at):
                result = now_playing.parse("Paradise Main Mix", data, {}, at)
                self.assertEqual(result.get("title"), title)

    def test_wrong_channel_and_untimed_station(self):
        data = {"chan": 0, "song": [play(100, 120, channel=2)]}
        self.assertEqual(paradise.current("Paradise Main Mix", data, 110), {})
        self.assertEqual(paradise.current("Paradise Rock Mix", data, 110), {})
        data = {"chan": 11, "song": [dict(play(100, -1, channel=11), artist=" ")]}
        self.assertEqual(paradise.current("Paradise Sanctuary", data, 110), {})

    def test_history_excludes_later_plays(self):
        data = {"chan": 0, "song": [play(100, 120), play(215, 200, "Next")]}
        result = paradise.history("Paradise Main Mix", "1970-01-01T00:02:00Z", data)
        self.assertEqual([row["title"] for row in result["tracks"]], ["Song"])
        self.assertEqual(paradise.history("Paradise Main Mix", "1970-01-03T00:00:00Z", data)["tracks"], [])

    def test_delayed_lookup_and_fallback(self):
        now_playing.cache.clear()
        self.addCleanup(now_playing.cache.clear)
        data = {"chan": 0, "song": [play(215, 200, "Next"), play(100, 120)]}
        with patch("now_playing.fetch", side_effect=[TimeoutError(), (data, {})]):
            self.assertEqual(now_playing.lookup("Paradise Main Mix", 110)["title"], "Song")
