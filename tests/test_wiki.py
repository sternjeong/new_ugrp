"""Wiki-style guide: hard words are linked in code, wiki pages keep only verifiable lab quotes, and only words the model wrote can be opened."""
import tempfile
import unittest
from pathlib import Path

from curri.llm_jobs import LLMJobs
from curri.research_guide import Chunks, ResearchGuide, WikiTerms, autolink, clean_term, eid, linkify, marks
from curri.store import Store


class FakePapers:
    rows = {}

    def revision(self, lab_id):
        return ''


def guide():
    g = ResearchGuide(None, FakePapers())
    g.brief_sources = lambda lab_id: [{'id': 'S1', 'kind': '연구 분야', 'text': 'Out-of-sample prediction of stock returns', 'url': 'https://lab'}]
    return g


def page(**over):
    base = {'title': '과적합', 'hook': '기출만 외운 학생처럼', 'think': '어떻게 확인할까요?', 'terms': ['정규화', '교차 검증'],
            'sections': [{'heading': '비유', 'body': '모델이 잡음까지 외웁니다. 이를 막는 장치를 정규화라고 하고 교차 검증으로 확인합니다.'},
                         {'heading': '정확히는', 'body': '처음 보는 데이터에서 틀립니다. 정규화는 다시 나옵니다.'}],
            'lab_link': {'source_id': 'S1', 'quote': 'Out-of-sample prediction', 'note': '표본 외 예측을 다룹니다.'},
            'next': [{'term': '정규화', 'teaser': '묶어 두기'}, {'term': '과적합', 'teaser': '자기 자신'}, {'term': '백테스트', 'teaser': '과거로'}]}
    return {**base, **over}


class LinkTest(unittest.TestCase):
    def test_the_first_appearance_of_each_listed_word_is_linked(self):
        self.assertEqual(autolink('정규화는 정규화로 막습니다.', ['정규화']), '[[정규화]]는 정규화로 막습니다.')

    def test_words_that_are_not_in_the_text_or_are_malformed_are_ignored(self):
        self.assertEqual(autolink('본문입니다.', ['없는말', 'a', '[]']), '본문입니다.')
        self.assertEqual(clean_term('x' * 21), '')
        self.assertEqual(clean_term('[[과적합]]'), '과적합')

    def test_an_already_marked_word_is_not_marked_twice(self):
        self.assertEqual(autolink('[[정규화]]를 씁니다.', ['정규화']), '[[정규화]]를 씁니다.')

    def test_brackets_the_model_wrote_are_removed(self):
        self.assertEqual(linkify('[[과적합]]과 [[a]]', 0), '과적합과 a')
        self.assertEqual(marks('[[과적합]]과 [[백테스트]]'), ['과적합', '백테스트'])


class WikiPageTest(unittest.TestCase):
    payload = {'check': {'lab_id': 'lab', 'term': '과적합'}}

    def test_a_clean_page_links_words_once_and_keeps_a_matching_quote(self):
        result = guide().validate_wiki(self.payload, page())
        self.assertEqual(sum(s['body'].count('[[정규화]]') for s in result['sections']), 1)
        self.assertIn('[[교차 검증]]', result['sections'][0]['body'])
        self.assertEqual(result['lab_link']['quote'], 'Out-of-sample prediction')
        self.assertEqual(result['lab_link']['url'], 'https://lab')

    def test_the_page_never_links_to_itself(self):
        result = guide().validate_wiki(self.payload, page())
        self.assertNotIn('과적합', [n['term'] for n in result['next']])
        self.assertTrue(all('[[과적합]]' not in s['body'] for s in result['sections']))

    def test_a_quote_not_in_the_source_is_dropped_but_the_page_stays(self):
        result = guide().validate_wiki(self.payload, page(lab_link={'source_id': 'S1', 'quote': 'This sentence is not in the source', 'note': 'x'}))
        self.assertIsNone(result['lab_link'])
        self.assertEqual(len(result['sections']), 2)

    def test_a_broken_word_or_too_little_text_is_rejected(self):
        with self.assertRaisesRegex(ValueError, '글자가 깨진 단어'):
            guide().validate_wiki(self.payload, page(hook='플라즈monics 이야기'))
        with self.assertRaisesRegex(ValueError, '본문이 부족함'):
            guide().validate_wiki(self.payload, page(sections=[{'heading': 'a', 'body': '한 문단뿐'}]))


