import tempfile
import unittest
from pathlib import Path

from curri import survey as sv
from curri.survey import Survey
from curri.store import Store


class FakeCatalog:
    def resolve(self, lab_id):
        if lab_id != 'lab-1':
            raise KeyError(lab_id)
        return lab_id

    def card(self, lab_id):
        return {'professors': ['홍길동']}


class SurveyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'app.sqlite')
        self.survey = Survey(self.store, FakeCatalog(), 'secret')
        self.store.session('tok')

    def quick(self, **over):
        a = {'q1': '맨 위쪽에 있었어요', 'q2a': 4, 'q2b': 5, 'q4': 2, 'q5': 4, 'q7': 4, 'q7_what': ['연구 분야가 이해됐어요'], 'q8': 5, 'q8_when': ['수강신청 전']}
        a.update(over)
        return {'section': 'quick', 'answers': a}

    def test_every_question_references_an_earlier_one(self):
        seen = set()
        for section in sv.SECTIONS:
            for q in section['questions']:
                if q.get('show_if'):
                    self.assertIn(q['show_if']['q'], seen, q['id'])
                seen.add(q['id'])

    def test_offer_order_and_cooldown(self):
        self.assertIsNone(self.survey.next('tok', 'open')['section'])
        self.assertEqual(self.survey.next('tok', 'guide')['section'], 'quick')
        self.survey.dismiss('tok', 'quick')
        self.assertIsNone(self.survey.next('tok', 'guide')['section'])
        self.assertEqual(self.survey.next('tok', 'manual')['section'], 'quick')
        self.survey.submit('tok', None, self.quick())
        self.assertIsNone(self.survey.next('tok', 'guide')['section'])
        self.assertIsNone(self.survey.next('tok', 'open')['section'])      # the longer part waits a day
        self.assertEqual(self.survey.next('tok', 'continue')['section'], 'deep')

    def test_pages_cover_the_questions_in_order(self):
        for section in sv.SECTIONS:
            self.assertEqual([x['id'] for x in section['questions']], [i for p in section['pages'] for i in p['ids']], section['id'])

    def test_page_by_page_saves_progress_and_resumes(self):
        a = self.quick()['answers']
        page = lambda n: {'section': 'quick', 'page': n, 'answers': {i: a[i] for i in sv.SECTIONS[0]['pages'][n]['ids'] if i in a}}
        with self.assertRaises(ValueError):
            self.survey.submit('tok', None, page(1))                      # cannot skip ahead
        self.survey.submit('tok', None, page(0))
        self.survey.submit('tok', None, page(1))
        first = self.survey.next('tok', 'manual')
        self.assertEqual((first['section'], first['page']), ('quick', 2))   # resumes at the third page
        self.assertEqual(first['saved']['q2a'], 4)
        self.survey.dismiss('tok', 'quick')                                 # leaving keeps the progress
        self.assertEqual(self.survey.next('tok', 'manual')['page'], 2)
        self.assertIsNone(self.survey.next('tok', 'guide')['section'])      # but not offered again right away
        self.assertFalse(self.survey.submit('tok', None, page(2))['done'])
        self.assertTrue(self.survey.submit('tok', None, page(3))['done'])
        self.assertEqual(self.survey.next('tok', 'continue')['section'], 'deep')

    def test_follow_ups_are_dropped_when_hidden(self):
        self.survey.submit('tok', None, self.quick(q4_where=['검색 결과'], q1_lab='남의 값'))   # q4=2 and q1 found: both follow-ups hidden
        rows = {p['qid'] for p in self.survey.person(self.survey.export()['people'][0]['session'])}
        self.assertNotIn('q4_where', rows)
        self.assertNotIn('q1_lab', rows)

    def test_validation(self):
        for bad in ({'q2a': 9}, {'q1': '없는 선택지'}, {'q8_when': ['수강신청 전', '연구실을 고를 때', '방학 계획을 세울 때']}):
            with self.assertRaises(ValueError):
                self.survey.submit('tok', None, self.quick(**bad))
        with self.assertRaises(ValueError):
            self.survey.submit('tok', None, {'section': 'quick', 'answers': {}})
        a = {'q9': ['없었어요', '로딩이 느렸어요'], 'q13': ['써보지 않았어요'], 'q10': ['없어요, 다 필요했어요'], 'nps': 8}
        with self.assertRaises(ValueError):
            self.survey.submit('tok', None, {'section': 'deep', 'answers': {**self.deep(), **a}})

    def deep(self):
        return {'q3': '못 봤어요', 'trust': 4, 'course': 4, 'interest_write': '쉬웠어요', 'terms': '괜찮았어요', 'next': ['친구에게 공유'], 'login': '괜찮았어요',
                'q6': 3, 'q9': ['로딩이 느렸어요'], 'q13': ['써보지 않았어요'], 'q10': ['없어요, 다 필요했어요'], 'nps': 9}

    def test_deep_lab_and_results(self):
        self.survey.submit('tok', None, self.quick())
        self.survey.submit('tok', 7, {'section': 'deep', 'answers': {**self.deep(), 'q3': '있었어요', 'q3_where': ['논문'], 'q3_lab': 'lab-1', 'q3_text': '연도가 틀려요'}})
        self.survey.submit('tok', None, {'section': 'about', 'answers': {'before': '전혀 몰라요', 'grade': '1학년', 'major': '기타', 'found': '인스타그램'}})
        self.assertIsNone(self.survey.next('tok', 'manual')['section'])
        out = self.survey.results()
        deep = next(s for s in out['sections'] if s['id'] == 'deep')
        self.assertEqual(deep['done'], 1)
        nps = next(q for q in deep['questions'] if q['id'] == 'nps')
        self.assertEqual(nps['nps'], 100)
        lab = next(q for q in deep['questions'] if q['id'] == 'q3_lab')
        self.assertEqual(lab['answers'][0]['text'], '홍길동 연구실')
        with self.assertRaises(ValueError):
            self.survey.submit('tok', None, {'section': 'deep', 'answers': {**self.deep(), 'q3': '있었어요', 'q3_lab': '없는곳'}})


if __name__ == '__main__':
    unittest.main()
