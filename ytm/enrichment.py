"""
Metadata enrichment service.

Queries MusicBrainz (no API key required, 1 req/sec limit) and Last.fm
(requires LASTFM_API_KEY in .env or environment) to add genres, mood tags,
release years, and similar-artist data to SongInfo objects.

Results are cached in a local JSON file to avoid redundant API calls.

Usage:
    from ytm.enrichment import Enricher

    enricher = Enricher(lastfm_api_key="YOUR_KEY")  # or reads from env
    songs = enricher.enrich(songs)
    enricher.save_cache()
"""
import json
import logging
import os
import time
from pathlib import Path
from typing import Optional

from ytm.organizer import SongInfo

log = logging.getLogger(__name__)

# Optional dependencies – imported lazily so the rest of the app still works
# if a user hasn't installed them yet.
try:
    import musicbrainzngs as mb
    mb.set_useragent("YtMusicOrganizer", "1.0", "https://github.com/dekay2001/YtMusicOrganizer")
    _MB_AVAILABLE = True
except ImportError:
    _MB_AVAILABLE = False
    log.warning("musicbrainzngs not installed – MusicBrainz enrichment disabled")

try:
    import pylast
    _PYLAST_AVAILABLE = True
except ImportError:
    _PYLAST_AVAILABLE = False
    log.warning("pylast not installed – Last.fm enrichment disabled")


DEFAULT_CACHE_PATH = "my_data_files/enrichment_cache.json"
_MB_RATE_LIMIT = 1.1   # seconds between MusicBrainz requests
_LFM_RATE_LIMIT = 0.25  # Last.fm is more permissive

# Album name hints that suggest the stored year is a compilation/reissue year,
# not the year the song was originally recorded.
_COMPILATION_ALBUM_HINTS = frozenset([
    'greatest hits', 'best of', 'gold records', 'the collection',
    'the definitive', 'anthology', 'legacy', 'platinum', 'essential',
    'ultimate', 'number ones', '#1s', '#1 hits', 'live', 'in concert',
    'at the', 'rancho texicano', 'elv1s',
])


