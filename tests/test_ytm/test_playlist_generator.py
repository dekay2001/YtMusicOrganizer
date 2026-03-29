import unittest

from assertpy import assert_that

from ytm.organizer import SongInfo
from ytm.playlist_generator import PlaylistGenerator, Playlist, MOOD_BUCKETS


def _song(name, artist, year=None, tags=None, genres=None):
    return SongInfo(
        name=name, artist=artist, album='Album',
        year=year, tags=tags or [], genres=genres or [],
    )


class TestPlaylist(unittest.TestCase):
    def test_to_json_contains_name_and_count(self):
        pl = Playlist('90s Throwback', 'Classic 90s', songs=[
            _song('Song A', 'Artist A'),
            _song('Song B', 'Artist B'),
        ])
        data = pl.to_json()
        assert_that(data['name']).is_equal_to('90s Throwback')
        assert_that(data['count']).is_equal_to(2)
        assert_that(data['songs']).is_length(2)

    def test_to_m3u_starts_with_header(self):
        pl = Playlist('My List', songs=[
            _song('Song', 'Artist'),
        ])
        m3u = pl.to_m3u()
        assert_that(m3u).starts_with('#EXTM3U')
        assert_that(m3u).contains('#PLAYLIST:My List')


class TestPlaylistGeneratorByEra(unittest.TestCase):
    def setUp(self):
        self.songs = [
            _song('Song 90a', 'Artist A', year='1994'),
            _song('Song 90b', 'Artist B', year='1998'),
            _song('Song 80s', 'Artist C', year='1985'),
            _song('Song 00s', 'Artist D', year='2005'),
            _song('No Year', 'Artist E'),
        ]
        self.gen = PlaylistGenerator(self.songs)

    def test_by_era_produces_playlists_per_decade(self):
        playlists = self.gen.by_era()
        names = [p.name for p in playlists]
        assert_that(names).contains('90s Throwback')
        assert_that(names).contains('80s Hits')
        assert_that(names).contains('2000s Vibes')

    def test_by_era_groups_songs_correctly(self):
        playlists = self.gen.by_era()
        nineties = next(p for p in playlists if '90s' in p.name)
        assert_that(nineties.songs).is_length(2)

    def test_by_era_includes_unknown_era_for_no_year_songs(self):
        playlists = self.gen.by_era()
        names = [p.name for p in playlists]
        assert_that(names).contains('Unknown Era')


class TestPlaylistGeneratorByMood(unittest.TestCase):
    def setUp(self):
        self.songs = [
            _song('Chill Song', 'Chill Artist', tags=['chill', 'mellow']),
            _song('Workout Song', 'Hype Artist', tags=['workout', 'energetic']),
            _song('Rap Song', 'Rap Artist', tags=['hip hop', 'rap']),
            _song('No Tags Song', 'Unknown Artist'),
        ]
        self.gen = PlaylistGenerator(self.songs)

    def test_by_mood_buckets_tagged_songs(self):
        playlists = self.gen.by_mood()
        names = [p.name for p in playlists]
        assert_that(names).contains('Chill & Relaxed')
        assert_that(names).contains('Workout & Energy')
        assert_that(names).contains('Hip-Hop / Rap')

    def test_by_mood_puts_untagged_in_uncategorized(self):
        playlists = self.gen.by_mood()
        names = [p.name for p in playlists]
        assert_that(names).contains('Uncategorized')

    def test_by_mood_chill_playlist_has_correct_songs(self):
        playlists = self.gen.by_mood()
        chill = next(p for p in playlists if p.name == 'Chill & Relaxed')
        song_names = [s.name for s in chill.songs]
        assert_that(song_names).contains('Chill Song')


class TestPlaylistGeneratorByArtistSimilarity(unittest.TestCase):
    def setUp(self):
        self.songs = [
            _song('Song 1', 'Artist A', genres=['hip-hop']),
            _song('Song 2', 'Artist B', genres=['hip-hop']),
            _song('Song 3', 'Artist C', genres=['hip-hop']),
            _song('Song 4', 'Artist D', genres=['rock']),
            _song('Song 5', 'Artist E', genres=['rock']),
            _song('Song 6', 'Artist F', genres=['rock']),
        ]
        self.gen = PlaylistGenerator(self.songs)

    def test_by_artist_similarity_groups_by_genre(self):
        playlists = self.gen.by_artist_similarity(min_songs=2)
        names = [p.name for p in playlists]
        assert_that(names).contains('Hip-Hop Mix')
        assert_that(names).contains('Rock Mix')

    def test_by_artist_similarity_respects_min_songs(self):
        playlists = self.gen.by_artist_similarity(min_songs=10)
        assert_that(playlists).is_empty()

    def test_by_artist_similarity_playlist_has_correct_count(self):
        playlists = self.gen.by_artist_similarity(min_songs=1)
        hip_hop = next(p for p in playlists if 'Hip-Hop' in p.name)
        assert_that(hip_hop.songs).is_length(3)


class TestPlaylistGeneratorAllPlaylists(unittest.TestCase):
    def test_all_playlists_combines_all_strategies(self):
        songs = [
            _song('Song', 'Artist', year='1994', tags=['hip hop'], genres=['hip-hop']),
        ]
        gen = PlaylistGenerator(songs)
        all_pl = gen.all_playlists()
        assert_that(len(all_pl)).is_greater_than(1)


if __name__ == '__main__':
    unittest.main()