class TermRegistryTest(unittest.TestCase):
    def test_only_registered_words_can_be_opened(self):
        with tempfile.TemporaryDirectory() as d:
            terms = WikiTerms(Store(Path(d) / 'db.sqlite'))
            terms.add('lab', [('과적합', '모델이 과적합에 빠집니다.'), ('x', '너무 짧음'), ('[a]', '깨진 표시')])
            self.assertEqual(terms.get('lab', '과적합'), '모델이 과적합에 빠집니다.')
            self.assertIsNone(terms.get('lab', '아무거나'))
            self.assertIsNone(terms.get('other-lab', '과적합'))

    def test_validating_a_page_registers_its_links(self):
        with tempfile.TemporaryDirectory() as d:
            g = guide()
            g.terms = WikiTerms(Store(Path(d) / 'db.sqlite'))
            g.validate_wiki({'check': {'lab_id': 'lab', 'term': '과적합'}}, page())
            self.assertIsNotNone(g.terms.get('lab', '정규화'))
            self.assertIsNotNone(g.terms.get('lab', '백테스트'))


class EvidenceNotesTest(unittest.TestCase):
    payload = {'check': {'lab_id': 'lab', 'eids': ['a1', 'b2'], 'pairs': ['b2']}}

    def test_notes_are_kept_for_known_ids_and_connection_only_for_pairs(self):
        out = guide().validate_evidence(self.payload, {'items': [
            {'eid': 'a1', 'plain': '주가 수익률을 설명하는 틀입니다.', 'connection': '무시되어야 함'},
            {'eid': 'b2', 'plain': '두 글 모두 회귀를 다룹니다.', 'connection': '단어가 겹치는 수준입니다.'},
            {'eid': 'zz', 'plain': '모르는 id'}]})['items']
        self.assertEqual(set(out), {'a1', 'b2'})
        self.assertEqual(out['a1']['connection'], '')
        self.assertEqual(out['b2']['connection'], '단어가 겹치는 수준입니다.')

    def test_a_broken_word_or_an_empty_answer_is_rejected(self):
        with self.assertRaisesRegex(ValueError, '글자가 깨진 단어'):
            guide().validate_evidence(self.payload, {'items': [{'eid': 'a1', 'plain': '플라즈monics 이야기', 'connection': ''}]})
        with self.assertRaisesRegex(ValueError, '설명이 없음'):
            guide().validate_evidence(self.payload, {'items': [{'eid': 'zz', 'plain': 'x', 'connection': ''}]})

    def test_the_id_depends_on_the_text_not_on_spacing(self):
        self.assertEqual(eid('Stock  returns', 'x'), eid('stock returns', 'X'))
        self.assertNotEqual(eid('stock returns'), eid('bond returns'))


class ChunkNoteTest(unittest.TestCase):
    def test_the_passage_is_looked_up_by_id_and_only_for_its_own_lab(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'search_chunks.jsonl'
            path.write_text('{"id": "paper-1", "owner": "lab", "kind": "paper", "text": "We study   stock returns."}\n'
                            '{"id": "profile-1", "owner": "lab", "kind": "profile", "text": "name"}\n', encoding='utf-8')
            g = guide()
            g.chunks = Chunks(path)
            payload = g.chunk_payload('lab', 'paper-1')
            self.assertEqual(payload['check']['eids'], ['c:paper-1'])
            self.assertIn('We study stock returns.', payload['prompt'])
            self.assertIsNone(g.chunk_payload('other-lab', 'paper-1'))  # someone else's passage
            self.assertIsNone(g.chunk_payload('lab', 'profile-1'))      # not a passage a student sees highlighted
            self.assertIsNone(g.chunk_payload('lab', 'nope'))
            g.chunks = None
            self.assertIsNone(g.chunk_payload('lab', 'paper-1'))


class JobPriorityTest(unittest.TestCase):
    def test_a_student_waiting_goes_before_work_made_ahead_and_a_click_bumps_a_prefetch(self):
        with tempfile.TemporaryDirectory() as d:
            jobs = LLMJobs(Store(Path(d) / 'db.sqlite'), 'tok')
            for kind, key in (('wiki_pre', 'k1'), ('evidence', 'k2'), ('summary', 'k3'), ('wiki_pre', 'k4'), ('guide', 'k5')):
                jobs.submit(kind, key, {'system': '', 'prompt': '', 'schema': {}})
            jobs.bump('k4', 'wiki')
            order = [jobs.poll(0)['kind'] for _ in range(5)]
            self.assertEqual(order, ['guide', 'wiki', 'summary', 'evidence', 'wiki_pre'])


if __name__ == '__main__':
    unittest.main()
