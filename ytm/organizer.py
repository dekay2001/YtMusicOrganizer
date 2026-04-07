"""
Music library organizer for YouTube Music uploads and local MP3 files.
"""
import collections
import logging
import json

from dataclasses import dataclass, field
from typing import Optional


def get_song_uploads(ytmusic):
    logging.basicConfig(level=logging.INFO)
    return SongUploads(ytmusic)


class SongUploads:
    """Retrieves and manages songs from YouTube Music uploads."""

    def __init__(self, ytmusic):
        self._ytmusic = ytmusic
        self._songs = None

    def get_songs(self):
        logging.info('Retrieving uploads...')
        self._songs = self._ytm_lookup_songs() if not self._songs else self._songs
        return self._songs

    def songs_by_year(self):
        songs = self.get_songs()
        songs_by_year = collections.OrderedDict()
        for song in songs:
            year = song.year or 'unknown'
            songs_by_year.setdefault(year, []).append(song)
        return songs_by_year

    def songs_by_decade(self):
        songs = self.get_songs()
        by_decade = collections.OrderedDict()
        for song in songs:
            decade = song.decade or 'unknown'
            by_decade.setdefault(decade, []).append(song)
        return by_decade

    def read_songs_info(self, reader=None):
        data = reader.read()
        self._songs = [SongInfo(**song) for song in data.get('songs')]
        return self._songs

    def write_songs_info(self, file_name, writer=None, lookup_year=False):
        writer = writer or _Writer()
        songs = self.get_songs()
        if lookup_year:
            self._add_year_to(songs)
        serialized = [song.to_json() for song in songs]
        writer.write(file_name, {'songs': serialized})
        return songs

    def create_playlist(self, title, description='', song_ids=None):
        """Create a YouTube Music playlist and optionally populate it."""
        playlist_id = self._ytmusic.create_playlist(title, description)
        if song_ids:
            self._ytmusic.add_playlist_items(playlist_id, song_ids)
        logging.info(f"Created playlist '{title}' with id {playlist_id}")
        return playlist_id

    def search_songs(self, query, limit=10):
        """Search YouTube Music for songs matching the query."""
        results = self._ytmusic.search(query, filter='songs', limit=limit)
        logging.info(f"Search '{query}' returned {len(results)} results")
        return results

    def _ytm_lookup_songs(self):
        upload_data = self._ytmusic.get_library_upload_songs(limit=None)
        songs = [self._create_song(upload) for upload in upload_data]
        logging.info(f'Found {len(songs)} uploads')
        return songs

    def _create_song(self, upload):
        title = upload.get('title')
        artists_info = upload.get('artists', [])
        artist = artists_info[0].get('name') if artists_info else ''
        album_info = upload.get('album', {})
        album = album_info.get('name') if album_info else ''
        return SongInfo.from_ytmusic(title, artist, album)

    def _add_year_to(self, songs):
        for song in songs:
            song.lookup_year(self._ytmusic)


@dataclass
class SongInfo:
    """Represents a song from any source (YouTube Music or local file)."""

    name: str
    artist: str
    album: str
    year: Optional[str] = None
    genres: list = field(default_factory=list)
    tags: list = field(default_factory=list)
    file_path: Optional[str] = None
    bitrate: Optional[int] = None
    duration: Optional[float] = None
    source: str = 'unknown'

    def __init__(self, name, artist, album, year=None, genres=None, tags=None,
                 file_path=None, bitrate=None, duration=None, source='unknown'):
        self.name = name
        self.artist = artist
        self.album = album
        self.year = year
        self.genres = genres or []
        self.tags = tags or []
        self.file_path = file_path
        self.bitrate = bitrate
        self.duration = duration
        self.source = source

    @classmethod
    def from_ytmusic(cls, name, artist, album, year=None):
        return cls(name=name, artist=artist, album=album, year=year, source='ytmusic')

    @classmethod
    def from_local_file(cls, name, artist, album, year=None, file_path=None,
                        bitrate=None, duration=None, genres=None):
        return cls(name=name, artist=artist, album=album, year=year,
                   file_path=file_path, bitrate=bitrate, duration=duration,
                   genres=genres or [], source='local')

    @property
    def decade(self):
        """Return the decade string (e.g. '1990s') or None if year is unknown."""
        if not self.year:
            return None
        try:
            y = int(self.year)
            return f"{(y // 10) * 10}s"
        except (ValueError, TypeError):
            return None

    def lookup_year(self, test_client=None):
        client = test_client
        if client is None:
            logging.warning(f'No client provided for year lookup of {self.name}')
            return None
        results = client.search(f"{self.artist} {self.album}", filter='albums', limit=1)
        self._add_year(results)
        if self.year:
            return self.year
        logging.warning(f'No year found for {self.name} {self.artist} {self.album}')
        return None

    def to_json(self):
        return {
            'name': self.name,
            'artist': self.artist,
            'album': self.album,
            'year': self.year,
            'genres': self.genres,
            'tags': self.tags,
            'file_path': self.file_path,
            'bitrate': self.bitrate,
            'duration': self.duration,
            'source': self.source,
        }

    def _add_year(self, results):
        for result in results:
            if result.get('resultType') == 'album':
                self.year = result.get('year')
                logging.info(f'Found year {self.year} for {self.name} {self.artist} {self.album}')
                if self.year:
                    return

    def __str__(self):
        return f"{self.name} by {self.artist} on {self.album} ({self.year})"


class _Reader:
    def read(self, file):
        with self._open(file) as f:
            return self._json_load(f)

    def _open(self, file):
        return open(file)

    def _json_load(self, file):
        return json.load(file)


class _Writer:
    def write(self, file, data):
        with self._open(file, mode='w') as f:
            self._json_dump(data, f, indent=4)

    def _open(self, file, mode='w'):
        return open(file, mode)

    def _json_dump(self, data, file, indent=None):
        json.dump(data, file, indent=indent)