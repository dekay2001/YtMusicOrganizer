---
name: song-lookup
description: 'Look up information about a song, artist, or album. Use when: what year was this song released, artist info, album info, song details, find release year, genre of artist, similar artists, artist discography, song metadata, music research, what genre is, when did this come out.'
argument-hint: 'Song title, artist name, or album to look up'
---

# Song / Artist Lookup

## When to Use
- User wants metadata about a specific song, artist, or album
- Need to find the release year for a song not in the catalog
- Want to know what genre an artist falls into
- Looking for similar artists to build a playlist around
- Researching the discography of an artist in the library

## Data Sources Available

| Source | What It Provides | Cost |
|--------|-----------------|------|
| **Local catalog** (`my_data_files/local_catalog.json`) | File-level metadata (bitrate, path, tags) | Free, instant |
| **MusicBrainz** | Release year, official genre tags, album info, ISRC | Free, 1 req/sec |
| **Last.fm** | Crowd-sourced tags (mood/genre/era), similar artists, play counts | Free (needs API key) |
| **YouTube Music** | Upload status, ytmusic metadata | Free (needs oauth.json) |

## Procedure

### Quick Lookup — Local Catalog Only
```python
import json

with open("my_data_files/local_catalog.json") as f:
    songs = json.load(f)["songs"]

artist_query = "Eminem"   # change to artist of interest
matches = [s for s in songs if artist_query.lower() in s["artist"].lower()]
print(f"Found {len(matches)} tracks by {artist_query}")
for s in matches:
    print(f"  {s['year'] or '????'}  {s['name']}  [{s['album']}]  {s['bitrate']}kbps")
```

### MusicBrainz Lookup (year + genre)
```python
import musicbrainzngs as mb
mb.set_useragent("YtMusicOrganizer", "1.0", "")

result = mb.search_recordings(recording="Song Title", artist="Artist Name", limit=5)
for rec in result["recording-list"]:
    for release in rec.get("release-list", []):
        print(f"  Year: {release.get('date', '?')[:4]}  Album: {release.get('title')}")
```

### Last.fm Lookup (tags + similar artists)
Requires `LASTFM_API_KEY` in `.env`:
```python
import pylast, os

lfm = pylast.LastFMNetwork(api_key=os.environ["LASTFM_API_KEY"])
artist = lfm.get_artist("Eminem")
tags = [t.item.name for t in artist.get_top_tags(limit=10)]
similar = [a.item.name for a in artist.get_similar(limit=5)]
print("Tags:", tags)
print("Similar:", similar)
```

### Using the Enricher (recommended — handles caching)
```python
from ytm.organizer import SongInfo
from ytm.enrichment import Enricher

song = SongInfo(name="Lose Yourself", artist="Eminem", album="8 Mile")
enricher = Enricher()
enricher.enrich([song])
print(f"Year: {song.year}, Tags: {song.tags}")
```

## Common Research Patterns

**"What year was X released?"**
→ Check `local_catalog.json` first. If `year` is null, use MusicBrainz or Enricher.

**"What genre is X?"**
→ Check `song.genres` (from ID3) or `song.tags` (from Last.fm) in the catalog.
→ If empty, run enrichment for that artist.

**"What artists are similar to X?"**
→ Use Last.fm `artist.get_similar()` or read `enrichment_cache.json` for cached results.

**"Is X in my library?"**
→ Search `local_catalog.json` by artist name (case-insensitive match).

## Notes
- MusicBrainz is the most authoritative source for years — prefer it over YouTube Music year lookups.
- Last.fm tags are crowd-sourced and excellent for mood/genre classification but may be inconsistent for obscure artists.
- Always check the local enrichment cache (`my_data_files/enrichment_cache.json`) before making API calls.