class Enricher:
    """Enriches SongInfo objects with genre, mood, and similar-artist data."""

    def __init__(self, lastfm_api_key: Optional[str] = None,
                 lastfm_api_secret: Optional[str] = None,
                 cache_path: str = DEFAULT_CACHE_PATH):
        self._cache_path = Path(cache_path)
        self._cache: dict = self._load_cache()
        self._lastfm = self._init_lastfm(lastfm_api_key, lastfm_api_secret)
        self._last_mb_call = 0.0
        self._last_lfm_call = 0.0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def enrich(self, songs: list[SongInfo]) -> list[SongInfo]:
        """Enrich a list of SongInfo objects in-place and return them."""
        for song in songs:
            cache_key = self._key(song)
            if cache_key in self._cache:
                self._apply_cache(song, self._cache[cache_key])
                continue

            enriched = {}
            # Look up original year if: no year stored, OR the stored year comes
            # from a compilation/live album (which reflects the reissue date, not
            # the original recording year).
            if _MB_AVAILABLE and (not song.year or self._is_compilation_album(song)):
                year = self._mb_lookup_year(song)
                if year:
                    enriched['year'] = year
                    song.year = year

            if _PYLAST_AVAILABLE and self._lastfm:
                tags, similar = self._lfm_lookup(song)
                if tags:
                    enriched['tags'] = tags
                    song.tags = tags
                if similar:
                    enriched['similar_artists'] = similar

            if enriched:
                self._cache[cache_key] = enriched

        return songs

    def save_cache(self) -> None:
        """Persist the enrichment cache to disk."""
        self._cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._cache_path, 'w', encoding='utf-8') as fh:
            json.dump(self._cache, fh, indent=4, ensure_ascii=False)
        log.info(f"Enrichment cache saved to {self._cache_path}")

    # ------------------------------------------------------------------
    # MusicBrainz
    # ------------------------------------------------------------------

    def _mb_lookup_year(self, song: SongInfo) -> Optional[str]:
        """Return the earliest original-release year from MusicBrainz.

        Searches the top 5 matching recordings and returns the minimum release
        year found across all their releases.  The original studio release
        always predates any reissue or compilation, so the minimum year is
        reliably the year of original release.
        """
        self._mb_rate_limit()
        try:
            result = mb.search_recordings(
                recording=song.name,
                artist=song.artist,
                limit=5,
            )
            recordings = result.get('recording-list', [])

            min_year: Optional[str] = None
            for recording in recordings:
                for release in recording.get('release-list', []):
                    date = release.get('date', '')
                    if not date or len(date) < 4:
                        continue
                    year = date[:4]
                    if min_year is None or year < min_year:
                        min_year = year

            if min_year:
                log.info(
                    f"MusicBrainz year {min_year} for '{song.name}' by {song.artist}"
                )
            return min_year

        except Exception as exc:
            log.debug(f"MusicBrainz lookup failed for {song.name}: {exc}")
        return None

    def _mb_rate_limit(self):
        elapsed = time.monotonic() - self._last_mb_call
        if elapsed < _MB_RATE_LIMIT:
            time.sleep(_MB_RATE_LIMIT - elapsed)
        self._last_mb_call = time.monotonic()

    @staticmethod
    def _is_compilation_album(song: SongInfo) -> bool:
        """Return True when the song's album name suggests a compilation/live record."""
        if not song.album:
            return False
        album_lower = song.album.lower()
        return any(hint in album_lower for hint in _COMPILATION_ALBUM_HINTS)

    # ------------------------------------------------------------------
    # Last.fm
    # ------------------------------------------------------------------

    def _lfm_lookup(self, song: SongInfo) -> tuple[list, list]:
        tags: list[str] = []
        similar: list[str] = []
        self._lfm_rate_limit()
        try:
            track = self._lastfm.get_track(song.artist, song.name)
            top_tags = track.get_top_tags(limit=10)
            tags = [t.item.name.lower() for t in top_tags if t.item]
        except Exception as exc:
            log.debug(f"Last.fm track lookup failed for {song.name}: {exc}")

        self._lfm_rate_limit()
        try:
            artist = self._lastfm.get_artist(song.artist)
            sim_artists = artist.get_similar(limit=5)
            similar = [a.item.name for a in sim_artists if a.item]
        except Exception as exc:
            log.debug(f"Last.fm artist lookup failed for {song.artist}: {exc}")

        return tags, similar

    def _lfm_rate_limit(self):
        elapsed = time.monotonic() - self._last_lfm_call
        if elapsed < _LFM_RATE_LIMIT:
            time.sleep(_LFM_RATE_LIMIT - elapsed)
        self._last_lfm_call = time.monotonic()

    def _init_lastfm(self, api_key, api_secret):
        if not _PYLAST_AVAILABLE:
            return None
        key = api_key or os.environ.get('LASTFM_API_KEY')
        secret = api_secret or os.environ.get('LASTFM_API_SECRET', '')
        if not key:
            log.warning(
                "LASTFM_API_KEY not set – Last.fm enrichment disabled. "
                "Register for a free key at https://www.last.fm/api"
            )
            return None
        try:
            return pylast.LastFMNetwork(api_key=key, api_secret=secret)
        except Exception as exc:
            log.warning(f"Last.fm init failed: {exc}")
            return None

    # ------------------------------------------------------------------
    # Cache helpers
    # ------------------------------------------------------------------

    def _load_cache(self) -> dict:
        if self._cache_path.exists():
            try:
                with open(self._cache_path, encoding='utf-8') as fh:
                    data = json.load(fh)
                    log.info(f"Loaded {len(data)} cached enrichment entries")
                    return data
            except Exception as exc:
                log.warning(f"Could not load enrichment cache: {exc}")
        return {}

    @staticmethod
    def _key(song: SongInfo) -> str:
        return f"{song.artist.lower()}|{song.name.lower()}"

    @staticmethod
    def _apply_cache(song: SongInfo, cached: dict) -> None:
        if cached.get('year'):
            # Apply cached year if it is earlier than (or replaces) the stored
            # year.  The cache always stores the result of enrichment look-ups,
            # so an earlier cached year is a more accurate original release year.
            if not song.year or cached['year'] < song.year:
                song.year = cached['year']
        if not song.tags and cached.get('tags'):
            song.tags = cached['tags']
