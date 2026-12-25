import tempfile
import unittest
from pathlib import Path
import server

class TestDiscoveries(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=server.DB
        server.DB=Path(self.temp.name)/"data"/"test.sqlite3"
    def tearDown(self):
        server.DB=self.old
        self.temp.cleanup()
    def test_bookmark(self):
        item=server.save_discovery({"source":"NTS 1","context":"DJ set"})
        self.assertEqual(item["title"],"")
        with server.connect() as c:
            self.assertEqual(c.execute("SELECT source FROM discoveries").fetchone()[0],"NTS 1")
    def test_track_position(self):
        item=server.save_discovery({"source":"Local audio","artist":"Example","title":"Test","position":42.5})
        self.assertEqual(item["position"],42.5)
    def test_no_source(self):
        with self.assertRaises(ValueError): server.save_discovery({})
