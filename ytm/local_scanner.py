"""
Local MP3 library scanner.

Walks a directory tree, reads ID3 tags via mutagen, and produces a list of
SongInfo objects compatible with the rest of the YtMusicOrganizer pipeline.

Usage:
    from ytm.local_scanner import LocalScanner

    scanner = LocalScanner(r"C:\\Users\\dekay\\Music\\SD Card Backup")
    songs = scanner.scan()
    scanner.write_catalog("my_data_files/local_catalog.json")
"""
import json
import logging
import os
from pathlib import Path
from typing import Optional

from ytm.organizer import SongInfo

log = logging.getLogger(__name__)

# mutagen is an optional dependency; fail gracefully at import time
try:
    from mutagen.mp3 import MP3
    from mutagen.id3 import ID3, ID3NoHeaderError
    _MUTAGEN_AVAILABLE = True
except ImportError:  # pragma: no cover
    _MUTAGEN_AVAILABLE = False
    log.warning("mutagen is not installed – install it with: pip install mutagen")


class LocalScanner:
    """Scans a music directory tree and returns SongInfo objects for each MP3."""

    SUPPORTED_EXTENSIONS = {'.mp3'}

    def __init__(self, root_dirs):
        """
        Args:
            root_dirs: A single path string/Path, or a list of paths to scan.
        """
        if isinstance(root_dirs, (str, Path)):
            root_dirs = [root_dirs]
        self._roots = [Path(d) for d in root_dirs]
        self._songs: list[SongInfo] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def scan(self) -> list[SongInfo]:
        """Walk all root directories and build a catalog of songs."""
        if not _MUTAGEN_AVAILABLE:
            raise RuntimeError(
                "mutagen is required for local scanning. "
                "Install it with: pip install mutagen"
            )
        self._songs = []
        for root in self._roots:
            if not root.exists():
                log.warning(f"Skipping missing directory: {root}")
                continue
            log.info(f"Scanning {root} ...")
            for dirpath, _dirnames, filenames in os.walk(root):
                for fname in filenames:
                    if Path(fname).suffix.lower() in self.SUPPORTED_EXTENSIONS:
                        full_path = Path(dirpath) / fname
                        song = self._read_mp3(full_path)
                        if song:
                            self._songs.append(song)

        log.info(f"Scan complete – found {len(self._songs)} tracks")
        return self._songs

    def write_catalog(self, output_path: str) -> None:
        """Persist the scanned catalog as JSON."""
        if not self._songs:
            log.warning("No songs scanned yet – call scan() first")
            return
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        payload = {'songs': [s.to_json() for s in self._songs]}
        with open(output_path, 'w', encoding='utf-8') as fh:
            json.dump(payload, fh, indent=4, ensure_ascii=False)
        log.info(f"Catalog written to {output_path}")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _read_mp3(self, path: Path) -> Optional[SongInfo]:
        try:
            audio = MP3(str(path))
            tags = self._load_tags(path)
            name = self._tag(tags, 'TIT2') or path.stem
            artist = self._tag(tags, 'TPE1') or self._artist_from_path(path)
            album = self._tag(tags, 'TALB') or self._album_from_path(path)
            year = self._tag(tags, 'TDRC') or self._tag(tags, 'TYER')
            genres = self._tag_list(tags, 'TCON')
            bitrate = int(audio.info.bitrate / 1000) if audio.info else None
            duration = round(audio.info.length, 2) if audio.info else None
            return self._read_mp3_from_tags(
                path=path,
                name=str(name),
                artist=str(artist),
                album=str(album),
                year=str(year) if year else None,
                genres=[str(g) for g in genres],
                bitrate=bitrate,
                duration=duration,
            )
        except Exception as exc:
            log.debug(f"Could not read {path}: {exc}")
            return None

    def _read_mp3_from_tags(self, path: Path, name: str, artist: str, album: str,
                             year: Optional[str], genres: list, bitrate: Optional[int],
                             duration: Optional[float]) -> SongInfo:
        """Build a SongInfo from pre-parsed tag values (also used in tests)."""
        # Normalize year – mutagen may return a full date like "1998-01-01"
        if year and len(str(year)) > 4:
            year = str(year)[:4]
        return SongInfo.from_local_file(
            name=name,
            artist=artist,
            album=album,
            year=year,
            file_path=str(path),
            bitrate=bitrate,
            duration=duration,
            genres=genres,
        )

    def _load_tags(self, path: Path):
        try:
            return ID3(str(path))
        except ID3NoHeaderError:
            return {}

    @staticmethod
    def _tag(tags, frame_id: str) -> Optional[str]:
        frame = tags.get(frame_id)
        if frame is None:
            return None
        text = frame.text[0] if hasattr(frame, 'text') and frame.text else str(frame)
        return str(text).strip() or None

    @staticmethod
    def _tag_list(tags, frame_id: str) -> list:
        frame = tags.get(frame_id)
        if frame is None:
            return []
        return [str(g).strip() for g in (frame.text if hasattr(frame, 'text') else [str(frame)])]

    @staticmethod
    def _artist_from_path(path: Path) -> str:
        """Infer artist from directory structure (artist/album/track.mp3)."""
        parts = path.parts
        if len(parts) >= 3:
            return parts[-3]
        return 'Unknown'

    @staticmethod
    def _album_from_path(path: Path) -> str:
        """Infer album from parent directory when tags are missing."""
        return path.parent.name or 'Unknown'
