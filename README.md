# Open Radio

![Open Radio in the 10-key layout with Radio Meuh selected](open-radio.png)

A local, dependency-free radio companion and music discovery notebook. Built with
Python, SQLite and a responsive browser interface. No NAS, Raspberry Pi, Docker,
Homebrew packages or Python virtual environment are needed for this version.

## Station playback

All 82 stations use the URLs in `web/station-adapter.js`. Selecting a station
starts playback in the browser. Reloading restores the selection without
autoplay. Press a station preset or confirm a station with Browse to play.

LYL Radio uses an HLS
playlist and requires a browser with native HLS playback, such as Safari.

The display shows the station, artist and track when available.
See [Station setup](STATION-SETUP.md).

## Download for Mac

On macOS 13 or later, download the ZIP from [GitHub Releases](https://github.com/sylvain-lec/open-radio/releases/latest).
Choose **arm64** for Apple silicon or **x86_64** for Intel. Double-click the ZIP,
drag **Open Radio.app** to Applications and open it. The app includes Python
and stores its library in `~/Library/Application Support/Open Radio`.
The builds use ad hoc signatures without Apple notarization. Gatekeeper may block opening them.
If macOS blocks Open Radio, see [Apple’s guide to opening an app from an unidentified developer](https://support.apple.com/en-us/102445).

## Run from the source folder

Open **Open Radio.app** in your Applications folder. Drag it to the app
side of the Dock for quick access. It starts the local server on port 8000
and opens a separate window. Closing the window quits the app and stops
its server. The app uses this project folder and its SQLite database.
Keep the folder in place. If you move it or change the Python installation,
rebuild with `bash mac/build.sh` and copy `mac/build/Open Radio.app` to
your Applications folder.

For browser use, open Terminal in the project folder and run:

```sh
python3 server.py
```

Open http://127.0.0.1:8000 in Safari. Press Control-C in Terminal to stop.

If port 8000 is occupied, run `python3 server.py --port 8001` instead and open
http://127.0.0.1:8001.

## Everyday use

- Press **Open Radio** to switch between 10 and 8 keys. The **i** button opens the control guide. Both layouts
  list FIP, LYL, MEUH, NOVA, NTS, RP and WFMU before FAVS. The
  10-key layout adds SHUFFLE and SAVE. In the 8-key layout, hold the volume
  knob for 600 ms to save instead. A short press still toggles mute.
- Press NTS, NOVA, FIP, LYL, RP or WFMU to tune in. Repeat a press to cycle
  through that group's stations. Hold any of these six presets for 600 ms
  to tune its first channel, even when another group is active.
- NTS cycles through NTS 1, NTS 2 and the 16 Infinite Mixtapes. Hold NTS to return to NTS 1.
- [WFMU](https://wfmu.org/) cycles through Freeform, Rock'n'Soul Radio, Give the Drummer Radio and Sheena's Jungle Room.
- LYL starts with Lyon and cycles through 14 [Atmospheres](https://lyl.live/atmospheres?view=all).
- NOVA cycles through [Radio Nova's 10 stations](https://www.nova.fr/radios).
  RP cycles through [Radio Paradise's 11 channels](https://radioparadise.com/listen/stream-links).
  Paradise uses FLAC where available and supported, with AAC for other browsers
  and Sanctuary. Each channel appears once regardless of audio format.
- Press FAVS to recall the last favorite, then press again to cycle through
  favorites. Hold for 600 ms to add or remove the current station. The star
  marks favorites. The initial list includes Radio Meuh, Worldwide FM, Dublab and Kiosk Radio.
- Press SHUFFLE on 10 keys or double-tap Browse on 8 keys to shuffle across
  the 18 stations without a dedicated preset, including Kiosk Radio.
  Each appears once per round.
  Hold the same control to return to the station before the first shuffle.
- Press Browse to preview the current group, then turn to move through its
  stations. Turn directly from playback to preview all 82 stations. Press
  to confirm or hold to cancel. Scroll over the knob or use arrow keys to
  turn it. Escape cancels a preview.
- Hold Browse until Extra stations appears. Release, then turn through the
  18 stations in Shuffle. Press Browse to confirm.
- During Nova or Paradise playback, hold Browse to see recent tracks.
  Turn for earlier plays and press to return to the station.
- With a keyboard, use Enter or Space for a press or hold. Volume and mute stay local.
  Shuffle history lasts until reload.
- Drag either knob up or right to increase volume or advance the selection.
  Drag down or left to reverse. Volume changes in 5% steps. Press Volume
  to mute or unmute. The browser cannot read or set system volume.
- Save to capture the station's current track or a timestamped bookmark.
  Edit the artist, title, notes or link in Discoveries.
- Open Discoveries to search, filter tracks/bookmarks, edit a record, open an
  episode or custom link, or remove an entry. Tracks with an artist and
  title have Discogs and Bandcamp links. When a track is visible in Discoveries,
  Open Radio looks up its artist and title on MusicBrainz. A unique recording
  release with one linked page per service opens directly. Missing, ambiguous
  or unavailable matches keep the search link.
- Export JSON saves the entire library, not just the current search. Import JSON
  merges an Open Radio export, preserving the original ID and timestamp, skipping
  IDs already present (including edited versions). It accepts v0.1 and v0.2 exports,
  up to 5,000 records / 16 MB per import. Invalid imports are rejected as a whole.

## Upgrade from 0.1 without losing discoveries

1. Stop your old server and make a backup of its `data` folder, or export JSON.
2. Unzip 0.2 into a new folder. Copy your old `data` folder into it.
3. Start 0.2. The database is automatically upgraded to add a separate source-link
   field. Existing notes and discoveries stay intact (older links remain in notes).
4. Confirm your discoveries appear. Keep the old folder and backup until satisfied.

Alternatively, start with an empty database and import your v0.1 JSON export.

## Live track details

Restart the server to enable automatic track lookups. The player checks
station metadata every 15 seconds during playback. SAVE looks up the station
at the time the server receives the request. Broadcast timing can differ
from buffered audio.

- FIP, Jazz, Groove, World and Electro use Radio France's timed song feed.
  Radio Meuh publishes a current track and its expiry. When a match is
  missing, the server saves a bookmark and retries after roughly 10, 30,
  60 and 120 seconds. It only fills in a track covering the original save
  time. Editing or deleting the bookmark cancels the lookup.
- All ten Nova stations use the broadcaster's current-track feed. SAVE
  checks the reported start time and duration and retries missing matches.
  If Nova is late, the display can show a recent track marked Last played
  for up to 15 minutes after its reported end. SAVE only uses valid intervals.
  In Discoveries, **Nova tracklist** shows earlier plays around the saved
  time in Paris. Choose a track to fill a bookmark or open Nova's full history.
- Radio Paradise uses the channel's timed play history for the display
  and SAVE. **Paradise tracklist** shows up to 20 recent plays in local
  time, including earlier tracks for bookmarks still in that window.
  Channels without current track details stay as bookmarks.
- KEXP uses the latest published track play, up to five minutes old.
  Breaks, stale data and missing fields leave a bookmark.
- Worldwide FM, Noods, Dublin Digital Radio and n10.as
  can provide the current show as bookmark context. The app preserves
  your own notes. Other presets support manual details and bookmarks.

The server reads public station metadata without analyzing audio. The
hardware API can request the same behavior with
`POST /api/discoveries` and JSON `{"source":"FIP","live":true}`.
The response includes `pending: true` while a retry is scheduled.

## NTS bookmarks

For NTS 1 and 2, SAVE uses the broadcast schedule to find the episode and
the elapsed time since the show started. The app saves the episode link
and checks its tracklist. Only a single track with a published start and
duration covering that time qualifies. Stream buffering and broadcast edits
can shift the apparent position.

Unresolved live bookmarks are checked again after 30 minutes, 2 hours,
6 hours, 1 day, 3 days and 7 days. The checks resume after a server restart.
Editing or deleting a bookmark cancels further checks.

Use **NTS tracklist** in Discoveries to check an older bookmark. The public
schedule covers the previous eight days. For Infinite Mixtapes, Open Radio
uses the NTS player's public title feed to find the most recent episode
start at or before the bookmark. It saves the title, elapsed broadcast time
and episode link when available. It ignores records over 12 hours old.
The position can differ from playback due to buffering. If the feed omits
a link, paste one in the tracklist dialog. Choose a track to confirm it
when a list has no timings.

## Shared stations and favorites

Restart the server after upgrading. It creates a radio preferences table in
the existing SQLite database. Open the browser with the favorites you want
to keep first. Its saved station and favorites initialize the shared settings
once. Later browsers use the server's copy, including an empty favorites list.

Connect each device to the same server. Open Radio checks for changes when
the page becomes visible and every 15 seconds while visible. A remote station
change updates an idle player. Active playback and unsaved track details stay
on the current device. Reload to restore the shared station without autoplay.

### Hardware API

Use `GET /api/radio` to read `station`, ordered `favorites`, `lastFavorite`
(empty string when there are none) and `initialized`. Send JSON to
`PATCH /api/radio` with one of these bodies. Each response returns the
current shared state. Use station names from `web/station-adapter.js`.

```json
{"station":"FIP"}
```

```json
{"favorite":"FIP","enabled":true}
```

Use `false` to remove a favorite. The browser's one-time import sends
`station`, `favorites` and `lastFavorite` together. The server ignores that
import once shared settings exist. Discovery JSON exports cover discoveries
only. Copy the SQLite database to back up both.

## Test on iPhone on a trusted local network

Run `python3 server.py --host 0.0.0.0` on your Mac. Find the Mac's Wi-Fi IP in
System Settings > Wi-Fi > Details and open http://MAC-IP:8000 in Safari on the
iPhone. Stop the server after testing.

The server is unauthenticated: any device able to reach it can read or modify
discoveries and shared preferences. Do not expose it on public Wi-Fi or the internet. This HTTP
development build is not an installable/offline PWA yet. When Safari blocks
player volume changes, Open Radio automatically uses device volume. Adjust
it with the iPhone's physical volume buttons or Control Center.

## Portability and storage

All discoveries reside in `data/discoveries.sqlite3`. Stop the server before
copying this directory. For a different storage location:

```sh
python3 server.py --data-dir /path/to/data
```

The REST API and browser client are intentionally decoupled so that the server
and data can move to a NAS later. No account, external API key, or streaming
service integration is required for this build.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

The test suite checks discovery creation, validation, positions, REST CRUD,
atomic import and duplicate detection, static-file serving, health endpoint,
and migration of the previous SQLite schema. Python 3.12 was tested.

### Manual acceptance check

1. Try repeated NTS and WFMU presets, knob browsing, FAVS, SHUFFLE and reload.
2. Save a station bookmark.
3. Edit it into a track in Discoveries, search and filter the library.
4. Export the library, remove the test entry, then import the JSON.
5. Start and stop the server; verify the restored record remains.
6. Switch layouts using the title and check both save gestures.
7. Test on a narrow phone screen and on desktop Safari.

