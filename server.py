"""Portable, local-only-by-default Open Radio development server."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import math
from pathlib import Path
import sqlite3
import threading
import time
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

import now_playing
import nova
import paradise
import nts
import releases

ROOT = Path(__file__).resolve().parent
DB = ROOT / "data" / "discoveries.sqlite3"
FIELDS = ("source", "artist", "title", "context", "source_url", "position")
DEFAULT_RADIO = {"station": "Radio Meuh", "favorites": ["Radio Meuh", "Worldwide FM", "Dublab", "Kiosk Radio"],
                 "lastFavorite": "Worldwide FM"}


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB, timeout=10)
    conn.row_factory = sqlite3.Row
    with conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS discoveries (
            id TEXT PRIMARY KEY, source TEXT NOT NULL, artist TEXT NOT NULL,
            title TEXT NOT NULL, context TEXT NOT NULL, position REAL,
            created_at TEXT NOT NULL, source_url TEXT NOT NULL DEFAULT '')""")
        if "source_url" not in {r["name"] for r in conn.execute("PRAGMA table_info(discoveries)")}:
            conn.execute("ALTER TABLE discoveries ADD COLUMN source_url TEXT NOT NULL DEFAULT ''")
        conn.execute("""CREATE TABLE IF NOT EXISTS radio_preferences (
            id INTEGER PRIMARY KEY CHECK (id = 1), station TEXT NOT NULL,
            favorites TEXT NOT NULL, last_favorite TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS pending_tracks (
            discovery_id TEXT PRIMARY KEY, due REAL NOT NULL, attempt INTEGER NOT NULL)""")
    return conn


def radio_state(conn):
    row = conn.execute("SELECT * FROM radio_preferences WHERE id = 1").fetchone()
    if row is None:
        return {**DEFAULT_RADIO, "favorites": DEFAULT_RADIO["favorites"].copy(), "initialized": False}
    return {"station": row["station"], "favorites": json.loads(row["favorites"]),
            "lastFavorite": row["last_favorite"], "initialized": True}


def station_name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100 or not value.isprintable():
        raise ValueError("Invalid station name")
    return value.strip()


def update_radio(payload):
    if not isinstance(payload, dict):
        raise ValueError("Expected radio preferences")
    with closing(connect()) as conn, conn:
        # Serialize the read and write so simultaneous edits merge.
        conn.execute("BEGIN IMMEDIATE")
        state = radio_state(conn)
        if set(payload) == {"station", "favorites", "lastFavorite"}:
            # One-time import from an existing browser.
            if state["initialized"]:
                return state
            names = payload["favorites"]
            if not isinstance(names, list) or len(names) > 500:
                raise ValueError("Invalid favorites")
            favorites = list(dict.fromkeys(station_name(name) for name in names))
            last = payload["lastFavorite"]
            if last not in favorites and last != "":
                raise ValueError("Invalid last favorite")
            state.update(station=station_name(payload["station"]), favorites=favorites,
                         lastFavorite=last or next(iter(favorites), ""))
        elif set(payload) == {"station"}:
            state["station"] = station_name(payload["station"])
            if state["station"] in state["favorites"]:
                state["lastFavorite"] = state["station"]
        elif set(payload) == {"favorite", "enabled"} and isinstance(payload["enabled"], bool):
            name = station_name(payload["favorite"])
            favorites = state["favorites"]
            if payload["enabled"] and name not in favorites:
                if len(favorites) >= 500:
                    raise ValueError("Too many favorites")
                favorites.append(name)
                state["lastFavorite"] = name
            elif not payload["enabled"] and name in favorites:
                favorites.remove(name)
                if name == state["lastFavorite"]:
                    state["lastFavorite"] = next(iter(favorites), "")
        else:
            raise ValueError("Invalid radio update")
        conn.execute("""INSERT INTO radio_preferences VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET station=excluded.station,
            favorites=excluded.favorites, last_favorite=excluded.last_favorite""",
            (state["station"], json.dumps(state["favorites"]), state["lastFavorite"]))
        state["initialized"] = True
        return state


