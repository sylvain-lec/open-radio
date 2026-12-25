"""Radio Paradise public channel history and timed track matching."""
from datetime import datetime, timezone
from urllib.parse import urlencode

STATIONS = {
    "Paradise Main Mix": 0, "Paradise Mellow Mix": 1, "Paradise Rock Mix": 2,
    "Paradise The Globe": 3, "Paradise Beyond": 5, "Paradise Velvet": 9,
    "Paradise Parasoul": 13, "Paradise Sanctuary": 11, "Paradise Serenity": 42,
    "Paradise KFAT": 945, "Paradise Radio 2050": 2050,
}
BASE = "https://api.radioparadise.com/api/nowplaying_list_v2022"


def feed(channel, backup=False):
    params = {"chan": channel, "list_num": 20}
    if not backup:
        params["mode"] = "wip-channel"
    return BASE + "?" + urlencode(params)


def plays(station, data):
    channel = STATIONS[station]
    if int(data["chan"]) != channel:
        return []
    rows = []
    for song in data["song"]:
        if int(song["chan"]) != channel:
            continue
        start = int(song["play_time"]) / 1000
        duration = int(song["duration"]) / 1000
        artist, title = song.get("artist"), song.get("title")
        if not all(isinstance(value, str) and value.strip() for value in (artist, title)):
            continue
        if not 0 < duration <= 3600 or start <= 0:
            continue
        rows.append((start, start + duration, {"artist": artist.strip(), "title": title.strip()}))
    return sorted(rows, key=lambda row: row[0], reverse=True)


def current(station, data, at):
    # A newer published start supersedes the older duration during crossfades.
    for start, end, details in plays(station, data):
        if start <= at:
            return details if at < end else {}
    return {}


def history(station, created_at, data):
    if station not in STATIONS or not isinstance(created_at, str):
        raise ValueError("A Paradise station and bookmark time are required")
    saved = datetime.fromisoformat(created_at)
    if saved.tzinfo is None:
        raise ValueError("A time zone is required")
    at = saved.timestamp()
    rows = plays(station, data)
    tracks = [{**details, "time": datetime.fromtimestamp(start, timezone.utc).isoformat()}
              for start, _, details in rows if start <= at]
    if rows and at - rows[0][0] > 86400:
        tracks = []
    return {"tracks": tracks, "time": saved.isoformat()}
