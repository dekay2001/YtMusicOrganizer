import unittest

from assertpy import assert_that

from ytm.organizer import SongInfo
from ytm.enrichment import Enricher


class TestEnricher(unittest.TestCase):
    """Tests for Enricher using manually injected doubles."""

    def setUp(self):
        # Create an Enricher with no Last.fm key and no cache file
        self.enricher = Enricher(lastfm_api_key=None, cache_path='/tmp/test_enrichment_cache.json')

    def test_enrich_applies_cached_year(self):
        song = SongInfo(name='California Love', artist='2Pac', album='All Eyez On Me')
        self.enricher._cache['2pac|california love'] = {'year': '1996', 'tags': ['west coast']}
        self.enricher.enrich([song])
        assert_that(song.year).is_equal_to('1996')
        assert_that(song.tags).contains('west coast')

    def test_enrich_applies_cached_tags(self):
        song = SongInfo(name='Lose Yourself', artist='Eminem', album='8 Mile')
        self.enricher._cache['eminem|lose yourself'] = {'tags': ['hip hop', 'rap'], 'year': '2002'}
        self.enricher.enrich([song])
        assert_that(song.tags).contains('hip hop')
        assert_that(song.tags).contains('rap')

    def test_enrich_applies_cached_corrected_year_to_compilation_song(self):
        # Compilation song has wrong year 2002; cache has the enriched original year
        song = SongInfo(name='(You\'re The) Devil In Disguise', artist='Elvis Presley',
                        album='ELV1S: 30 #1 Hits', year='2002')
        self.enricher._cache["elvis presley|(you're the) devil in disguise"] = {
            'year': '1963', 'tags': ['rock and roll']}
        self.enricher.enrich([song])
        assert_that(song.year).is_equal_to('1963')
        assert_that(song.tags).contains('rock and roll')

    def test_enrich_preserves_year_when_cache_has_later_year(self):
        # Song has correct year; a later cache year should NOT override it
        song = SongInfo(name='Lose Yourself', artist='Eminem', album='8 Mile', year='2002')
        self.enricher._cache['eminem|lose yourself'] = {'year': '2005', 'tags': []}
        self.enricher.enrich([song])
        assert_that(song.year).is_equal_to('2002')

    def test_cache_key_is_lowercase_artist_pipe_name(self):
        song = SongInfo(name='BOhemian Rhapsody', artist='QUEEN', album='A Night at the Opera')
        key = Enricher._key(song)
        assert_that(key).is_equal_to('queen|bohemian rhapsody')

    def test_apply_cache_fills_year(self):
        song = SongInfo(name='Song', artist='Artist', album='Album')
        Enricher._apply_cache(song, {'year': '1975', 'tags': ['classic rock']})
        assert_that(song.year).is_equal_to('1975')
        assert_that(song.tags).contains('classic rock')

    def test_apply_cache_overrides_year_with_earlier_cached_year(self):
        # A compilation song has wrong year 2002; cache has the real original year
        song = SongInfo(name='Devil in Disguise', artist='Elvis Presley',
                        album='ELV1S: 30 #1 Hits', year='2002')
        Enricher._apply_cache(song, {'year': '1963'})
        assert_that(song.year).is_equal_to('1963')

    def test_apply_cache_does_not_override_year_with_later_cached_year(self):
        # Song already has the correct year; cache accidently has a later incorrect value
        song = SongInfo(name='Lose Yourself', artist='Eminem', album='8 Mile', year='2002')
        Enricher._apply_cache(song, {'year': '2005'})
        assert_that(song.year).is_equal_to('2002')

    def test_lastfm_disabled_when_no_key(self):
        enricher = Enricher(lastfm_api_key=None, cache_path='/tmp/none.json')
        assert_that(enricher._lastfm).is_none()

    def test_enrich_returns_songs_list(self):
        songs = [
            SongInfo('Song A', 'Artist A', 'Album A'),
            SongInfo('Song B', 'Artist B', 'Album B'),
        ]
        result = self.enricher.enrich(songs)
        assert_that(result).is_length(2)
        assert_that(result[0]).is_instance_of(SongInfo)

    # ------------------------------------------------------------------
    # Tests for compilation album detection
    # ------------------------------------------------------------------

    def test_is_compilation_album_true_for_greatest_hits(self):
        song = SongInfo(name='Song', artist='Artist', album='Greatest Hits Vol. 1')
        assert_that(Enricher._is_compilation_album(song)).is_true()

    def test_is_compilation_album_true_for_best_of(self):
        song = SongInfo(name='Song', artist='Artist', album='The Best of Elton John')
        assert_that(Enricher._is_compilation_album(song)).is_true()

    def test_is_compilation_album_true_for_30_no1_hits(self):
        song = SongInfo(name='Song', artist='Elvis Presley', album='ELV1S: 30 #1 Hits')
        assert_that(Enricher._is_compilation_album(song)).is_true()

    def test_is_compilation_album_true_for_live(self):
        song = SongInfo(name='Song', artist='Elvis Presley', album='Elvis Live')
        assert_that(Enricher._is_compilation_album(song)).is_true()

    def test_is_compilation_album_true_for_rancho_texicano(self):
        song = SongInfo(name='Sharp Dressed Man', artist='ZZ Top',
                        album='Rancho Texicano: The Very Best of ZZ Top')
        assert_that(Enricher._is_compilation_album(song)).is_true()

    def test_is_compilation_album_false_for_original_studio_album(self):
        song = SongInfo(name='Hold the Line', artist='Toto', album='Toto')
        assert_that(Enricher._is_compilation_album(song)).is_false()

    def test_is_compilation_album_false_for_regular_album(self):
        song = SongInfo(name='Juicy', artist='Notorious B.I.G.', album='Ready to Die')
        assert_that(Enricher._is_compilation_album(song)).is_false()

    def test_is_compilation_album_false_when_no_album(self):
        song = SongInfo(name='Song', artist='Artist', album=None)
        assert_that(Enricher._is_compilation_album(song)).is_false()


if __name__ == '__main__':
    unittest.main()
