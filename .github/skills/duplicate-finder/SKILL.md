---
name: duplicate-finder
description: 'Find and report duplicate songs across your music collection. Use when: find duplicates, duplicate songs, clean library, remove duplicates, same song twice, multiple copies, library cleanup, which copy to keep, best quality copy.'
argument-hint: 'Optional: similarity threshold (0-100, default 85) or path to catalog JSON'
---

# Duplicate Finder

## When to Use
- Library has grown organically across multiple sources (SD Card, Google Play downloads, standalone album folders) and likely has duplicate tracks
- User wants to know which copy of a song to keep (highest bitrate)
- User wants to clean up wasted disk space
- Before creating playlists – avoid duplicate entries

## Known Duplicate Hotspots in This Library
- **Post Malone** appears in: `SD Card Backup/`, `Downloaded/google_play_music/`, `Post_Malone-August_26th/`
- **Artists with 00-prefixed loose tracks + album folders** (e.g. Eminem has loose `00 Purple Pills.mp3` AND `The Eminem Show/Purple Pills.mp3`)
- **Soundtrack folder** has loose files + subdirectories that may overlap

## Procedure

### 1. Load the Catalog
Make sure you have a catalog first (run `music-catalog` skill if not):
```python
import json
from ytm.organizer import SongInfo

with open("my_data_files/local_catalog.json") as f:
    data = json.load(f)
songs = [SongInfo(**s) for s in data["songs"]]
```

### 2. Run Duplicate Detection
```python
from ytm.duplicate_finder import DuplicateFinder

finder = DuplicateFinder(songs)
groups = finder.find_duplicates(threshold=85)   # lower = more matches
print(f"Found {len(groups)} duplicate groups")
```

### 3. Inspect Results
```python
for group in groups:
    print(f"\n=== Duplicate group ({group.recommended.name}) ===")
    for copy in group.songs:
        keep = "✓ KEEP" if copy is group.recommended else "  remove"
        bitrate = f"{copy.bitrate}kbps" if copy.bitrate else "unknown quality"
        print(f"  {keep}  [{bitrate}]  {copy.file_path}")
```

### 4. Save the Report
```python
finder.write_report("my_data_files/duplicates.json")
```

### 5. Review and Remove (manual, safety-first)
The report flags which files to keep vs. remove. **Always review before deleting**.
```python
import json
with open("my_data_files/duplicates.json") as f:
    report = json.load(f)

print(f"Total redundant copies: {report['total_duplicates']}")
for group in report['groups']:
    for copy in group['copies']:
        if not copy['keep']:
            print(f"REMOVE: {copy['file_path']}  ({copy['bitrate']}kbps)")
```

## Tuning the Threshold
- **85** (default) — catches common variations: "feat." vs "(feat.", extra spaces, different casing
- **75** — more aggressive; may group similar but distinct songs (e.g. remixes)
- **95** — strict; only near-exact matches; misses many real duplicates

## Notes
- **Quality comparison**: The recommended copy is the highest-bitrate file. If bitrate is unknown (no ID3 tags), the first match is recommended.
- **Deletion is never automatic**: The tool only reports — you decide what to delete.
- **Cross-source duplicates**: Songs from YouTube Music uploads (`source: ytmusic`) and local files (`source: local`) are included in the same comparison.