def validate(payload):
    if not isinstance(payload, dict):
        raise ValueError("An object is required")
    fields = {}
    for key in FIELDS[:-1]:
        value = payload.get(key, "")
        if not isinstance(value, str):
            raise ValueError(f"{key} must be text")
        value = value.strip()
        if len(value) > (2048 if key == "source_url" else 1000):
            raise ValueError(f"{key} is too long")
        fields[key] = value
    if not fields["source"]:
        raise ValueError("A source is required")
    if fields["source_url"]:
        url = urlsplit(fields["source_url"])
        if url.scheme not in ("https", "http") or not url.hostname or url.username or url.password:
            raise ValueError("Link must be an HTTP(S) URL without credentials")
    position = payload.get("position")
    if position is not None:
        if isinstance(position, bool) or not isinstance(position, (int, float)):
            raise ValueError("Position must be a number")
        if not math.isfinite(position) or not 0 <= position <= 10000000:
            raise ValueError("Invalid position")
    return dict(fields, position=position)


def make_item(payload):
    return dict(id=str(uuid4()), **validate(payload),
                created_at=datetime.now(timezone.utc).isoformat())


def insert(conn, item, ignore=False):
    verb = "INSERT OR IGNORE" if ignore else "INSERT"
    return conn.execute(f"""{verb} INTO discoveries
        (id,source,artist,title,context,position,created_at,source_url)
        VALUES (:id,:source,:artist,:title,:context,:position,:created_at,:source_url)""", item).rowcount


def apply_episode(item, info):
    if info.get("source_url"):
        item["source_url"] = info["source_url"]
    if info.get("position") is not None:
        item["position"] = info["position"]
    if not item["context"] and info.get("program"):
        item["context"] = info["program"]
    if info.get("title"):
        item.update(artist=info["artist"], title=info["title"])


def save_discovery(payload):
    item = make_item(payload)
    live = payload.get("live") is True and not item["artist"] and not item["title"]
    station = item["source"]
    at = datetime.fromisoformat(item["created_at"]).timestamp()
    if live and station in nts.STATIONS:
        apply_episode(item, nts.resolve(item))
    elif live:
        details = now_playing.lookup(station, at)
        if details.get("title"):
            item.update(details)
        elif details.get("program") and not item["context"]:
            item["context"] = details["program"]
    with closing(connect()) as conn, conn:
        insert(conn, item)
        if live and not item["title"] and station in now_playing.RETRYABLE | nts.STATIONS:
            delay = nts.RETRIES[0] if station in nts.STATIONS else 10
            conn.execute("INSERT INTO pending_tracks VALUES (?, ?, 0)", (item["id"], at + delay))
            item["pending"] = True
    return item


def retry_tracks(now):
    with closing(connect()) as conn:
        rows = conn.execute("""SELECT p.*, d.* FROM pending_tracks p
            JOIN discoveries d ON d.id=p.discovery_id WHERE p.due <= ?""", (now,)).fetchall()
        for row in rows:
            at = datetime.fromisoformat(row["created_at"]).timestamp()
            is_nts = row["source"] in nts.STATIONS
            if is_nts:
                details = nts.resolve(row) if now - at <= nts.RETRIES[-1] + 3600 else {}
            else:
                details = now_playing.lookup(row["source"], at, fresh=True) if now - at <= 120 else {}
            with conn:
                # An edit or deletion during the network request cancels the lookup.
                removed = conn.execute("DELETE FROM pending_tracks WHERE discovery_id=? AND attempt=?",
                                       (row["discovery_id"], row["attempt"])).rowcount
                if not removed:
                    continue
                if is_nts:
                    item = dict(row)
                    apply_episode(item, details)
                    conn.execute("""UPDATE discoveries SET artist=:artist, title=:title,
                        context=:context, source_url=:source_url, position=:position
                        WHERE id=:id AND artist='' AND title=''""", item)
                    remaining = [delay for delay in nts.RETRIES if at + delay > now]
                    if not item["title"] and remaining:
                        conn.execute("INSERT INTO pending_tracks VALUES (?, ?, ?)",
                                     (row["id"], at + remaining[0], row["attempt"] + 1))
                elif details.get("title"):
                    conn.execute("""UPDATE discoveries SET artist=?, title=?
                        WHERE id=? AND artist='' AND title=''""",
                        (details["artist"], details["title"], row["discovery_id"]))
                elif row["attempt"] < 3 and now - at < 120:
                    delay = (20, 30, 60)[row["attempt"]]
                    conn.execute("INSERT INTO pending_tracks VALUES (?, ?, ?)",
                                 (row["discovery_id"], min(at + 120, now + delay), row["attempt"] + 1))


