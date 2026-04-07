import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from assertpy import assert_that

from ytm.organizer import SongInfo


class TestLocalScanner(unittest.TestCase):
    """Tests for LocalScanner using a mock mutagen backend."""

    def _make_scanner(self, root='/fake/root'):
        from ytm.local_scanner import LocalScanner
        scanner = LocalScanner(root)
        return scanner

    def test_scanner_accepts_single_path(self):
        from ytm.local_scanner import LocalScanner
        scanner = LocalScanner('/some/path')
        assert_that(scanner._roots).is_length(1)

    def test_scanner_accepts_list_of_paths(self):
        from ytm.local_scanner import LocalScanner
        scanner = LocalScanner(['/path/a', '/path/b'])
        assert_that(scanner._roots).is_length(2)

    def test_song_produced_from_tagged_mp3(self):
        from ytm.local_scanner import LocalScanner
        scanner = LocalScanner('/fake/root')
        song = scanner._read_mp3_from_tags(
            path=Path('/fake/root/Eminem/The Eminem Show/Without Me.mp3'),
            name='Without Me',
            artist='Eminem',
            album='The Eminem Show',
            year='2002',
            genres=['Hip-Hop'],
            bitrate=320,
            duration=290.4,
        )
        assert_that(song).is_instance_of(SongInfo)
        assert_that(song.name).is_equal_to('Without Me')
        assert_that(song.artist).is_equal_to('Eminem')
        assert_that(song.year).is_equal_to('2002')
        assert_that(song.source).is_equal_to('local')
        assert_that(song.bitrate).is_equal_to(320)
        assert_that(song.genres).contains('Hip-Hop')

    def test_missing_root_is_skipped_gracefully(self):
        from ytm.local_scanner import LocalScanner
        scanner = LocalScanner('/does/not/exist/anywhere')
        songs = scanner.scan()
        assert_that(songs).is_empty()

    def test_artist_inferred_from_path_when_tags_missing(self):
        from ytm.local_scanner import LocalScanner
        scanner = LocalScanner('/music')
        # Path structure: /music/<artist>/<album>/<track>.mp3 → parts[-3] = artist
        artist = scanner._artist_from_path(
            Path('/music/2Pac/All Eyez On Me/California Love.mp3')
        )
        assert_that(artist).is_equal_to('2Pac')

    def test_album_inferred_from_parent_dir(self):
        from ytm.local_scanner import LocalScanner
        scanner = LocalScanner('/music')
        album = scanner._album_from_path(
            Path('/music/Eminem/The Slim Shady LP/My Name Is.mp3')
        )
        assert_that(album).is_equal_to('The Slim Shady LP')

    def test_year_truncated_to_four_digits(self):
        """mutagen may return full dates like '2002-05-26' — truncate to year."""
        from ytm.local_scanner import LocalScanner
        scanner = LocalScanner('/music')
        song = scanner._read_mp3_from_tags(
            path=Path('/music/artist/album/track.mp3'),
            name='Track',
            artist='Artist',
            album='Album',
            year='2002-05-26',
            genres=[],
            bitrate=128,
            duration=180.0,
        )
        assert_that(song.year).is_equal_to('2002')


class TestLocalScannerHelpers(unittest.TestCase):
    """Unit tests for internal normalization helpers."""

    def test_normalize_strips_whitespace(self):
        from ytm.local_scanner import LocalScanner
        scanner = LocalScanner('/root')
        result = scanner._tag({'TIT2': _FakeFrame('  My Song  ')}, 'TIT2')
        assert_that(result).is_equal_to('My Song')

    def test_tag_returns_none_for_missing_frame(self):
        from ytm.local_scanner import LocalScanner
        result = LocalScanner._tag({}, 'TIT2')
        assert_that(result).is_none()


class _FakeFrame:
    def __init__(self, value):
        self.text = [value]


if __name__ == '__main__':
    unittest.main()
