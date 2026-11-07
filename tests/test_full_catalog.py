import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from curri.full_catalog import FullCatalog

ROOT = Path(__file__).resolve().parents[1]


class FullCatalogTests(unittest.TestCase):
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
        catalog = FullCatalog(ROOT / 'data')
        self.assertEqual(len(catalog.labs), 307)
        self.assertEqual(len(catalog.courses), 1151)
        for lid in catalog.labs:
            detail = catalog.detail(lid)
            self.assertEqual(detail['id'], lid)
            self.assertIsInstance(catalog.guide(lid, [])['start_now'], list)
        self.assertTrue(catalog.search('양자'))
        self.assertTrue(catalog.search('화학'))
        self.assertEqual(catalog.search('zzzznonexistent'), [])
        pl = catalog.detail('0a6ff7bc33b7ed4911d691f6ab0c5136')
        self.assertNotIn('W4403296620', json.dumps(pl))

    def test_aliases_null_professor_and_content_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def lab(lid, name):
                return {'id': lid, 'recommendable': True, 'professor': {'name_ko': name, 'departments': []},
                        'lab': {'name': '공동 연구실', 'url': 'https://example.org'},
                        'intro': {'text': 'Quantum physics research', 'source_url': 'https://example.org/research'},
                        'research_areas': [], 'review': {'by': 'PRIVATE'}, 'email': 'private@example.org'}
            rows = [lab('a', '교수'), lab('b', None), lab('empty', None)]
            rows[2]['intro']['text'] = ''
            rows += [dict(lab('alias', None), recommendable=False, exclusion={'kind': 'duplicate', 'of': 'a'}),
                     dict(lab('excluded', None), recommendable=False, exclusion={'kind': 'retired'})]
            courses = [{'code': 'PHYS101', 'title': 'Quantum physics', 'description': '', 'lecture_plan': '', 'recommendable': True},
                       {'code': 'NO101', 'title': ' unrelated', 'description': '', 'lecture_plan': '', 'recommendable': True, 'professors': [{'lab_id': 'a'}]},
                       {'code': 'BAD101', 'title': 'Quantum physics', 'recommendable': False}]
            for name, data in [('labs', rows), ('courses', courses)]:
                (root / (name + '.jsonl')).write_text(''.join(json.dumps(r) + '\n' for r in data))
            c = FullCatalog(root)
            self.assertEqual(c.resolve('alias'), 'a')
            self.assertEqual(c.resolve('b'), 'b')
            with self.assertRaises(KeyError): c.resolve('excluded')
            self.assertEqual(c.card('b')['professors'], ['공동 연구실'])
            self.assertNotIn('PRIVATE', json.dumps(c.detail('a')))
            self.assertNotIn('private@example.org', json.dumps(c.detail('a')))
            self.assertEqual([x['id'] for x in c.detail('a')['courses']], ['PHYS101'])
            self.assertNotEqual(c.guide('a', [])['start_now'], c.guide('a', ['PHYS101'])['start_now'])
            self.assertTrue(c.guide('empty', [])['insufficient_evidence'])
            with self.assertRaises(ValueError): c.guide('a', ['NO101'])
