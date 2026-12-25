"""Public broadcaster metadata only. Never open audio streams."""
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
import json
import threading
import time
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

import nova
import paradise

FIP = {"FIP": 7, "FIP Jazz": 65, "FIP Groove": 66, "FIP World": 69, "FIP Electro": 74}
RADIOCULT = {"Worldwide FM": "worldwide-fm", "Noods (Bristol)": "noods-radio",
             "Dublin Digital Radio": "dublin-digital-radio", "n10.as (Montreal)": "n10as"}
FEEDS = {
    **{name: paradise.feed(channel) for name, channel in paradise.STATIONS.items()},
    **dict.fromkeys(nova.STATIONS, nova.LIVE),
    **{name: f"https://api.radiofrance.fr/livemeta/pull/{number}" for name, number in FIP.items()},
    **{name: f"https://api.radiocult.fm/api/station/{slug}/schedule/live"
       for name, slug in RADIOCULT.items()},
    "Radio Meuh": "https://www.radiomeuh.com/storage/curtrack.json",
    "KEXP (Seattle)": "https://api.kexp.org/v2/plays/?limit=1",
    "NTS 1": "https://www.nts.live/api/v2/live",
    "NTS 2": "https://www.nts.live/api/v2/live",
}
RETRYABLE = set(FIP) | {"Radio Meuh"} | set(nova.STATIONS) | set(paradise.STATIONS)
cache = {}
lock = threading.Lock()


def fetch(url):
    request = Request(url, headers={"Accept": "application/json", "User-Agent": "OpenRadio/0.2"})
    with urlopen(request, timeout=4) as response:
        if "json" not in response.headers.get_content_type():
            raise ValueError("Expected JSON metadata")
        body = response.read(1500001)
        if len(body) > 1500000:
            raise ValueError("Metadata too large")
        return json.loads(body), response.headers


def track(artist, title):
    if not all(isinstance(value, str) and value.strip() and len(value) <= 1000
               for value in (artist, title)):
        return {}
    return {"artist": artist.strip(), "title": title.strip()}


def program(title, start, end, at):
    start = datetime.fromisoformat(start.replace("Z", "+00:00"))
    end = datetime.fromisoformat(end.replace("Z", "+00:00"))
    if start.timestamp() <= at < end.timestamp() and isinstance(title, str) and title.strip():
        return {"program": title.strip()[:1000]}
    return {}


def parse(station, data, headers, at):
    """Match the original save time, using half-open broadcast intervals."""
    if station in paradise.STATIONS:
        play = paradise.current(station, data, at)
        return track(play.get("artist"), play.get("title"))
    if station in nova.STATIONS:
        play = nova.current(station, data, at)
        return track(play.get("artist"), play.get("title"))
    if station in FIP:
        if data["stationId"] != FIP[station]:
            return {}
        songs = [s for s in data["steps"].values()
                 if s.get("embedType") == "song" and s["start"] <= at < s["end"]]
        if len(songs) != 1:
            return {}
        song = songs[0]
        artists = song.get("highlightedArtists") or []
        return track(", ".join(artists) or song.get("performers"), song.get("title"))
    if station == "Radio Meuh":
        song = data[0]
        # The feed gives local start time and seconds remaining at publication.
        published = parsedate_to_datetime(headers["Last-Modified"])
        local = published.astimezone(ZoneInfo("Europe/Paris"))
        clock = datetime.strptime(song["time"], "%H:%M:%S").time()
        start = datetime.combine(local.date(), clock, local.tzinfo)
        if start > local:
            start -= timedelta(days=1)
        remaining = int(song["expire"])
        if 0 < remaining <= 3600 and start.timestamp() <= at < published.timestamp() + remaining:
            return track(song["artist"], song["titre"])
    if station == "KEXP (Seattle)":
        play = data["results"][0]
        start = datetime.fromisoformat(play["airdate"]).timestamp()
        # A latest-play snapshot has no end timestamp. Never backfill it later.
        if play["play_type"] == "trackplay" and 0 <= at - start <= 300:
            return track(play["artist"], play["song"])
    if station in RADIOCULT:
        result = data["result"]
        if result["status"] == "schedule":
            show = result["content"]
            return program(show["title"], show["start"], show["end"], at)
    if station in ("NTS 1", "NTS 2"):
        for channel in data["results"]:
            if channel["channel_name"] == station[-1]:
                show = channel["now"]
                return program(show["broadcast_title"], show["start_timestamp"], show["end_timestamp"], at)
    return {}


def read_feed(url, fresh):
    with lock:
        cached = cache.get(url)
    if not fresh and cached and time.monotonic() - cached[0] < 12:
        return cached[1:]
    data, headers = fetch(url)
    with lock:
        cache[url] = (time.monotonic(), data, headers)
    return data, headers


def lookup(station, at=None, fresh=False, display=False):
    url = FEEDS.get(station)
    if not url:
        return {}
    if at is None:
        at = time.time()
    # Nova's own player uses the static snapshot when its live endpoint fails.
    # Both feeds must cover the original timestamp, even on a delayed SAVE.
    sources = (url,)
    if station in nova.STATIONS:
        sources += (nova.BACKUP,)
    elif station in paradise.STATIONS:
        sources += (paradise.feed(paradise.STATIONS[station], backup=True),)
    last_play = {}
    for source in sources:
        try:
            data, headers = read_feed(source, fresh)
            details = parse(station, data, headers, at)
            if details:
                return details
            if display and station in nova.STATIONS:
                play = nova.recent(station, data, at)
                if play and play["start"] > last_play.get("start", 0):
                    last_play = play
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError):
            continue
    if display and station in nova.STATIONS:
        # A temporary outage must not erase a recent, timestamped play.
        with lock:
            cached = [cache[source][1] for source in sources if source in cache]
        for data in cached:
            try:
                play = nova.recent(station, data, at)
                if play and play["start"] > last_play.get("start", 0):
                    last_play = play
            except (TypeError, KeyError, AttributeError):
                continue
        if last_play:
            details = track(last_play["artist"], last_play["title"])
            if details and last_play["end"] <= at:
                details["lastPlayed"] = last_play["start"]
            return details
    return {}
