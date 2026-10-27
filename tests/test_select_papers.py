import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import select_papers as s  # noqa: E402


def paper(i, topic, year, lab_led=True, abstract=True, fwci=1.0, kind='article', cited=False, text=''):
    return {'openalex_id': f'W{i}', 'topic': topic, 'subfield': topic, 'year': year, 'date': f'{year}-01-{i % 28 + 1:02d}',
            'type': kind, 'lab_led': lab_led, 'abstract': 'x' if abstract else None, 'fwci': fwci,
            'cited_by_count': 0, 'cited_on_site': cited, 'reasons': [], '_stems': s.stems(text),
            'source_type': 'journal', 'versions': [], 'in_list': False, 'postech_affiliation': False,
            'is_corresponding': False, '_key': f'title{i}'}


class SelectTest(unittest.TestCase):
    def test_one_paper_topic_is_not_a_core_field(self):
        pool = [paper(i, 'Shells', 2020) for i in range(6)] + [paper(9, 'Activity recognition', 2021, fwci=9)]
        picked, meta = s.select(pool)
        self.assertEqual(meta['core_topics'], ['Shells'])
        self.assertNotIn('core', next(p for p in picked if p['openalex_id'] == 'W9')['reasons'])

    def test_cited_papers_come_first_without_a_year_limit(self):
        pool = [paper(1, 'A', 2012, cited=True)] + [paper(i, 'A', 2020) for i in range(2, 8)]
        picked, _ = s.select(pool)
        self.assertEqual(next(p for p in picked if p['openalex_id'] == 'W1')['reasons'][0], 'cited')

    def test_recent_and_emerging(self):
        pool = [paper(i, 'Old', 2020) for i in range(5)] + [paper(10, 'Old', 2025), paper(11, 'New', 2025)]
        picked = {p['openalex_id']: p['reasons'] for p in s.select(pool)[0]}
        self.assertNotIn('emerging', picked.get('W11', []))  # one paper in a new subfield is not a direction
        pool.append(paper(12, 'New', 2026))
        picked = {p['openalex_id']: p['reasons'] for p in s.select(pool)[0]}
        self.assertIn('emerging', picked['W12'])
        self.assertTrue(any('recent' in r for r in picked.values()))

    def test_few_lab_led_papers_use_all_authors(self):
        pool = [paper(i, 'Algebra', 2021, lab_led=False) for i in range(4)]
        picked, meta = s.select(pool)
        self.assertEqual(meta['basis'], 'all_authors')
        self.assertEqual(len(picked), 4)

    def test_other_topics_fill_before_the_cap_is_lifted(self):
        # B papers rank below every A paper, yet three of them get in before A fills the rest
        pool = [paper(i, 'A' if i < 30 else 'B', 2020, fwci=100 - i) for i in range(40)]
        picked, _ = s.select(pool)
        self.assertEqual(len(picked), 10)
        self.assertEqual(sum(p['topic'] == 'B' for p in picked), 3)

    def test_research_area_words_pick_a_paper(self):
        areas = s.area_words([{'name': 'Mechanical Instabilities', 'kind': 'area'}, {'name': '재생의학', 'kind': 'area'}])
        self.assertEqual(len(areas), 1)  # the Korean-only area cannot be matched against English papers
        pool = [paper(i, 'Propulsion', 2021, fwci=5) for i in range(6)]
        pool.append(paper(20, 'Neural nets', 2022, fwci=0.1, text='Mechanical instability of thin shells'))
        picked, meta = s.select(pool, areas)
        self.assertIn('area', next(p for p in picked if p['openalex_id'] == 'W20')['reasons'])
        self.assertEqual(meta['areas_matched'], ['Mechanical Instabilities'])


class VersionTest(unittest.TestCase):
    def test_versions_are_shown_once_without_carrying_anything_over(self):
        # D-19: the preprint's abstract and lab-led position stay with the preprint
        journal = paper(1, 'A', 2026, abstract=False, lab_led=False)
        preprint = dict(paper(2, 'A', 2025, lab_led=True), type='preprint', source_type='repository')
        journal['_key'] = preprint['_key'] = 'samepaper'
        merged = s.merge_versions([preprint, journal])
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]['openalex_id'], 'W1')  # the published version stays
        self.assertEqual(merged[0]['versions'], ['W2'])
        self.assertIsNone(merged[0]['abstract'])
        self.assertFalse(merged[0]['lab_led'])


class DescribeTest(unittest.TestCase):
    def test_author_position_comes_from_the_identified_author(self):
        # the profile-linked author is the first one, but the identity step found the professor last
        w = {'id': 'https://openalex.org/W1', 'title': 'A paper', 'type': 'article', 'publication_year': 2024,
             'authorships': [{'author_position': 'first', 'author': {'id': 'https://openalex.org/A1'}},
                             {'author_position': 'last', 'is_corresponding': True, 'author': {}}]}
        pair = {'status': 'confirmed', 'evidence': ['school_list'], 'rules': 'identity-v1', 'author': {'index': 1}}
        p = s.describe(w, pair, set(), '')
        self.assertTrue(p['lab_led'])
        self.assertEqual(p['identity']['evidence'], ['school_list'])


class TextTest(unittest.TestCase):
    def test_abstract_from_inverted_index(self):
        self.assertEqual(s.abstract_text({'Soft': [0], 'robots': [1], 'move': [2]}), 'Soft robots move')
        self.assertIsNone(s.abstract_text(None))


if __name__ == '__main__':
    unittest.main()
