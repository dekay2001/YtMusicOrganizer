"""
Playlist suggestion engine.

Generates playlist definitions from an enriched song catalog using three
strategies: era/decade, mood/activity (via Last.fm tags), and artist
similarity clusters.

Playlists can be saved as JSON, exported as M3U files (for any media player),
or optionally pushed to YouTube Music.

Usage:
    from ytm.playlist_generator import PlaylistGenerator

    gen = PlaylistGenerator(songs)

    # Get playlist definitions
    era_playlists    = gen.by_era()
    mood_playlists   = gen.by_mood()
    similar_playlists = gen.by_artist_similarity()

    # Save everything to JSON
    gen.write_playlists("my_data_files/playlists.json")

    # Export M3U files (requires file_path on SongInfo)
    gen.export_m3u("playlists/")

    # Push to YouTube Music (requires ytmusicapi client + song videoIds)
    gen.push_to_ytmusic(ytmusic_client)
"""
import json
import logging
import re
from collections import defaultdict
from pathlib import Path

from ytm.organizer import SongInfo

log = logging.getLogger(__name__)

# -------------------------------------------------------------------
# Mood / activity tag maps
# Tags are lowercase Last.fm tag names; songs matching any tag in a
# bucket are placed in that playlist.
# -------------------------------------------------------------------
MOOD_BUCKETS: dict[str, list[str]] = {
    'Chill & Relaxed': [
        'chill', 'relaxing', 'mellow', 'ambient', 'acoustic', 'calm',
        'smooth', 'easy listening', 'lo-fi', 'laid back', 'sleep',
    ],
    'Workout & Energy': [
        'workout', 'gym', 'energetic', 'upbeat', 'pump up', 'power',
        'hype', 'intense', 'running', 'training', 'adrenaline',
    ],
    'Party & Dance': [
        'party', 'dance', 'club', 'edm', 'electronic', 'banger',
        'turn up', 'rave', 'bass', 'danceable',
    ],
    'Road Trip': [
        'road trip', 'driving', 'classic rock', 'country', 'americana',
        'southern rock', 'anthems', 'feel good', 'summer',
    ],
    'Throwback & Nostalgia': [
        '90s', '80s', '70s', '2000s', 'classic', 'oldschool',
        'retro', 'throwback', 'vintage',
    ],
    'Hip-Hop / Rap': [
        'hip hop', 'hip-hop', 'rap', 'trap', 'gangsta rap',
        'conscious rap', 'east coast', 'west coast',
    ],
    'Rock & Metal': [
        'rock', 'hard rock', 'metal', 'alternative rock', 'punk',
        'grunge', 'heavy metal', 'indie rock', 'nu metal',
    ],
    'R&B & Soul': [
        'r&b', 'rnb', 'soul', 'neo soul', 'funk', 'motown', 'gospel',
    ],
}

DECADE_LABELS = {
    '1960s': '60s Classics',
    '1970s': '70s Grooves',
    '1980s': '80s Hits',
    '1990s': '90s Throwback',
    '2000s': '2000s Vibes',
    '2010s': '2010s Decade',
    '2020s': '2020s Now',
}


class Playlist:
    """A named collection of songs."""

    def __init__(self, name: str, description: str = '', songs: list[SongInfo] = None):
        self.name = name
        self.description = description
        self.songs: list[SongInfo] = songs or []

    def to_json(self) -> dict:
        return {
            'name': self.name,
            'description': self.description,
            'count': len(self.songs),
            'songs': [{'name': s.name, 'artist': s.artist, 'year': s.year,
                       'file_path': s.file_path} for s in self.songs],
        }

    def to_m3u(self) -> str:
        lines = ['#EXTM3U', f'#PLAYLIST:{self.name}', '']
        for song in self.songs:
            duration = int(song.duration or -1)
            artist_title = f"{song.artist} - {song.name}"
            lines.append(f'#EXTINF:{duration},{artist_title}')
            if song.file_path:
                lines.append(song.file_path)
            else:
                lines.append(f'# (no local path) {artist_title}')
        return '\n'.join(lines)

    def __repr__(self):
        return f"<Playlist '{self.name}' ({len(self.songs)} songs)>"


