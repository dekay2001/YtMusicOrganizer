# YtMusicOrganizer — Workspace Instructions

## Project Purpose
Python tool that manages a personal music library across two sources:
1. **YouTube Music uploads** — accessed via `ytmusicapi` (OAuth)
2. **Local MP3 files** — scanned from `C:\Users\dekay\Music\` via `mutagen`

The goal is to scan, enrich, de-duplicate, and generate playlists for ~400+ artists across decade, mood, and genre dimensions.

## Tech Stack
- **Python 3.10+**
- **ytmusicapi 1.11.5** — YouTube Music API wrapper
- **mutagen** — MP3 ID3 tag reading
- **musicbrainzngs** — Free metadata enrichment (release year, genre; 1 req/sec rate limit)
- **pylast** — Last.fm tags for mood/similarity data (requires `LASTFM_API_KEY` in `.env`)
- **pytest + assertpy** — testing; run with `bolt ct` or `pytest tests/`
- **bolt-ta** — task runner, configured in `boltfile.py`

## Music Library Locations
| Path | Contents |
|------|----------|
| `C:\Users\dekay\Music\SD Card Backup\` | ~400+ artist folders, the main local library |
| `C:\Users\dekay\Music\Downloaded\google_play_music\` | Google Play Music downloads |
| `C:\Users\dekay\Music\Elvis Presley\` | Standalone artist folder |
| `C:\Users\dekay\Music\Post_Malone-August_26th\` | Individual album folder |

## Key Source Files
| File | Purpose |
|------|---------|
| `ytm/organizer.py` | `SongInfo` dataclass, `SongUploads` class, playlist methods |
| `ytm/local_scanner.py` | Scans local MP3s using mutagen; outputs SongInfo catalog |
| `ytm/enrichment.py` | MusicBrainz + Last.fm metadata enrichment; caches to JSON |
| `ytm/duplicate_finder.py` | Fuzzy duplicate detection across all directories |
| `ytm/playlist_generator.py` | Era, mood, and genre-similarity playlist generation |
| `write_my_uploads.py` | Entry point: fetch YT Music uploads → JSON |

## SongInfo Schema
```json
{
  "name": "Song Title",
  "artist": "Artist Name",
  "album": "Album Name",
  "year": "1998",
  "genres": ["hip-hop", "rap"],
  "tags": ["90s", "classic", "chill"],
  "file_path": "C:\\Users\\dekay\\Music\\SD Card Backup\\Artist\\album.mp3",
  "bitrate": 320,
  "duration": 243.5,
  "source": "local"
}
```
`source` is either `"local"` or `"ytmusic"`. `genres` come from ID3 tags or MusicBrainz; `tags` come from Last.fm.

## Data Files (my_data_files/)
| File | Description |
|------|-------------|
| `songs.json` | YT Music upload catalog (ytmusicapi source) |
| `songs-by-year.json` | YT Music catalog grouped by year |
| `local_catalog.json` | Local MP3 scan output (generated) |
| `enrichment_cache.json` | Cached MusicBrainz/Last.fm results |
| `duplicates.json` | Duplicate report (generated) |
| `playlists.json` | Suggested playlists (generated) |

## Commands
```bash
# Install all dependencies
pip install -r requirements-dev.txt

# Authenticate with YouTube Music (generates oauth.json — do this once)
ytmusicapi oauth

# Run all tests continuously
bolt ct

# Run coverage report
bolt cov

# Run tests directly
pytest tests/

# Scan local library (example)
python -c "
from ytm.local_scanner import LocalScanner
s = LocalScanner(r'C:\Users\dekay\Music\SD Card Backup')
s.scan()
s.write_catalog('my_data_files/local_catalog.json')
"
```

## Architecture Conventions
- **Dependency injection** on `_Reader`/`_Writer` stubs for testability
- **Factory classmethods** on `SongInfo`: `from_ytmusic()` and `from_local_file()`
- **Caching pattern**: enrichment results cached in `my_data_files/enrichment_cache.json`; always check cache before making API calls
- **Rate limiting**: MusicBrainz = 1.1 s between calls; Last.fm = 0.25 s
- **Test pattern**: `unittest.TestCase` + `assertpy`; spy/mock objects for IO and API
- **Never commit `oauth.json`** — it's gitignored; regenerate with `ytmusicapi oauth`
- **Last.fm API key**: store in `.env` as `LASTFM_API_KEY=<key>`; free registration at https://www.last.fm/api

## Playlist Strategies
| Strategy | Method | Data Required |
|----------|--------|---------------|
| By decade/era | `PlaylistGenerator.by_era()` | `song.year` |
| By mood/activity | `PlaylistGenerator.by_mood()` | `song.tags` (Last.fm) |
| By genre similarity | `PlaylistGenerator.by_artist_similarity()` | `song.genres` or `song.tags` |

## Known Issues / Gotchas
- Year lookup via `SongInfo.lookup_year()` is POC only — prefer MusicBrainz via `Enricher`
- `ytmusicapi` `search()` filter param changed from positional to keyword arg in v1.3+ — always use `filter='albums'` keyword form
- SD Card Backup folder names use underscores for special chars (e.g. `N_E_R_D_`, `T_O_K_`)
- Some MP3s have no ID3 header — `mutagen` raises `ID3NoHeaderError`; scanner handles this gracefully
