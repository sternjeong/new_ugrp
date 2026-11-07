import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path
from curri.catalog import Catalog, excerpt

ROOT = Path(__file__).resolve().parents[1]


def lab(lid, name, department, url, text, **extra):
    return {'id': lid, 'recommendable': True, 'exclusion': None,
            'professor': {'name_ko': name, 'name_en': None, 'departments': [department]},
            'lab': {'name': None, 'url': url}, 'intro': {'text': text, 'source_url': url + '/research'}, 'research_areas': [], **extra}


def write(path, labs, courses):
    for name, rows in [('labs', labs), ('courses', courses)]:
        (path / f'{name}.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows))


def fixture(path):
    """Shared by the catalog, HTTP and community tests. Same shape as data/labs.jsonl and data/courses.jsonl."""
    labs = [
        lab('bio', '생명 교수', 'Life', 'https://bio.example', 'We study biology and genomics using machine learning and artificial intelligence.'),
        lab('ai', 'AI 교수', 'CS', 'https://ai.example', 'Machine learning algorithms and optimization.'),
        lab('duplicate', '공동 교수', 'Life', 'http://bio.example/', 'Biology and machine learning.', recommendable=False, exclusion={'kind': 'duplicate', 'of': 'bio'}),
        lab('bad', '실패', 'Life', 'https://bad.example', '', recommendable=False, exclusion={'kind': 'left'}),
    ]
    courses = [
        {'code': 'ml', 'title': '기계학습', 'description': 'Machine learning and artificial intelligence algorithms.', 'lecture_plan': '', 'recommendable': True},
        {'code': 'life', 'title': '생명과학', 'description': 'Biology and genomics.', 'lecture_plan': '', 'recommendable': True},
        {'code': 'unrelated', 'title': '법학', 'description': 'Constitutional law.', 'lecture_plan': '', 'recommendable': True},
        {'code': 'thesis', 'title': '기계학습 연구', 'description': 'Machine learning research.', 'lecture_plan': '', 'recommendable': False},
    ]
    write(path, labs, courses)
    return labs, courses


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.labs, self.courses = fixture(self.root)
        self.catalog = Catalog(self.root)

    def test_interests_not_course_history_find_cross_domain_evidence(self):
        results = self.catalog.search('생명과학과 AI에 관심이 있어요')
        bio = next(r for r in results if r['id'] == 'bio')
        self.assertEqual(set(bio['matched_topics']), {'biology', 'ai'})
        self.assertTrue(all(e['text'] and e['urls'] for e in bio['evidence']))
        # A reviewed duplicate is an alias of its lab, not a second candidate or a second professor.
        self.assertEqual([r['id'] for r in results], ['bio', 'ai'])
        self.assertEqual(bio['professors'], ['생명 교수'])
        self.assertEqual(self.catalog.resolve('duplicate'), 'bio')

    def test_unknown_interest_does_not_get_arbitrary_recommendations(self):
        self.assertEqual(self.catalog.search('중세 프랑스 법률사'), [])
        self.assertEqual(self.catalog.search(''), [])

    def test_related_courses_exclude_unrelated_and_zero_history_is_allowed(self):
        detail = self.catalog.detail('bio')
        self.assertEqual({c['id'] for c in detail['courses']}, {'ml', 'life'})
        self.assertEqual([e['topic'] for e in detail['evidence']], ['ai', 'biology'])  # stable vocabulary order
        guide = self.catalog.guide('bio', [])
        self.assertEqual(guide['selected_courses'], [])
        self.assertTrue(guide['start_now'])
        self.assertTrue(guide['prepare_next'])
        self.assertTrue(all(x['evidence'] for x in guide['start_now'] + guide['prepare_next']))

    def test_selected_courses_change_preparation_without_claiming_biology_expertise(self):
        guide = self.catalog.guide('bio', ['ml'])
        self.assertEqual([c['id'] for c in guide['selected_courses']], ['ml'])
        self.assertIn('life', {c['id'] for c in guide['recommended_courses']})
        self.assertNotIn('ml', {c['id'] for c in guide['recommended_courses']})
        self.assertNotEqual(guide, self.catalog.guide('bio', []))

    def test_forged_unrelated_or_excluded_course_and_excluded_lab_are_rejected(self):
        for ids in [['fake'], ['unrelated'], ['thesis']]:
            with self.assertRaises(ValueError):
                self.catalog.guide('bio', ids)
        for lid in ('bad', 'missing'):
            with self.assertRaises(KeyError):
                self.catalog.detail(lid)

    def test_only_the_intro_and_named_research_areas_are_evidence(self):
        # Replaces the old "publication-only side topic" case: papers, headings and sentences never add a topic.
        self.labs[1]['research_areas'] = [{'name': 'Biological systems', 'kind': 'heading'}, {'name': 'Biology of the cell', 'kind': 'sentence'}]
        self.labs[1]['review'] = {'note': 'biology'}
        write(self.root, self.labs, self.courses)
        (self.root / 'papers.jsonl').write_text(json.dumps({'id': 'ai', 'papers': [{'title': 'Biological networks'}]}) + '\n')
        self.assertNotIn('ai', [r['id'] for r in Catalog(self.root).search('생명과학')])
        self.labs[1]['research_areas'].append({'name': 'Bioinformatics', 'kind': 'area'})
        write(self.root, self.labs, self.courses)
        self.assertIn('ai', [r['id'] for r in Catalog(self.root).search('생명과학')])

    def test_excerpt_points_to_the_actual_word_not_letters_inside_another_word(self):
        text = 'AAAI conference. ' + 'background ' * 80 + 'AI research for medicine.'
        self.assertIn('AI research', excerpt(text, ['ai']))

    def test_generic_computing_environment_and_contact_degree_do_not_become_research(self):
        self.labs[0]['intro']['text'] = '블록체인 다중 경로 환경에서 결제 환경을 연구합니다.'
        self.labs[1]['intro']['text'] = 'Research\nAddress:\nPOSTECH Institute of Artificial Intelligence\nTEL:\n1234'
        self.labs[2] = lab('student', '학생', 'EE', 'https://student.example', 'Researchers and Students 1 페이지\nEducation\nM.S. student at Graduate School of Semiconductor Technology')
        write(self.root, self.labs, self.courses)
        catalog = Catalog(self.root)
        self.assertEqual(catalog.search('환경'), [])
        self.assertEqual(catalog.search('AI'), [])
        self.assertEqual(catalog.search('반도체'), [])

    def test_shared_url_null_professor_contacts_and_reviewer_fields(self):
        labs = [lab('a', '교수', 'Physics', 'https://example.org', 'Quantum physics research. Contact: pi@example.org, 054-279-0000', review={'by': 'PRIVATE'}),
                lab('b', None, 'Physics', 'https://example.org', 'Quantum physics research'),
                lab('empty', None, 'Physics', 'https://example.org', '')]
        labs[1]['lab']['name'] = labs[2]['lab']['name'] = '공동 연구실'
        courses = [{'code': 'PHYS101', 'title': 'Quantum physics', 'description': '', 'lecture_plan': '', 'recommendable': True},
                   # The instructor link alone never connects a course (data/README.md X-03).
                   {'code': 'NO101', 'title': 'unrelated', 'description': '', 'lecture_plan': '', 'recommendable': True, 'professors': [{'lab_id': 'a'}]}]
        write(self.root, labs, courses)
        c = Catalog(self.root)
        self.assertEqual(c.resolve('b'), 'b')  # same homepage, separate professor
        self.assertEqual(c.card('b')['professors'], ['공동 연구실'])
        shown = json.dumps(c.detail('a'), ensure_ascii=False)
        for hidden in ('PRIVATE', 'pi@example.org', '054-279-0000'):
            self.assertNotIn(hidden, shown)
        self.assertEqual([x['id'] for x in c.detail('a')['courses']], ['PHYS101'])
        self.assertNotEqual(c.guide('a', [])['start_now'], c.guide('a', ['PHYS101'])['start_now'])
        self.assertTrue(c.guide('empty', [])['insufficient_evidence'])
        with self.assertRaises(ValueError):
            c.guide('a', ['NO101'])

    def test_invalid_records_stop_loading(self):
        for labs in ([lab('a', 'x', 'y', 'https://a', 'z'), lab('a', 'x', 'y', 'https://a', 'z')],
                     [dict(lab('a', 'x', 'y', 'https://a', 'z'), recommendable='yes')],
                     [dict(lab('a', 'x', 'y', 'https://a', 'z'), recommendable=False, exclusion={'kind': 'duplicate', 'of': 'gone'})]):
            write(self.root, labs, [])
            with self.assertRaises(ValueError):
                Catalog(self.root)


class CampusDataTests(unittest.TestCase):
    """The product data: the c5b7b6f corrected snapshot (data/README.md, 제품 채택 출처)."""

    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog(ROOT / 'data')

    def test_adopted_snapshot_bytes_and_unverified_papers(self):
        hashes = {
            'labs.jsonl': '98bd84e8cdbbac8f3342f6b097f06fc173eec71fdc24cb156a52adc644c9c809',
            'papers.jsonl': '360829da65cb282e4996b12893a1692cd9c16deef23a5d16280013d0a93ad985',
            'curation/lab_overrides.json': '5a6934674abee36ced9f4259cc902fd680ef516d80204111697dd6587784d75e',
            'courses.jsonl': '06f88ee3a885a42cffb1d493bdb83252a600e58c35992ded23b384c894f1e3b5'}
        for name, expected in hashes.items():
            self.assertEqual(hashlib.sha256((ROOT / 'data' / name).read_bytes()).hexdigest(), expected)
        rows = [json.loads(line) for line in (ROOT / 'data/papers.jsonl').read_text().splitlines()]
        self.assertEqual(sum(len(r['papers']) for r in rows), 2763)
        pl = next(r for r in rows if r['id'] == '0a6ff7bc33b7ed4911d691f6ab0c5136')
        self.assertEqual(pl['basis'], 'unverified_after_exclusions')
        self.assertEqual(len(pl['papers']), 4)

    def test_real_snapshot_and_all_details(self):
        catalog = self.catalog
        self.assertEqual(len(catalog.labs), 307)
        self.assertEqual(len(catalog.courses), 1151)
        rows = [json.loads(line) for line in (ROOT / 'data/labs.jsonl').read_text().splitlines()]
        excluded = [r['id'] for r in rows if not r['recommendable'] and (r.get('exclusion') or {}).get('kind') != 'duplicate']
        self.assertEqual(len(excluded), 17)
        for lid in excluded:
            with self.assertRaises(KeyError):
                catalog.resolve(lid)
        for lid in catalog.labs:
            detail = catalog.detail(lid)
            self.assertEqual(detail['id'], lid)
            self.assertIsInstance(catalog.guide(lid, [])['start_now'], list)
        self.assertTrue(catalog.search('양자'))
        self.assertTrue(catalog.search('화학'))
        self.assertEqual(catalog.search('zzzznonexistent'), [])
        pl = catalog.detail('0a6ff7bc33b7ed4911d691f6ab0c5136')
        self.assertNotIn('W4403296620', json.dumps(pl))

    def test_home_page_counts_match_the_catalog(self):
        app = (ROOT / 'curri/static/app.js').read_text()
        labs, courses = f'{len(self.catalog.labs):,}곳', f'{len(self.catalog.courses):,}개'
        self.assertIn(f'<dt>연구실</dt><dd>{labs}</dd>', app)
        self.assertIn(f'<dt>연관 과목</dt><dd>{courses}</dd>', app)
        self.assertIn(f'연구실 {labs}과 과목 {courses}', app)
        self.assertFalse(re.search(r'60곳|419개|4개 학과|IT융합·반도체공학', app))
