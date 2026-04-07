import json
import re
from pathlib import Path

def sync():
    md_file = Path('my_data_files/songs-by-year.md')
    songs_json_file = Path('my_data_files/songs.json')
    by_year_json_file = Path('my_data_files/songs-by-year.json')
    by_year_json_file.parent.mkdir(parents=True, exist_ok=True)

    if not md_file.exists():
        print(f"Error: {md_file} not found")
        return

    # 1. Parse Markdown
    md_content = md_file.read_text(encoding='utf-8')
    song_year_map = {} # (artist, song_name) -> year
    current_year = "Unknown Year"

    # Regex for lines like: - **Artist** — Song Title — *Album*
    # Or: - **** — Song Title — *Album*
    song_pattern_with_album = re.compile(r'^-\s+\*\*(.*?)\*\*\s+—\s+(.*?)\s+—\s+\*(.*?)\*')
    # Backup regex for lines without album: - **Artist** — Song Title
    song_pattern_no_album = re.compile(r'^-\s+\*\*(.*?)\*\*\s+—\s+(.*?)$')

    lines = md_content.splitlines()
    for line in lines:
        line_clean = line.strip()
        if not line_clean:
            continue
        
        # Check for year header: ## YYYY (count songs)
        header_match = re.match(r'^##\s+(19\d{2}|20\d{2}|Unknown Year)', line_clean)
        if header_match:
            current_year = header_match.group(1)
            continue

        # Try to match song entries
        match = song_pattern_with_album.match(line_clean)
        if match:
            artist = match.group(1).strip()
            song_name = match.group(2).strip()
            target_year = current_year if current_year != "Unknown Year" else None
            song_year_map[(artist.lower(), song_name.lower())] = target_year
            continue

        match = song_pattern_no_album.match(line_clean)
        if match:
            artist = match.group(1).strip()
            song_name = match.group(2).strip()
            target_year = current_year if current_year != "Unknown Year" else None
            song_year_map[(artist.lower(), song_name.lower())] = target_year


    # 2. Update songs.json
    if songs_json_file.exists():
        with open(songs_json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        updated_count = 0
        for song in data.get('songs', []):
            artist = song.get('artist', '').lower()
            name = song.get('name', '').lower()
            
            key = (artist, name)
            if key in song_year_map:
                new_year = song_year_map[key]
                if song.get('year') != new_year:
                    song['year'] = new_year
                    updated_count += 1
        
        with open(songs_json_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=4)
        
        print(f"Updated {updated_count} songs in {songs_json_file}")

        # 3. Rebuild songs-by-year.json
        by_year_data = {}
        for song in data.get('songs', []):
            year = song.get('year') or "Unknown Year"
            if year not in by_year_data:
                by_year_data[year] = []
            by_year_data[year].append(song)
        
        # Sort years by numerical order (Unknown at end)
        sorted_years = sorted([y for y in by_year_data.keys() if y != "Unknown Year"])
        final_by_year = {y: by_year_data[y] for y in sorted_years}
        if "Unknown Year" in by_year_data:
            final_by_year["Unknown Year"] = by_year_data["Unknown Year"]

        with open(by_year_json_file, 'w', encoding='utf-8') as f:
            json.dump(final_by_year, f, indent=4)
        
        print(f"Rebuilt {by_year_json_file}")

if __name__ == "__main__":
    sync()