def run_retries(stop):
    while not stop.wait(2):
        retry_tracks(time.time())


def import_discoveries(payload):
    if not isinstance(payload, list) or len(payload) > 5000:
        raise ValueError("Import requires an array of up to 5,000 discoveries")
    items = []
    for row in payload:
        item = make_item(row)
        try:
            item["id"] = str(UUID(row["id"]))
            date = datetime.fromisoformat(row["created_at"])
            if date.tzinfo is None:
                raise ValueError()
            item["created_at"] = date.astimezone(timezone.utc).isoformat()
        except (KeyError, ValueError, TypeError, AttributeError):
            raise ValueError("Each imported discovery needs a valid ID and timestamp")
        items.append(item)
    with closing(connect()) as conn, conn:
        added = sum(insert(conn, item, ignore=True) for item in items)
    return {"added": added, "skipped": len(items) - added}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "web"), **kwargs)

    def end_headers(self):
        if urlsplit(self.path).path in ("/", "/index.html", "/app.js", "/station-adapter.js", "/style.css"):
            self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        super().end_headers()

    def respond(self, value, status=200):
        body = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self, limit=16384):
        if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
            raise ValueError("JSON required")
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= limit:
            raise ValueError("Invalid body size")
        return json.loads(self.rfile.read(size))

    def item_id(self):
        prefix = "/api/discoveries/"
        path = urlsplit(self.path).path
        if not path.startswith(prefix):
            return None
        try:
            return str(UUID(path[len(prefix):]))
        except ValueError:
            return None

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/discoveries":
            with closing(connect()) as c:
                rows = [dict(r) for r in c.execute("SELECT * FROM discoveries ORDER BY created_at DESC, id DESC")]
                pending = {r[0] for r in c.execute("SELECT discovery_id FROM pending_tracks")}
                for row in rows:
                    if row["id"] in pending:
                        row["pending"] = True
                    if row["source"] in nts.STATIONS and not row["artist"] and not row["title"]:
                        row["nts"] = True
                    if row["source"] in nova.STATIONS:
                        row["nova"] = True
                    if row["source"] in paradise.STATIONS:
                        row["paradise"] = True
            self.respond(rows)
        elif path == "/api/now-playing":
            station = parse_qs(urlsplit(self.path).query).get("station", [""])[0]
            self.respond(now_playing.lookup(station, display=True))
        elif path == "/api/radio":
            with closing(connect()) as c:
                self.respond(radio_state(c))
        elif path == "/api/health":
            self.respond({"status": "ok", "version": "0.2"})
        elif path.startswith("/api/"):
            self.respond({"error": "Not found"}, 404)
        else:
            super().do_GET()

    def do_POST(self):
        try:
            if self.path == "/api/paradise/tracklist":
                data = self.read_json()
                if not isinstance(data, dict) or data.get("source") not in paradise.STATIONS:
                    raise ValueError("A Paradise station is required")
                station = data["source"]
                try:
                    try:
                        feed, _ = now_playing.read_feed(now_playing.FEEDS[station], False)
                    except (OSError, ValueError):
                        backup = paradise.feed(paradise.STATIONS[station], backup=True)
                        feed, _ = now_playing.read_feed(backup, False)
                    self.respond(paradise.history(station, data.get("created_at"), feed))
                except (OSError, KeyError, AttributeError):
                    self.respond({"error": "Paradise tracklist unavailable. Try again later."}, 502)
                return
            if self.path == "/api/nova/tracklist":
                data = self.read_json()
                if not isinstance(data, dict):
                    raise ValueError("A Nova station and bookmark time are required")
                try:
                    self.respond(nova.history(data.get("source"), data.get("created_at")))
                except OSError:
                    self.respond({"error": "Nova tracklist unavailable. Try again later."}, 502)
                return
            if self.path == "/api/release-links":
                data = self.read_json()
                if not isinstance(data, dict) or not all(
                        isinstance(data.get(key), str) and 0 < len(data[key]) <= 1000
                        for key in ("artist", "title")):
                    raise ValueError("An artist and track title are required")
                return self.respond(releases.lookup(data["artist"], data["title"]))
            if self.path == "/api/discoveries":
                self.respond(save_discovery(self.read_json()), 201)
            elif self.path == "/api/nts/tracklist":
                data = self.read_json()
                if not isinstance(data, dict):
                    raise ValueError("Expected an episode link")
                try:
                    self.respond(nts.find_tracks(data))
                except (OSError, KeyError, AttributeError):
                    self.respond({"error": "NTS tracklist unavailable. Try again later."}, 502)
            elif self.path == "/api/discoveries/import":
                self.respond(import_discoveries(self.read_json(16 * 1024 * 1024)))
            else:
                self.respond({"error": "Not found"}, 404)
        except (ValueError, TypeError, OverflowError) as e:
            self.respond({"error": str(e)}, 400)

    def do_PATCH(self):
        try:
            if self.path == "/api/radio":
                return self.respond(update_radio(self.read_json()))
            item_id = self.item_id()
            if not item_id:
                return self.respond({"error": "Not found"}, 404)
            changes = self.read_json()
            if not isinstance(changes, dict) or set(changes) - set(FIELDS):
                raise ValueError("Invalid discovery fields")
            with closing(connect()) as c, c:
                row = c.execute("SELECT * FROM discoveries WHERE id = ?", (item_id,)).fetchone()
                if row is None:
                    return self.respond({"error": "Not found"}, 404)
                values = dict(row)
                values.update(validate({**values, **changes}))
                c.execute("DELETE FROM pending_tracks WHERE discovery_id=?", (item_id,))
                c.execute("""UPDATE discoveries SET source=:source, artist=:artist,
                    title=:title, context=:context, position=:position,
                    source_url=:source_url WHERE id=:id""", values)
            self.respond(values)
        except (ValueError, TypeError, OverflowError) as e:
            self.respond({"error": str(e)}, 400)

    def do_DELETE(self):
        item_id = self.item_id()
        if not item_id:
            return self.respond({"error": "Not found"}, 404)
        with closing(connect()) as c, c:
            c.execute("DELETE FROM pending_tracks WHERE discovery_id=?", (item_id,))
            deleted = c.execute("DELETE FROM discoveries WHERE id = ?", (item_id,)).rowcount
        self.respond({"ok": True} if deleted else {"error": "Not found"}, 200 if deleted else 404)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    global DB
    DB = args.data_dir / "discoveries.sqlite3"
    connect().close()
    with ThreadingHTTPServer((args.host, args.port), Handler) as httpd:
        print(f"Open Radio — http://{args.host}:{httpd.server_port}", flush=True)
        stop = threading.Event()
        worker = threading.Thread(target=run_retries, args=(stop,), daemon=True)
        worker.start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()


if __name__ == "__main__":
    main()
