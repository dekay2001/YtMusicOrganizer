---
name: music-catalog
description: 'Build or update the local music catalog. Use when: scan music library, catalog songs, read MP3 tags, index local files, build catalog, update catalog, scan MP3s, find all songs, inventory music collection.'
argument-hint: 'Optional: path to scan (default: all configured music roots)'
---

# Music Catalog Builder

## When to Use
- User asks to scan, index, or catalog their music library
- User wants to know what songs/artists/albums are in their collection
- Before running duplicate detection or playlist generation (both need a catalog)
- After adding new music to the library

## Procedure

### 1. Verify Dependencies
```bash
pip install -r requirements-dev.txt
```

### 2. Scan Local MP3 Library
```python
from ytm.local_scanner import LocalScanner

roots = [
    r"C:\Users\dekay\Music\SD Card Backup",
    r"C:\Users\dekay\Music\Downloaded\google_play_music",
    r"C:\Users\dekay\Music\Elvis Presley",
    r"C:\Users\dekay\Music\Post_Malone-August_26th",
]
scanner = LocalScanner(roots)
songs = scanner.scan()
scanner.write_catalog("my_data_files/local_catalog.json")
print(f"Cataloged {len(songs)} tracks")
```

### 3. Fetch YouTube Music Uploads (optional, requires oauth.json)
If `oauth.json` is missing or expired, first re-authenticate:
```bash
ytmusicapi oauth
```
Then fetch uploads:
```python
from ytmusicapi import YTMusic
from ytm.organizer import get_song_uploads

yt = YTMusic("oauth.json")
uploads = get_song_uploads(yt)
uploads.write_songs_info("my_data_files/songs.json")
```

### 4. Enrich with MusicBrainz & Last.fm (optional but recommended)
Requires `LASTFM_API_KEY` in `.env`. Reads from cache first — safe to re-run.
```python
from ytm.enrichment import Enricher

enricher = Enricher()   # reads LASTFM_API_KEY from env
songs = enricher.enrich(songs)
enricher.save_cache()   # persists to my_data_files/enrichment_cache.json
```

### 5. Inspect the Catalog
```python
import json
with open("my_data_files/local_catalog.json") as f:
    data = json.load(f)
print(f"Total songs: {len(data['songs'])}")
artists = {s['artist'] for s in data['songs']}
print(f"Unique artists: {len(artists)}")
```

## Output
- `my_data_files/local_catalog.json` — full MP3 catalog (name, artist, album, year, genres, bitrate, duration, file_path)
- `my_data_files/songs.json` — YouTube Music uploads catalog
- `my_data_files/enrichment_cache.json` — cached API enrichment results

## Notes
- **Performance**: SD Card Backup has ~400+ artists; full enrichment via MusicBrainz (1 req/sec) takes time. Cache is always checked first.
- **Missing tags**: Scanner handles `ID3NoHeaderError` gracefully — track is still added with inferred name/artist from directory structure.
- **Folder naming**: SD Card Backup uses underscores for special chars (e.g. `N_E_R_D_` means `N.E.R.D.`).
