import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import match_openalex_papers as m  # noqa: E402
import normalize as n  # noqa: E402


class TitleKeyTest(unittest.TestCase):
    def test_list_titles_without_hyphens_match_openalex_titles(self):
        # the school's list drops punctuation (data README 4.6): "AvianInspired"
        self.assertEqual(m.key('AvianInspired Claws for Perching'), m.key('Avian-Inspired Claws for <i>Perching</i>'))

    def test_only_english_titles_are_compared(self):
        self.assertTrue(m.english('Single-Beam Acoustic Tweezers for Cell Biology'))
        self.assertFalse(m.english('초음파 트랜스듀서 설계에 관한 연구'))

    def test_short_and_duplicate_titles_are_dropped(self):
        src = {'professor_papers': [{'title': 'Editorial note for the issue', 'year': 2020},
                                    {'title': 'Deep Learning for Ultrasound Imaging Systems', 'year': 2021},
                                    {'title': 'Deep learning for ultrasound imaging systems.', 'year': 0}]}
        listed = m.db_titles(src)
        self.assertEqual(len(listed), 2)
        self.assertEqual(listed[m.key('Deep Learning for Ultrasound Imaging Systems')]['year'], 2021)


class VerdictTest(unittest.TestCase):
    def test_verdicts(self):
        self.assertEqual(m.verdict(0, 0, 50), 'empty')
        self.assertEqual(m.verdict(60, 114, 61), 'confirmed')   # 고제성: few POSTECH affiliations, own list matches
        self.assertEqual(m.verdict(1, 4, 3), 'confirmed')      # short list: one of three is enough
        self.assertEqual(m.verdict(1, 152, 309), 'weak')        # 이병주: one of 309
        self.assertEqual(m.verdict(0, 40, 30), 'no_match')
        self.assertEqual(m.verdict(0, 40, 2), 'unverifiable')


class OverrideTest(unittest.TestCase):
    def test_openalex_ids_prefer_the_override(self):
        review = {'openalex_author_ids': ['A1', 'A2']}
        self.assertEqual(n.openalex_ids(review, {}), ['A1', 'A2'])
        self.assertEqual(n.openalex_ids(review, {'openalex_author_ids': ['A3']}), ['A3'])
        self.assertEqual(n.openalex_ids({'openalex_author_ids': None}, {}), [])


if __name__ == '__main__':
    unittest.main()
