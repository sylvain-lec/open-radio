import json
import sqlite3
import tempfile
import threading
import unittest
from unittest.mock import patch
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import server


class TestAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.old_db = server.DB
        server.DB = Path(cls.temp.name) / "radio.sqlite3"
        server.connect().close()
        cls.http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.thread = threading.Thread(target=cls.http.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = f"http://127.0.0.1:{cls.http.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.thread.join()
        server.DB = cls.old_db
        cls.temp.cleanup()

    def setUp(self):
        with server.connect() as c:
            c.execute("DELETE FROM discoveries")
            c.execute("DELETE FROM radio_preferences")
            c.execute("DELETE FROM pending_tracks")

    def request(self, path, method="GET", body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(self.url+path, data=data, method=method,
                      headers={"Content-Type": "application/json"})
        try:
            with urlopen(req, timeout=5) as r:
                return r.status, json.load(r)
        except HTTPError as e:
            return e.code, json.load(e)

    def test_shared_radio_preferences(self):
        route = "/api/radio"
        self.assertFalse(self.request(route)[1]["initialized"])
        initial = {"station": "NTS 1", "favorites": ["NTS 1", "FIP"], "lastFavorite": "FIP"}
        self.assertEqual(self.request(route, "PATCH", initial)[0], 200)
        self.request(route, "PATCH", {"station": "NTS 1"})
        self.request(route, "PATCH", {"favorite": "NTS 1", "enabled": False})
        self.request(route, "PATCH", {"favorite": "Radio Nova", "enabled": True})
        expected = {"station": "NTS 1", "favorites": ["FIP", "Radio Nova"],
                    "lastFavorite": "Radio Nova", "initialized": True}
        self.assertEqual(self.request(route)[1], expected)
        self.assertEqual(self.request(route, "PATCH", initial)[1], expected)
        self.assertEqual(self.request(route, "PATCH", {"favorite": "Radio Nova", "enabled": True})[1], expected)
        self.assertEqual(self.request("/api/discoveries")[1], [])

    def test_radio_validates_updates_and_preserves_empty_favorites(self):
        route = "/api/radio"
        empty = {"station": "FIP", "favorites": [], "lastFavorite": ""}
        self.assertEqual(self.request(route, "PATCH", empty)[0], 200)
        for body in [{"station": ""}, {"station": 2}, {"favorite": "NTS 1", "enabled": 1},
                     {"favorites": ["FIP"]}, {"station": "FIP", "volume": 50}]:
            with self.subTest(body=body):
                self.assertEqual(self.request(route, "PATCH", body)[0], 400)
        self.assertEqual(self.request(route)[1], dict(empty, initialized=True))

    def test_concurrent_radio_updates(self):
        from concurrent.futures import ThreadPoolExecutor
        route = "/api/radio"
        changes = [{"station": "FIP"}, {"favorite": "NTS 1", "enabled": True},
                   {"favorite": "Radio Nova", "enabled": True}]
        with ThreadPoolExecutor(max_workers=3) as pool:
            results = list(pool.map(lambda change: self.request(route, "PATCH", change), changes))
        self.assertEqual([status for status, _ in results], [200, 200, 200])
        state = self.request(route)[1]
        self.assertEqual(state["station"], "FIP")
        self.assertIn("NTS 1", state["favorites"])
        self.assertIn("Radio Nova", state["favorites"])

    def test_live_save_and_edit_cancel_retry(self):
        with patch("now_playing.lookup", return_value={"artist": "A", "title": "T"}):
            _, matched = self.request("/api/discoveries", "POST", {"source": "FIP", "live": True})
            self.assertEqual((matched["artist"], matched["title"]), ("A", "T"))
        with patch("now_playing.lookup", return_value={}):
            _, pending = self.request("/api/discoveries", "POST", {"source": "FIP", "live": True})
        self.assertTrue(pending["pending"])
        route = "/api/discoveries/" + pending["id"]
        at = datetime.fromisoformat(pending["created_at"]).timestamp()

        def late_match(*args, **kwargs):
            self.request(route, "PATCH", {"title": "My title"})
            return {"artist": "A", "title": "T"}

        with patch("now_playing.lookup", side_effect=late_match):
            server.retry_tracks(at + 10)
        saved = self.request("/api/discoveries")[1][0]
        self.assertEqual(saved["title"], "My title")
        self.assertNotIn("pending", saved)

    def test_round_trip(self):
        status, item = self.request("/api/discoveries", "POST", {
            "source": "FIP", "source_url": "https://example.com/mix",
            "context": "42:10", "position": 42.5})
        self.assertEqual(status, 201)
        route = "/api/discoveries/"+item["id"]
        status, updated = self.request(route, "PATCH", {"artist": "Example", "title": "Test"})
        self.assertEqual(status, 200)
        self.assertEqual(updated["title"], "Test")
        self.assertEqual(updated["created_at"], item["created_at"])
        self.assertEqual(updated["position"], 42.5)
        self.assertEqual(updated["source_url"], item["source_url"])
        self.assertEqual(self.request("/api/discoveries")[1], [updated])
        self.assertEqual(self.request(route, "DELETE")[0], 200)
        self.assertEqual(self.request(route, "DELETE")[0], 404)

    def test_bad_payloads(self):
        for body in [[], {"source": ""}, {"source": 2}, {"source": "A", "position": True},
                     {"source": "A", "position": -1}, {"source": "A", "position": float("nan")},
                     {"source": "A", "source_url": "javascript:alert(1)"}]:
            with self.subTest(body=body):
                self.assertEqual(self.request("/api/discoveries", "POST", body)[0], 400)
        self.assertEqual(self.request("/api/discoveries")[1], [])

    def test_import_atomic_and_deduplicated(self):
        _, item = self.request("/api/discoveries", "POST", {"source": "NTS"})
        self.request("/api/discoveries/"+item["id"], "DELETE")
        old_format = dict(item)
        old_format.pop("source_url")
        self.assertEqual(self.request("/api/discoveries/import", "POST", [old_format, {}])[0], 400)
        self.assertEqual(self.request("/api/discoveries")[1], [])
        self.assertEqual(self.request("/api/discoveries/import", "POST", [old_format])[1], {"added": 1, "skipped": 0})
        self.assertEqual(self.request("/api/discoveries/import", "POST", [item])[1], {"added": 0, "skipped": 1})
        self.assertEqual(self.request("/api/discoveries")[1], [item])

    def test_unknown_routes_health_and_static(self):
        self.assertEqual(self.request("/api/unknown")[0], 404)
        self.assertEqual(self.request("/api/health")[1]["version"], "0.2")
        with urlopen(self.url, timeout=5) as r:
            self.assertIn(b"Open Radio", r.read())


class TestMigration(unittest.TestCase):
    def test_v01_database_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            old_db = server.DB
            server.DB = Path(temp) / "old.sqlite3"
            try:
                with sqlite3.connect(server.DB) as c:
                    c.execute("""CREATE TABLE discoveries (id TEXT PRIMARY KEY, source TEXT NOT NULL,
                    artist TEXT NOT NULL, title TEXT NOT NULL, context TEXT NOT NULL, position REAL,
                    created_at TEXT NOT NULL)""")
                    c.execute("INSERT INTO discoveries VALUES ('old','NTS','','','note',NULL,'2026-12-24T00:00:00+00:00')")
                with server.connect() as c:
                    row = dict(c.execute("SELECT * FROM discoveries").fetchone())
                    self.assertEqual(row["id"], "old")
                    self.assertEqual(row["context"], "note")
                    self.assertEqual(row["source_url"], "")
                with server.connect() as c:
                    self.assertEqual(c.execute("SELECT COUNT(*) FROM discoveries").fetchone()[0], 1)
            finally:
                server.DB = old_db
