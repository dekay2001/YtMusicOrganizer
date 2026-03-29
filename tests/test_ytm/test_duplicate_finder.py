import unittest

from assertpy import assert_that

from ytm.organizer import SongInfo
from ytm.duplicate_finder import DuplicateFinder, DuplicateGroup, _normalize, _similarity


class TestNormalize(unittest.TestCase):
    def test_lowercases_text(self):
        assert_that(_normalize('HELLO')).is_equal_to('hello')

    def test_strips_feat_suffix(self):
        assert_that(_normalize('California Love feat. Dr. Dre')).is_equal_to('california love')

    def test_strips_feat_in_parentheses(self):
        assert_that(_normalize('Lose Yourself (feat. Eminem)')).is_equal_to('lose yourself')

    def test_strips_punctuation(self):
        assert_that(_normalize("Don't Stop")).is_equal_to('dont stop')

    def test_normalizes_whitespace(self):
        assert_that(_normalize('hello   world')).is_equal_to('hello world')


class TestSimilarity(unittest.TestCase):
    def test_identical_strings_score_100(self):
        assert_that(_similarity('eminem', 'eminem')).is_equal_to(100)

    def test_empty_strings_score_0(self):
        assert_that(_similarity('', '')).is_equal_to(0)

    def test_completely_different_strings_score_low(self):
        score = _similarity('zzzzz', 'aaaaa')
        assert_that(score).is_less_than(20)

    def test_similar_strings_score_high(self):
        score = _similarity('california love', 'california love (feat dr dre)')
        assert_that(score).is_greater_than(60)


class TestDuplicateFinder(unittest.TestCase):
    def setUp(self):
        self.eminem_sd = SongInfo(
            'Lose Yourself', 'Eminem', '8 Mile',
            year='2002', file_path='/sd/Eminem/Lose Yourself.mp3', bitrate=192, source='local'
        )
        self.eminem_download = SongInfo(
            'Lose Yourself', 'Eminem', '8 Mile',
            year='2002', file_path='/downloads/Eminem/Lose Yourself.mp3', bitrate=320, source='local'
        )
        self.post_malone_sd = SongInfo(
            "Rockstar", 'Post Malone', 'beerbongs & bentleys',
            year='2018', file_path='/sd/Post Malone/rockstar.mp3', bitrate=256, source='local'
        )
        self.post_malone_ytm = SongInfo(
            "rockstar", 'Post Malone', 'beerbongs & bentleys',
            year='2018', file_path=None, bitrate=None, source='ytmusic'
        )

    def test_finds_exact_duplicate(self):
        finder = DuplicateFinder([self.eminem_sd, self.eminem_download])
        groups = finder.find_duplicates()
        assert_that(groups).is_length(1)
        assert_that(groups[0].songs).is_length(2)

    def test_recommends_highest_bitrate_copy(self):
        finder = DuplicateFinder([self.eminem_sd, self.eminem_download])
        groups = finder.find_duplicates()
        assert_that(groups[0].recommended.bitrate).is_equal_to(320)
        assert_that(groups[0].recommended.file_path).is_equal_to(
            '/downloads/Eminem/Lose Yourself.mp3'
        )

    def test_finds_fuzzy_duplicate_across_sources(self):
        finder = DuplicateFinder([self.post_malone_sd, self.post_malone_ytm])
        groups = finder.find_duplicates(threshold=85)
        assert_that(groups).is_length(1)

    def test_no_duplicates_for_distinct_songs(self):
        finder = DuplicateFinder([self.eminem_sd, self.post_malone_sd])
        groups = finder.find_duplicates()
        assert_that(groups).is_empty()

    def test_groups_property_matches_find_result(self):
        finder = DuplicateFinder([self.eminem_sd, self.eminem_download])
        groups = finder.find_duplicates()
        assert_that(finder.groups).is_equal_to(groups)

    def test_to_json_marks_keep_flag(self):
        finder = DuplicateFinder([self.eminem_sd, self.eminem_download])
        groups = finder.find_duplicates()
        group_json = groups[0].to_json()
        keep_copies = [c for c in group_json['copies'] if c['keep']]
        remove_copies = [c for c in group_json['copies'] if not c['keep']]
        assert_that(keep_copies).is_length(1)
        assert_that(remove_copies).is_length(1)
        assert_that(keep_copies[0]['bitrate']).is_equal_to(320)

    def test_to_json_includes_count(self):
        finder = DuplicateFinder([self.eminem_sd, self.eminem_download])
        groups = finder.find_duplicates()
        assert_that(groups[0].to_json()['count']).is_equal_to(2)


if __name__ == '__main__':
    unittest.main()