class PlaylistGenerator:
    """Generates playlist definitions from an enriched song catalog."""

    def __init__(self, songs: list[SongInfo]):
        self._songs = songs
        self._playlists: list[Playlist] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def by_era(self) -> list[Playlist]:
        """Group songs into decade-based playlists."""
        buckets: dict[str, list[SongInfo]] = defaultdict(list)
        for song in self._songs:
            decade = song.decade
            if decade:
                buckets[decade].append(song)
            else:
                buckets['Unknown Era'].append(song)

        playlists = []
        for decade, songs in sorted(buckets.items()):
            label = DECADE_LABELS.get(decade, decade)
            pl = Playlist(
                name=label,
                description=f"Songs from the {decade}",
                songs=songs,
            )
            playlists.append(pl)
        log.info(f"by_era: generated {len(playlists)} era playlists")
        return playlists

    def by_mood(self) -> list[Playlist]:
        """Group songs into mood/activity playlists using Last.fm tag data."""
        buckets: dict[str, list[SongInfo]] = defaultdict(list)
        untagged: list[SongInfo] = []

        for song in self._songs:
            placed = False
            for mood, keywords in MOOD_BUCKETS.items():
                song_tags = [t.lower() for t in (song.tags or [])]
                if any(kw in song_tags for kw in keywords):
                    buckets[mood].append(song)
                    placed = True
                    break
            if not placed:
                untagged.append(song)

        playlists = []
        for mood, songs in sorted(buckets.items()):
            pl = Playlist(
                name=mood,
                description=f"{mood} playlist – {len(songs)} tracks",
                songs=songs,
            )
            playlists.append(pl)

        if untagged:
            playlists.append(Playlist('Uncategorized', 'Songs without mood tags', untagged))

        log.info(f"by_mood: generated {len(playlists)} mood playlists")
        return playlists

    def by_artist_similarity(self, min_songs: int = 3) -> list[Playlist]:
        """
        Build playlists from artist similarity clusters.

        Uses the ``tags`` field (Last.fm genres) to group artists that share
        the same primary genre tag.  Requires enrichment to have been run.

        Args:
            min_songs: Only emit a playlist if it has at least this many songs.
        """
        # Map each song's first genre tag to a cluster
        clusters: dict[str, list[SongInfo]] = defaultdict(list)
        for song in self._songs:
            genre = song.genres[0] if song.genres else None
            # Fallback to first Last.fm tag
            if not genre and song.tags:
                genre = song.tags[0]
            if genre:
                clusters[_clean_genre(genre)].append(song)
            else:
                clusters['Other'].append(song)

        playlists = []
        for genre, songs in sorted(clusters.items(), key=lambda x: -len(x[1])):
            if len(songs) < min_songs:
                continue
            label = genre.title()
            pl = Playlist(
                name=f"{label} Mix",
                description=f"A mix of {label} artists – {len(songs)} tracks",
                songs=songs,
            )
            playlists.append(pl)

        log.info(f"by_artist_similarity: generated {len(playlists)} genre/similarity playlists")
        return playlists

    def all_playlists(self) -> list[Playlist]:
        """Return all generated playlist types combined."""
        return self.by_era() + self.by_mood() + self.by_artist_similarity()

    def write_playlists(self, output_path: str,
                        playlists: list[Playlist] = None) -> None:
        """Serialize playlists to a JSON file."""
        playlists = playlists or self.all_playlists()
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        payload = {
            'total': len(playlists),
            'playlists': [p.to_json() for p in playlists],
        }
        with open(output_path, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, indent=4, ensure_ascii=False)
        log.info(f"Playlists written to {output_path}")

    def export_m3u(self, output_dir: str,
                   playlists: list[Playlist] = None) -> None:
        """Write each playlist as a separate .m3u file."""
        playlists = playlists or self.all_playlists()
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        for pl in playlists:
            safe_name = re.sub(r'[^\w\s-]', '', pl.name).strip().replace(' ', '_')
            m3u_path = out / f"{safe_name}.m3u"
            m3u_path.write_text(pl.to_m3u(), encoding='utf-8')
        log.info(f"Exported {len(playlists)} M3U playlists to {output_dir}")

    def push_to_ytmusic(self, ytmusic, playlists: list[Playlist] = None) -> list[str]:
        """
        Create playlists on YouTube Music.

        Each SongInfo must have a ``ytmusic_video_id`` attribute (populated
        when the catalog is sourced from YouTube Music uploads).

        Returns a list of created playlist IDs.
        """
        playlists = playlists or self.all_playlists()
        created_ids = []
        for pl in playlists:
            video_ids = [
                getattr(s, 'ytmusic_video_id', None)
                for s in pl.songs
                if getattr(s, 'ytmusic_video_id', None)
            ]
            if not video_ids:
                log.warning(f"Skipping '{pl.name}' – no YouTube Music video IDs found")
                continue
            pl_id = ytmusic.create_playlist(pl.name, pl.description)
            ytmusic.add_playlist_items(pl_id, video_ids)
            created_ids.append(pl_id)
            log.info(f"Created YT Music playlist '{pl.name}' ({pl_id}) with {len(video_ids)} tracks")
        return created_ids


def _clean_genre(genre: str) -> str:
    return genre.lower().strip()
