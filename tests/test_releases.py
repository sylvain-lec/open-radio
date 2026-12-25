import unittest
from unittest.mock import patch

import releases

ID = "1bc9f853-0bf2-42f9-b844-df9eb278693f"
RECORDING = {"title": "Title (Edit)", "artist-credit": [{"name": "Artist"}],
             "releases": [{"id": ID}]}


def search(*rows):
    return {"count": len(rows), "recordings": rows}


def relations(*urls):
    return {"relations": [{"url": {"resource": url}} for url in urls]}


class TestReleaseLinks(unittest.TestCase):
    def setUp(self):
        releases.cache.clear()
        self.addCleanup(releases.cache.clear)

    def test_exact_release_and_cache(self):
        urls = relations("https://www.discogs.com/release/123-Example",
                         "https://example.bandcamp.com/album/example")
        with patch("releases.fetch", side_effect=[search(RECORDING), urls]) as fetch:
            links = releases.lookup("Artist", "Title (Edit)")
            self.assertEqual(links, {"discogs": "https://www.discogs.com/release/123",
                                     "bandcamp": "https://example.bandcamp.com/album/example"})
            self.assertEqual(releases.lookup(" artist ", "TITLE (EDIT)"), links)
            self.assertEqual(fetch.call_count, 2)

    def test_ambiguous_and_different_edits(self):
        other = dict(RECORDING, releases=[{"id": "8fd2ca34-4161-4de5-b869-d197064a9bc3"}])
        for data in [search(RECORDING, other), search(dict(RECORDING, title="Title")),
                     search(dict(RECORDING, **{"artist-credit": [{"name": "Other"}]})),
                     dict(search(RECORDING), count=51)]:
            with self.subTest(data=data):
                self.assertIsNone(releases.unique_release(data, "artist", "title (edit)"))

    def test_independent_fallbacks(self):
        urls = relations("https://www.discogs.com/release/123", "https://discogs.com/release/456",
                         "https://example.bandcamp.com/track/title", "https://bandcamp.com.example.org/album/x",
                         "https://example.bandcamp.com/", "https://discogs.com/master/42")
        self.assertEqual(releases.release_links(urls), {"bandcamp": "https://example.bandcamp.com/track/title"})

    def test_network_failure_and_unknown_artist(self):
        with patch("releases.fetch", side_effect=TimeoutError()) as fetch:
            self.assertEqual(releases.lookup("Artist", "Title"), {})
            self.assertEqual(releases.lookup("Unknown", "Title"), {})
            self.assertEqual(fetch.call_count, 1)
