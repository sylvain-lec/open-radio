"""Resolve a unique release using MusicBrainz recording and URL relationships."""
import json
import re
import threading
import time
import unicodedata
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import UUID

BASE = "https://musicbrainz.org/ws/2/"
lock = threading.Lock()
last_request = 0
cache = {}


def fetch(path, params):
    global last_request
    delay = 1.1 - (time.monotonic() - last_request)
    if delay > 0:
        time.sleep(delay)
    last_request = time.monotonic()
    url = BASE + path + "?" + urlencode({**params, "fmt": "json"})
    request = Request(url, headers={"User-Agent": "OpenRadio/0.2 (personal music library)"})
    with urlopen(request, timeout=5) as response:
        return json.loads(response.read(1500000))


def normalized(value):
    return " ".join(unicodedata.normalize("NFC", value).casefold().split())


def phrase(value):
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def unique_release(data, artist, title):
    recordings = data["recordings"]
    if data["count"] > len(recordings):
        return None
    ids = set()
    for recording in recordings:
        if normalized(recording["title"]) != title:
            continue
        credit = "".join(c["name"] + c.get("joinphrase", "") for c in recording["artist-credit"])
        if normalized(credit) != artist:
            continue
        releases = recording.get("releases", [])
        if not releases:
            return None
        ids.update(release["id"] for release in releases)
    return str(UUID(ids.pop())) if len(ids) == 1 else None


def release_links(data):
    candidates = {"discogs": set(), "bandcamp": set()}
    for relation in data.get("relations", []):
        url = urlsplit(relation.get("url", {}).get("resource", ""))
        if url.scheme not in ("http", "https"):
            continue
        if url.netloc in ("discogs.com", "www.discogs.com"):
            match = re.fullmatch(r"/release/(\d+)(?:-[^/]+)?/?", url.path)
            if match:
                candidates["discogs"].add("https://www.discogs.com/release/" + match[1])
        elif (re.fullmatch(r"[a-z0-9-]+\.bandcamp\.com", url.netloc)
              and re.fullmatch(r"/(?:album|track)/[a-zA-Z0-9_-]+/?", url.path)):
            candidates["bandcamp"].add("https://" + url.netloc + url.path.rstrip("/"))
    return {name: links.pop() for name, links in candidates.items() if len(links) == 1}


def lookup(artist, title):
    key = normalized(artist), normalized(title)
    if not all(key) or key[0] in ("unknown", "unknown artist", "various artists"):
        return {}
    with lock:
        cached = cache.get(key)
        if cached and cached[0] > time.monotonic():
            return cached[1]
        try:
            query = "artist:" + phrase(artist) + " AND recording:" + phrase(title)
            data = fetch("recording", {"query": query, "limit": 50})
            release = unique_release(data, *key)
            links = release_links(fetch("release/" + release, {"inc": "url-rels"})) if release else {}
            ttl = 86400
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            links, ttl = {}, 300
        if len(cache) >= 500:
            cache.pop(next(iter(cache)))
        cache[key] = (time.monotonic() + ttl, links)
        return links
