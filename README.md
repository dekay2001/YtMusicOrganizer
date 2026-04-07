# YtMusicOrganizer

A Python tool for scanning, enriching, de-duplicating, and building playlists from a personal music library — across both **YouTube Music uploads** and **local MP3 files**.

- ~400+ artists scanned from `C:\Users\dekay\Music\SD Card Backup\`
- YouTube Music uploads managed via `ytmusicapi` (OAuth)
- Metadata enriched via MusicBrainz (free) and Last.fm (free API key)
- Playlist generation by **decade/era**, **mood/activity**, and **artist similarity**
- Copilot agents and skills for guided library management

---

## Tech Stack

| Library | Version | Purpose |
|---------|---------|---------|
| `ytmusicapi` | 1.11.5 | YouTube Music API |
| `mutagen` | ≥1.47 | Read MP3 ID3 tags |
| `musicbrainzngs` | ≥0.7 | Free release year / genre lookup |
| `pylast` | ≥5.3 | Last.fm tags + similar artists |
| `pytest` + `assertpy` | — | Unit testing |

---

## Getting Started

```bash
# 1. Clone and create a virtual environment
git clone https://github.com/dekay2001/YtMusicOrganizer
python -m venv venv && venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements-dev.txt

# 3. (Optional) Add your Last.fm API key
#    Register for free at https://www.last.fm/api
echo LASTFM_API_KEY=your_key_here > .env

# 4. Authenticate with YouTube Music (generates oauth.json)
ytmusicapi oauth

# 5. Run the tests
bolt ct          # continuous testing
pytest tests/    # run once
bolt cov         # coverage report
```

---

## Workflow

### 1 — Scan Your Local Library

```python
from ytm.local_scanner import LocalScanner

scanner = LocalScanner([
    r"C:\Users\dekay\Music\SD Card Backup",
    r"C:\Users\dekay\Music\Downloaded\google_play_music",
    r"C:\Users\dekay\Music\Elvis Presley",
])
scanner.scan()
scanner.write_catalog("my_data_files/local_catalog.json")
```

### 2 — Fetch YouTube Music Uploads

```python
from ytmusicapi import YTMusic
from ytm.organizer import get_song_uploads

yt = YTMusic("oauth.json")
uploads = get_song_uploads(yt)
uploads.write_songs_info("my_data_files/songs.json")
```

### 3 — Enrich with MusicBrainz & Last.fm

```python
import json
from ytm.organizer import SongInfo
from ytm.enrichment import Enricher

with open("my_data_files/local_catalog.json") as f:
    songs = [SongInfo(**s) for s in json.load(f)["songs"]]

enricher = Enricher()   # reads LASTFM_API_KEY from env
enricher.enrich(songs)
enricher.save_cache()   # cached in my_data_files/enrichment_cache.json
```

### 4 — Find Duplicates

```python
from ytm.duplicate_finder import DuplicateFinder

finder = DuplicateFinder(songs)
groups = finder.find_duplicates()
finder.write_report("my_data_files/duplicates.json")

for group in groups:
    print(f"Keep: {group.recommended.file_path}  ({group.recommended.bitrate}kbps)")
```

### 5 — Generate Playlists

```python
from ytm.playlist_generator import PlaylistGenerator

gen = PlaylistGenerator(songs)

# By decade (works immediately if year is set)
gen.write_playlists("my_data_files/playlists.json", gen.by_era())

# Export as M3U files (works with VLC, foobar2000, etc.)
gen.export_m3u("playlists/")

# Push to YouTube Music
gen.push_to_ytmusic(yt, gen.by_era())
```

---

## Copilot Agents & Skills

Open GitHub Copilot Chat and type `/` to see available skills:

| Skill | Trigger |
|-------|---------|
| `/music-catalog` | "scan library", "catalog songs", "index MP3s" |
| `/playlist-builder` | "create playlist", "group by decade", "mood playlist" |
| `/duplicate-finder` | "find duplicates", "clean library" |
| `/song-lookup` | "what year", "artist info", "similar artists" |

Switch to the **music-librarian** agent in the agent picker for full library management, or **song-researcher** for read-only music research.

---

## Data Files

| File | Description |
|------|-------------|
| `my_data_files/songs.json` | YouTube Music uploads |
| `my_data_files/local_catalog.json` | Local MP3 scan output |
| `my_data_files/enrichment_cache.json` | Cached API results |
| `my_data_files/duplicates.json` | Duplicate report |
| `my_data_files/playlists.json` | Playlist suggestions |

---

## Notes

- **`oauth.json` is gitignored** — regenerate with `ytmusicapi oauth` if expired.
- **MusicBrainz rate limit** = 1 req/sec. Full enrichment for 400+ artists takes time. Cache avoids redundant calls.
- **Last.fm API key** is required for mood tags and similar-artist grouping. Free registration at https://www.last.fm/api.
- **MP3 files are never modified** — the tool is read-only with respect to your music files.
