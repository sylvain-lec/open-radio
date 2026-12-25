"""Radio Nova's public current-track feed and dated listening history."""
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

STATIONS = {
    "Radio Nova": "nova", "Santa Nova": "nova-santa", "Nova Classics": "nova-classics",
    "Nova Sono Mondiale": "nova-world", "Nouvo Nova": "nouvo-nova", "Nova Danse": "nova-danse",
    "Nova Reggae": "nova-reggae", "Nova Soul": "nova-soul", "Nova Hip-Hop": "nova-hip-hop",
    "Nova la nuit": "nova-lanuit",
}
BASE = "https://www.nova.fr"
LIVE = BASE + "/api/tracks"
BACKUP = BASE + "/assets/data/now-playing.json"


def recent(station, data, at):
    slug = STATIONS[station]
    play = data.get(slug)
    if not play or play.get("radio") != slug:
        return {}
    start, duration = play["played_at_epoch"], play["duration"]
    if not 0 < duration <= 3600 or not start <= at < start + duration + 900:
        return {}
    return {"artist": play["artist"], "title": play["title"], "start": start, "end": start + duration}


def current(station, data, at):
    play = recent(station, data, at)
    if not play or at >= play["end"]:
        return {}
    return {"artist": play["artist"], "title": play["title"]}


class HistoryParser(HTMLParser):
    """Read only Nova's rendered play rows, ignoring the page's JS templates."""
    def __init__(self):
        super().__init__()
        self.slug = None
        self.plays = []
        self.row = None
        self.field = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        classes = attrs.get("class", "").split()
        if "wwt-page" in classes:
            self.slug = attrs.get("data-radio")
        if "wwt-play-item" in classes:
            self.row = {}
        if self.row is not None:
            for field in ("time", "artist", "title"):
                if "wwt-play-" + field in classes:
                    self.field = field

    def handle_data(self, data):
        if self.field and self.row is not None:
            self.row[self.field] = self.row.get(self.field, "") + data

    def handle_endtag(self, tag):
        if self.field and tag in ("a", "span"):
            self.field = None
            if self.row.keys() >= {"time", "artist", "title"}:
                row = {key: value.strip() for key, value in self.row.items()}
                if all(row.values()) and max(map(len, row.values())) <= 1000:
                    self.plays.append(row)
                self.row = None


def history(station, created_at):
    if station not in STATIONS or not isinstance(created_at, str):
        raise ValueError("A Nova station and bookmark time are required")
    saved = datetime.fromisoformat(created_at)
    if saved.tzinfo is None:
        raise ValueError("A time zone is required")
    local = saved.astimezone(ZoneInfo("Europe/Paris"))
    slug = STATIONS[station]
    params = {"radio": slug, "date": local.date().isoformat(), "time": local.strftime("%H:%M")}
    url = BASE + "/cetait-quoi-ce-titre?" + urlencode(params)
    request = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "text/html"})
    with urlopen(request, timeout=6) as response:
        parser = HistoryParser()
        parser.feed(response.read(1000000).decode())
    if parser.slug != slug:
        raise ValueError("Nova returned a different station")
    return {"url": url, "time": params["time"], "tracks": parser.plays}
