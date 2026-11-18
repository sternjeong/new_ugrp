import unittest

from curri.research_guide import MIXED_SCRIPT, SUMMARY_RULES, SUMMARY_SCHEMA, ResearchGuide, core_terms


class FakePapers:
    def recent(self, lab_id, limit=5):
        return [{'title': '논문 하나', 'year': 2026, 'doi': '10.1000/x1'}]


def answer(terms=None, plain='NLGN3와 암 줄기세포, Wnt/β-catenin 신호를 다룹니다.', oneliner='뇌 질환의 원인을 연구하는 연구실입니다.'):
    terms = terms if terms is not None else [{'term': t, 'meaning': f'{t}의 뜻'} for t in ('NLGN3', '암 줄기세포', 'Wnt/β-catenin')]
    return {'lab_oneliner': oneliner, 'papers': [{'paper_id': 'P1', 'terms': terms, 'plain': plain}]}


class SummaryTermsTest(unittest.TestCase):
    def setUp(self):
        self.guide = ResearchGuide(None, FakePapers())
        self.payload = {'check': {'lab_id': 'lab'}}

    def test_three_core_terms_are_kept_in_order(self):
        result = self.guide.validate_summary(self.payload, answer())
        self.assertEqual([t['term'] for t in result['papers'][0]['terms']], ['NLGN3', '암 줄기세포', 'Wnt/β-catenin'])
        self.assertEqual(result['lab_oneliner'], '뇌 질환의 원인을 연구하는 연구실입니다.')

    def test_fewer_than_three_terms_is_rejected(self):
        for terms in ([], [{'term': 'NLGN3', 'meaning': '단백질'}],
                      [{'term': 'a', 'meaning': 'b'}, {'term': 'c', 'meaning': ''}, {'term': '', 'meaning': 'd'}]):
            with self.assertRaises(ValueError):
                self.guide.validate_summary(self.payload, answer(terms=terms))

    def test_mixed_script_word_is_rejected(self):
        bad_term = [{'term': 'NLGN3', 'meaning': '신경세포 연결에 관여하는 뉴로리gin 3'}, {'term': '암 줄기세포', 'meaning': 'x'},
                    {'term': 'Wnt/β-catenin', 'meaning': 'y'}]
        for bad in (answer(terms=bad_term), answer(plain='뉴롤리gin이 늘어납니다.'), answer(oneliner='뉴로리gin을 연구하는 연구실입니다.')):
            with self.assertRaisesRegex(ValueError, '섞임'):
                self.guide.validate_summary(self.payload, bad)

    def test_ordinary_mixed_writing_is_not_a_typo(self):
        for fine in ('TGFβ1을 넣으면 DNA가 늘고 mRNA도 변합니다.', '문턱 전압(threshold voltage)이 Si-based 소자에서 10 nm보다 얇습니다.',
                     'neuroligin 3는 Wnt/β-catenin 신호와 few-shot 학습에 쓰입니다.'):
            self.assertIsNone(MIXED_SCRIPT.search(fine), fine)
        self.assertEqual(MIXED_SCRIPT.search('뉴로리gin 3').group(0), '리gin')

    def test_core_terms_drops_malformed_and_limits_to_three(self):
        terms = ['효소', {'term': '효소', 'meaning': ''}, None, *[{'term': t, 'meaning': 'm'} for t in 'abcd']]
        self.assertEqual([t['term'] for t in core_terms(terms)], ['a', 'b', 'c'])
        self.assertEqual(core_terms(None), [])

    def test_prompt_and_schema_state_the_rules(self):
        for part in ('주어', '정확히 3개', '표기 그대로', '뉴로리gin'):
            self.assertIn(part, SUMMARY_RULES)
        paper = SUMMARY_SCHEMA['properties']['papers']['items']
        self.assertEqual((paper['properties']['terms']['minItems'], paper['properties']['terms']['maxItems']), (3, 3))
        self.assertLess(list(paper['properties']).index('terms'), list(paper['properties']).index('plain'))


if __name__ == '__main__':
    unittest.main()
