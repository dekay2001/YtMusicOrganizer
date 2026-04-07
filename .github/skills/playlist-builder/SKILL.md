---
name: playlist-builder
description: 'Generate playlist suggestions from your music catalog. Use when: create playlist, suggest playlists, group songs by decade, mood playlist, era playlist, 90s playlist, workout playlist, chill playlist, party playlist, genre playlist, push playlist to YouTube Music, export M3U.'
argument-hint: 'Optional: strategy (era | mood | genre | all) and output format (json | m3u | ytmusic)'
---

# Playlist Builder

## When to Use
- User wants playlist suggestions based on their library
- User asks for playlists by decade (70s, 80s, 90s, 2000s, etc.)
- User asks for mood/activity playlists (chill, workout, party, road trip)
- User wants to push playlists to YouTube Music
- User wants M3U files for a media player

## Available Strategies

| Strategy | Method | Description | Requires |
|----------|--------|-------------|---------|
| Era/Decade | `by_era()` | Groups by release year decade | `song.year` |
| Mood/Activity | `by_mood()` | Groups by Last.fm mood tags | `song.tags` (enrichment) |
| Genre Similarity | `by_artist_similarity()` | Groups by shared genre | `song.genres` or `song.tags` |

## Procedure

### 1. Load the Catalog
```python
import json
from ytm.organizer import SongInfo

with open("my_data_files/local_catalog.json") as f:
    data = json.load(f)
songs = [SongInfo(**s) for s in data["songs"]]
print(f"Loaded {len(songs)} songs")
```

### 2. Generate Playlists
```python
from ytm.playlist_generator import PlaylistGenerator

gen = PlaylistGenerator(songs)

# Pick a strategy (or all three):
era_lists   = gen.by_era()
mood_lists  = gen.by_mood()
genre_lists = gen.by_artist_similarity()
```

### 3. Inspect the Results
```python
for pl in era_lists:
    print(f"{pl.name}: {len(pl.songs)} songs")
```

### 4a. Save as JSON
```python
gen.write_playlists("my_data_files/playlists.json")
```

### 4b. Export M3U files (works with VLC, Winamp, foobar2000, etc.)
```python
gen.export_m3u("playlists/")
# Creates playlists/80s_Hits.m3u, playlists/Chill_Relaxed.m3u, etc.
```

### 4c. Push to YouTube Music (requires oauth.json)
```python
from ytmusicapi import YTMusic
yt = YTMusic("oauth.json")
created_ids = gen.push_to_ytmusic(yt, era_lists)
print(f"Created {len(created_ids)} YouTube Music playlists")
```

## Mood Buckets (built-in)
- **Chill & Relaxed** — chill, mellow, acoustic, lo-fi, calm, smooth
- **Workout & Energy** — workout, gym, energetic, upbeat, hype
- **Party & Dance** — party, dance, club, edm, banger
- **Road Trip** — road trip, driving, classic rock, country, anthems
- **Throwback & Nostalgia** — 90s, 80s, classic, retro, throwback
- **Hip-Hop / Rap** — hip hop, rap, trap, east coast, west coast
- **Rock & Metal** — rock, metal, grunge, punk, alternative
- **R&B & Soul** — r&b, soul, funk, motown

## Notes
- **Mood playlists need enrichment**: Run the `music-catalog` skill first with Last.fm enrichment to populate `song.tags`.
- **Era playlists work immediately**: Any song with a `year` field will be bucketed.
- **YouTube Music push**: Each song needs a `ytmusic_video_id`; this is present on songs fetched from YT Music uploads, not local-only songs.
