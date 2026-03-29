"""
Duplicate song detector.

Compares songs across all your music directories (SD Card Backup, Downloaded,
standalone album folders, etc.) and identifies duplicates by fuzzy-matching
artist + title strings.  For each duplicate group it recommends which copy to
keep based on bitrate.

Usage:
    from ytm.duplicate_finder import DuplicateFinder

    finder = DuplicateFinder(songs)           # pass a list of SongInfo
    report = finder.find_duplicates()
    finder.write_report("my_data_files/duplicates.json")
"""
import json
import logging
import re
from pathlib import Path

from ytm.organizer import SongInfo

log = logging.getLogger(__name__)

# -------------------------------------------------------------------
# Fuzzy match threshold: 0–100.  85 catches common variations like
# "feat." vs "(feat.", extra whitespace, different casing, etc.
# Lower to ~75 to be more aggressive; raise to ~95 to be strict.
# -------------------------------------------------------------------
_SIMILARITY_THRESHOLD = 85


def _normalize(text: str) -> str:
    """Strip punctuation, normalise whitespace, lowercase."""
    if not text:
        return ''
    text = text.lower()
    text = re.sub(r'\(feat\..*?\)', '', text)   # remove "(feat. X)"
    text = re.sub(r'feat\..*', '', text)        # remove "feat. X" at end
    text = re.sub(r'[^\w\s]', '', text)         # remove punctuation
    return re.sub(r'\s+', ' ', text).strip()


def _similarity(a: str, b: str) -> int:
    """
    Simple character-overlap similarity score in [0, 100].
    SequenceMatcher would be more accurate but adds a dependency.
    """
    a, b = _normalize(a), _normalize(b)
    if not a and not b:
        return 0
    if not a or not b:
        return 0
    if a == b:
        return 100
    longer = max(len(a), len(b))
    # Count common characters using a sliding window approach
    matches = 0
    b_chars = list(b)
    for ch in a:
        if ch in b_chars:
            b_chars.remove(ch)
            matches += 1
    return int((2 * matches / (len(a) + len(b))) * 100)


def _song_key(song: SongInfo) -> str:
    return f"{_normalize(song.artist)}|{_normalize(song.name)}"


class DuplicateGroup:
    """A cluster of songs believed to be the same track."""

    def __init__(self, songs: list[SongInfo]):
        self.songs = songs

    @property
    def recommended(self) -> SongInfo:
        """Return the highest-bitrate copy (or the first one if unknown)."""
        return max(self.songs, key=lambda s: s.bitrate or 0)

    def to_json(self) -> dict:
        copies = []
        for s in self.songs:
            copies.append({
                'name': s.name,
                'artist': s.artist,
                'album': s.album,
                'year': s.year,
                'file_path': s.file_path,
                'bitrate': s.bitrate,
                'source': s.source,
                'keep': s is self.recommended,
            })
        return {'count': len(copies), 'copies': copies}


class DuplicateFinder:
    """Identifies duplicate tracks across a mixed song catalog."""

    def __init__(self, songs: list[SongInfo]):
        self._songs = songs
        self._groups: list[DuplicateGroup] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def find_duplicates(self, threshold: int = _SIMILARITY_THRESHOLD) -> list[DuplicateGroup]:
        """
        Cluster songs by fuzzy artist+title similarity.

        Args:
            threshold: Similarity score [0–100] above which two songs are
                       considered duplicates.  Default = 85.

        Returns:
            List of DuplicateGroup objects with 2+ members.
        """
        # Build clusters keyed by canonical "artist|title"
        clusters: dict[str, list[SongInfo]] = {}
        unmatched: list[SongInfo] = list(self._songs)

        for song in unmatched:
            placed = False
            for key in clusters:
                ref_artist, ref_title = key.split('|', 1)
                artist_sim = _similarity(song.artist, ref_artist)
                title_sim = _similarity(song.name, ref_title)
                if artist_sim >= threshold and title_sim >= threshold:
                    clusters[key].append(song)
                    placed = True
                    break
            if not placed:
                clusters[_song_key(song)] = [song]

        self._groups = [
            DuplicateGroup(songs)
            for songs in clusters.values()
            if len(songs) >= 2
        ]

        log.info(
            f"Found {len(self._groups)} duplicate groups "
            f"out of {len(self._songs)} songs"
        )
        return self._groups

    def write_report(self, output_path: str) -> None:
        """Write the duplicate report as a JSON file."""
        if not self._groups:
            log.warning("No duplicate groups found yet – call find_duplicates() first")
            return
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        payload = {
            'total_duplicates': sum(len(g.songs) - 1 for g in self._groups),
            'groups': [g.to_json() for g in self._groups],
        }
        with open(output_path, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, indent=4, ensure_ascii=False)
        log.info(f"Duplicate report written to {output_path}")

    @property
    def groups(self) -> list[DuplicateGroup]:
        return self._groups
