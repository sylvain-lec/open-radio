"""Resolve NTS broadcast bookmarks against public episode metadata."""
from datetime import datetime, timezone
import json
import math
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import now_playing

CHANNELS = {"NTS 1": "1", "NTS 2": "2"}
MIXTAPES = {
    "Slow Focus": "slow-focus", "Island Time": "island-time", "The Tube": "the-tube",
    "Poolside": "poolside", "Low Key": "100-percent-hip-hop", "Memory Lane": "memory-lane",
    "4 to the Floor": "4-to-the-floor", "Sheet Music": "sheet-music", "Feelings": "feelings",
    "Expansions": "expansions", "Labyrinth": "labyrinth", "Sweat": "sweat", "Otaku": "otaku",
    "The Pit": "the-pit", "Field Recordings": "field-recordings", "Rap House": "rap-house",
}
STATIONS = set(CHANNELS) | set(MIXTAPES)
TITLE_FEED = "https://firestore.googleapis.com/v1/projects/nts-ios-app/databases/(default)/documents:runQuery"
BASE = "https://www.nts.live"
API = BASE + "/api/v2"
RETRIES = (1800, 7200, 21600, 86400, 259200, 604800)


def episode_path(url):
    """Only allow episode slugs. Never fetch a user-provided host or query."""
    if not isinstance(url, str):
        raise ValueError("Enter an NTS episode link")
    parsed = urlsplit(url)
    path = parsed.path.removeprefix("/api/v2").rstrip("/")
    if (parsed.scheme != "https" or parsed.netloc not in ("www.nts.live", "nts.live")
            or not re.fullmatch(r"/shows/[a-zA-Z0-9_-]+/episodes/[a-zA-Z0-9_-]+", path)):
        raise ValueError("Use an NTS episode link, such as https://www.nts.live/shows/…/episodes/…")
    return path


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def mixtape_record(alias, at):
    """Read the public title feed used by the NTS player, bounded by SAVE time."""
    when = datetime.fromtimestamp(at, timezone.utc).isoformat().replace("+00:00", "Z")
    filters = [
        {"fieldFilter": {"field": {"fieldPath": "mixtape_alias"}, "op": "EQUAL",
                         "value": {"stringValue": alias}}},
        {"fieldFilter": {"field": {"fieldPath": "started_at"}, "op": "LESS_THAN_OR_EQUAL",
                         "value": {"timestampValue": when}}},
    ]
    query = {"structuredQuery": {
        "from": [{"collectionId": "mixtape_titles"}],
        "where": {"compositeFilter": {"op": "AND", "filters": filters}},
        "orderBy": [{"field": {"fieldPath": "started_at"}, "direction": "DESCENDING"}],
        "limit": 1,
    }}
    request = Request(TITLE_FEED, data=json.dumps(query).encode(),
                      headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=4) as response:
        result = json.loads(response.read(65536))
    return result[0].get("document", {}).get("fields", {})


def mixtape(station, at):
    alias = MIXTAPES[station]
    fields = mixtape_record(alias, at)
    if not fields or fields["mixtape_alias"]["stringValue"] != alias:
        return {}
    offset = at - timestamp(fields["started_at"]["timestampValue"])
    if not 0 <= offset <= 12 * 3600:
        return {}
    info = {"program": fields["title"]["stringValue"][:1000], "position": offset}
    show = fields.get("show_alias", {}).get("stringValue")
    episode = fields.get("episode_alias", {}).get("stringValue")
    if show and episode:
        url = BASE + "/shows/" + show + "/episodes/" + episode
        info["source_url"] = BASE + episode_path(url)
    return info


def broadcast(station, at):
    if station in MIXTAPES:
        return mixtape(station, at)
    channel = CHANNELS[station]
    url = f"{API}/radio/schedule/{channel}?past_days=8"
    data, _ = now_playing.fetch(url)
    matches = []
    for day in data["results"]:
        for show in day["broadcasts"]:
            start = timestamp(show["start_timestamp"])
            if start <= at < timestamp(show["end_timestamp"]):
                matches.append((show, at - start))
    if len(matches) != 1:
        return {}
    show, offset = matches[0]
    info = {"program": show["broadcast_title"][:1000], "position": offset}
    for link in show["links"]:
        if link["rel"] == "details":
            info["source_url"] = BASE + episode_path(link["href"])
            break
    return info


def tracklist(url, position=None):
    path = episode_path(url)
    if position is not None and (isinstance(position, bool) or not isinstance(position, (int, float))
                                 or not math.isfinite(position) or position < 0):
        raise ValueError("Invalid episode position")
    data, _ = now_playing.fetch(API + path + "/tracklist")
    rows = []
    matches = []
    for entry in data["results"]:
        offset, duration = entry.get("offset"), entry.get("duration")
        if not isinstance(offset, (float, int)) or not math.isfinite(offset) or offset < 0:
            offset = None
        details = now_playing.track(entry.get("artist"), entry.get("title"))
        if details:
            rows.append({**details, "offset": offset})
        if (position is not None and offset is not None and isinstance(duration, (int, float))
                and math.isfinite(duration) and offset <= position < offset + duration):
            matches.append(details)
    return {"source_url": BASE + path, "position": position, "tracks": rows,
            "match": matches[0] if len(matches) == 1 else {}}


def find_tracks(data):
    """Look up older live bookmarks that predate episode capture."""
    url = data.get("source_url")
    position = data.get("position")
    if not url and data.get("source") in STATIONS:
        created = data.get("created_at")
        if not isinstance(created, str):
            raise ValueError("A bookmark timestamp is required")
        show = broadcast(data["source"], timestamp(created))
        if not show.get("source_url"):
            raise ValueError("NTS has no episode link for this time. Enter an episode link to see its tracklist.")
        url = show["source_url"]
        if position is None:
            position = show["position"]
    return tracklist(url, position)


def resolve(item):
    """Use a pinned episode on subsequent checks, including after a restart."""
    info = {}
    try:
        if item["position"] is not None and "/episodes/" in item["source_url"]:
            info = {"source_url": item["source_url"], "position": item["position"]}
        elif item["source"] in STATIONS:
            info = broadcast(item["source"], timestamp(item["created_at"]))
        if info.get("source_url"):
            result = tracklist(info["source_url"], info["position"])
            info.update(result["match"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        # Keep the episode and position even if the tracklist is still unavailable.
        pass
    return info
