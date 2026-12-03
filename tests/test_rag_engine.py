"""The ported vectorRAG search (RagQueryEngine, curri/rag): ranking from the worker's chunk scores, reranker,
R7 rewrites through the AI worker queue, and the fall back to the dictionary search when the worker is off."""
import tempfile
import threading
import time
import unittest
from pathlib import Path

from curri.curated_catalog import CuratedCatalog
from curri.curated_query_engine import RagQueryEngine
from curri.embed_broker import query_key
from curri.llm_jobs import LLMJobs
from curri.rag import query_llm
from curri.rag.remote import RemoteReranker, RemoteRetriever, Unavailable
from curri.store import Store

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data' / 'sunwoo'


def chunk(cid, owner, kind='intro', text='', **meta):
    return {'id': cid, 'owner': owner, 'kind': kind, 'text': text or f'{cid} text about the research in some detail', 'meta': meta}


class FakeBroker:
    """EmbedBroker.understand: phrase sims (unused by the RAG path) plus the answer to the query op."""
    def __init__(self, answer, up=True):
        self.answer, self.up, self.calls = answer, up, []

    def available(self):
        return self.up

    def cached(self, phrases):
        return False

    def understand(self, phrases, query, timeout=6.0, remote=True):
        self.calls.append((query, remote))
        if not self.up or not remote:
            return None
        return {**{p: {'sims': {}, 'best': {}} for p in phrases}, query_key(query): self.answer(query)}


class RemoteTests(unittest.TestCase):
    def test_lab_scores_map_chunk_ids_back_to_chunks(self):
        table = {'c1': chunk('c1', 'a'), 'c2': chunk('c2', 'a')}
        broker = FakeBroker(lambda q: {'labs': {p: {'a': [0.9, [['c1', 0.8], ['c2', 0.5], ['gone', 0.1]]]} for p in q['phrases']}})
        found = RemoteRetriever(broker, table).lab_scores(['로봇', '로봇'])
        self.assertEqual(list(found), ['로봇'])
        score, best = found['로봇']['a']
        self.assertEqual(score, 0.9)
        self.assertEqual([c['id'] for _, c in best], ['c1', 'c2'])  # a chunk the server does not know is left out

    def test_no_answer_or_cache_only_is_unavailable(self):
        broker = FakeBroker(lambda q: {})
        with self.assertRaises(Unavailable):
            RemoteRetriever(broker, {}).lab_scores(['로봇'], remote=False)
        with self.assertRaises(Unavailable):
            RemoteReranker(FakeBroker(lambda q: {'scores': [0.1]})).score('q', ['a', 'b'], ['q'])


class QueryRewriteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.jobs = LLMJobs(Store(Path(self.tmp.name) / 'app.sqlite'), token='t')
        self.jobs.last_poll = time.time()

    def tearDown(self):
        self.tmp.cleanup()

    def test_waits_for_the_worker_and_keeps_its_answer(self):
        rewrite = query_llm.LlmQuery(self.jobs, wait=5)

        def worker():
            job = self.jobs.poll(wait=5)
            self.assertEqual((job['kind'], job['model'], job['prompt']), ('query', 'haiku', '배터리 오래 가게'))
            self.jobs.answer({'job_id': job['id'], 'ok': True, 'result': {'english': 'battery degradation, cycle life', 'facets': ['x']}})
        thread = threading.Thread(target=worker)
        thread.start()
        self.assertEqual(rewrite('배터리  오래 가게'), {'english': 'battery degradation, cycle life', 'facets': []})
        thread.join()
        self.assertEqual(rewrite('배터리 오래 가게')['english'], 'battery degradation, cycle life')

    def test_a_slow_or_absent_worker_means_no_rewrite(self):
        rewrite = query_llm.LlmQuery(self.jobs, wait=0.3)
        self.assertEqual(rewrite('로봇'), {'english': '', 'facets': []})
        self.assertEqual(self.jobs.get(key=rewrite.key('로봇'))['status'], 'queued')  # answered later, used next time
        self.jobs.last_poll = 0
        self.assertEqual(rewrite('비전'), {'english': '', 'facets': []})
        self.assertIsNone(self.jobs.get(key=rewrite.key('비전')))  # nothing queued while the worker is off
        self.assertEqual(rewrite('로봇', remote=False), {'english': '', 'facets': []})

    def test_daily_limit_and_long_phrases(self):
        from curri import llm_jobs
        old = llm_jobs.DAILY_LIMIT['query']
        llm_jobs.DAILY_LIMIT['query'] = 2
        try:
            rewrite = query_llm.LlmQuery(self.jobs, wait=0)
            rewrite('로봇'), rewrite('비전'), rewrite('로봇')  # the same phrase again is not a new job
            with self.assertRaises(llm_jobs.QuotaExceeded):
                self.jobs.submit('query', 'another', {'x': 1})
            self.assertEqual(rewrite('반도체'), {'english': '', 'facets': []})
            self.assertIsNone(self.jobs.get(key=rewrite.key('반도체')))
            self.jobs.submit('guide', 'g', {'x': 1})  # other kinds keep their own limit
        finally:
            llm_jobs.DAILY_LIMIT['query'] = old
        rewrite('가' * 81)
        self.assertIsNone(self.jobs.get(key=rewrite.key('가' * 81)))

    def test_rewrites_go_before_guides_and_summaries(self):
        self.jobs.submit('summary', 's', {'x': 1})
        self.jobs.submit('guide', 'g', {'x': 1})
        self.jobs.submit('query', 'q', {'x': 1})
        self.assertEqual([self.jobs.poll(0)['kind'] for _ in range(3)], ['query', 'guide', 'summary'])


@unittest.skipUnless((DATA / 'app_profiles.jsonl').exists(), '앱 데이터가 필요합니다')
class RagEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = CuratedCatalog(DATA)
        cls.labs = list(cls.catalog.profiles)[:30]

    def engine(self, scores, rerank=None, up=True):
        """scores: {phrase: {lab: score}} (a phrase not listed scores like the first one, a disliked phrase must be
        listed); each lab gets one intro chunk of that score."""
        table = {f'c-{lid}': chunk(f'c-{lid}', lid) for lid in self.labs}

        def answer(q):
            if q['op'] == 'lab_scores' and q.get('gate') is not None and 'chicken' in q.get('raw', ''):
                return {'intent': 'off_topic', 'margin': 0.2}
            if q['op'] == 'lab_scores':
                return {'labs': {p: {lid: [s, [[f'c-{lid}', s]]] for lid, s in scores.get(p, next(iter(scores.values()))).items()} for p in q['phrases']}}
            return {'scores': rerank(q) if rerank else [0.0] * len(q['documents'])}
        broker = FakeBroker(answer, up)
        engine = RagQueryEngine(self.catalog, broker, RemoteRetriever(broker, table), reranker=RemoteReranker(broker) if rerank else None)
        return engine, broker

    def flat(self, best, value=0.5):
        return {lid: (0.95 if lid == best else value) for lid in self.labs}

    def test_ranks_by_the_first_pass_and_quotes_the_chunk(self):
        engine, _ = self.engine({'단백질 구조': self.flat(self.labs[3])})
        result = engine.search('단백질 구조 연구')
        self.assertEqual(result['mode'], 'embedding')
        self.assertEqual(result['labs'][0]['id'], self.labs[3])
        self.assertEqual(result['labs'][0]['evidence'][0]['chunk_id'], f'c-{self.labs[3]}')

    def test_the_reranker_reorders_the_first_candidates(self):
        def rerank(q):
            return [0.9 if q_doc.startswith(self.catalog.profiles[self.labs[7]]['lab_name']) else 0.1 for q_doc in q['documents']]
        scores = self.flat(self.labs[3])
        scores[self.labs[7]] = 0.9
        engine, _ = self.engine({'단백질 구조': scores}, rerank=rerank)
        ids = [c['id'] for c in engine.search('단백질 구조 연구')['labs']]
        self.assertEqual(ids[0], self.labs[7])

    def test_a_disliked_phrase_pushes_its_lab_down(self):
        likes = self.flat(self.labs[3], 0.5)
        likes[self.labs[4]] = 0.94
        engine, _ = self.engine({'단백질 구조': likes, '로봇': self.flat(self.labs[3], 0.1)})
        ids = [c['id'] for c in engine.search('단백질 구조는 좋은데 로봇은 싫어')['labs']]
        self.assertLess(ids.index(self.labs[4]), ids.index(self.labs[3]) if self.labs[3] in ids else 99)

    def test_falls_back_to_the_dictionary_when_the_worker_is_off(self):
        engine, broker = self.engine({}, up=False)
        result = engine.search('단백질 구조 연구')
        self.assertEqual(result['mode'], 'dictionary')
        self.assertTrue(broker.calls)

    def test_the_workers_refusal_check_refuses(self):
        engine, broker = self.engine({'x': self.flat(self.labs[3])})
        result = engine.search('오늘 chicken 시킬까 고민')
        self.assertEqual((result['intent'], result['labs']), ('nonsense', []))
        self.assertEqual(broker.calls[0][0]['gate'], 0.05)
        engine.search('단백질 구조는 좋은데 로봇은 싫어')  # a dislike skips the check, as in CuratedQueryEngine
        self.assertNotIn('gate', broker.calls[-1][0])

    def test_no_new_rewrite_when_the_client_is_over_its_limit(self):
        asked = []
        engine, _ = self.engine({'x': self.flat(self.labs[3])})
        engine.rewriter = lambda phrase, remote=True: asked.append(remote) or {'english': '', 'facets': []}
        engine.search('단백질 구조 연구', rewrite=False)
        engine.search('세포 신호 전달 연구')
        self.assertEqual(asked, [False, True])

    def test_the_reranker_query_can_carry_the_english_rewrite(self):
        sent = []
        engine, broker = self.engine({'x': self.flat(self.labs[3])}, rerank=lambda q: sent.append(q['query']) or [0.0] * len(q['documents']))
        engine.rewriter = lambda phrase, remote=True: {'english': 'protein structure, folding', 'facets': []}
        engine.search('단백질 구조 연구')
        engine._memo.clear()
        engine.rerank_english = True
        engine.search('단백질 구조 연구')
        self.assertEqual(sent, ['단백질 구조 연구', '단백질 구조 연구, protein structure, folding'])

    def test_the_hyde_passage_only_moves_the_first_pass(self):
        passage = 'Protein folding and cryo-EM structure determination.'
        hyde = {lid: 0.1 for lid in self.labs}
        hyde[self.labs[5]] = 0.99
        sent = []
        engine, _ = self.engine({'x': self.flat(self.labs[3]), passage: hyde},
                                rerank=lambda q: sent.append(q['query']) or [0.0] * len(q['documents']))
        engine.rerank_floor = False
        self.assertEqual(engine.search('단백질 구조 연구')['labs'][0]['id'], self.labs[3])
        engine.hyde = lambda text, remote=True: passage
        top = engine.search('단백질 구조 연구')['labs'][0]
        self.assertEqual(top['id'], self.labs[5])
        self.assertEqual(sent, ['단백질 구조 연구', '단백질 구조 연구'])  # the reranker never reads the passage

    def test_conditions_are_not_split_unless_asked(self):
        asked = []
        engine, broker = self.engine({'x': self.flat(self.labs[3])})
        engine.rewriter = lambda phrase, remote=True: {'english': 'deep learning, medicine', 'facets': ['딥러닝 deep learning', '의학 medicine']}
        engine.search('딥러닝 이용한 의학 연구')
        phrases = lambda: [p for q, _ in broker.calls for p in q.get('phrases', [])]
        self.assertIn('deep learning, medicine', phrases())
        self.assertNotIn('딥러닝 deep learning', phrases())
        engine._memo.clear()
        engine.split_conditions = True
        engine.search('딥러닝 이용한 의학 연구')
        self.assertIn('딥러닝 deep learning', phrases())

    def test_a_refused_query_is_not_rewritten(self):
        asked = []
        engine, _ = self.engine({'x': self.flat(self.labs[3])})
        engine.rewriter = lambda phrase, remote=True: asked.append(phrase) or {'english': 'english terms', 'facets': []}
        self.assertEqual(engine.search('오늘 chicken 시킬까 고민')['intent'], 'nonsense')
        self.assertEqual(asked, [])
        engine.search('단백질 구조 연구')
        self.assertEqual(asked, ['단백질 구조 연구'])

    def test_labs_the_reranker_rejects_are_cut_after_three_and_the_page_is_told(self):
        lead = self.catalog.profiles[self.labs[7]]['lab_name']
        engine, _ = self.engine({'단백질 구조': self.flat(self.labs[3])},
                                rerank=lambda q: [0.9 if d.startswith(lead) else 0.001 for d in q['documents']])
        result = engine.search('단백질 구조 연구')
        self.assertEqual(result['labs'][0]['id'], self.labs[7])
        self.assertEqual(len(result['labs']), 3)  # MIN_SHOWN
        self.assertTrue(result['message'])
        self.assertEqual([c['matched_topics'] for c in result['labs'][1:]], [[], []])  # under BADGE_FLOOR

    def test_the_reranker_reads_the_dislikes_as_their_own_query(self):
        disliked = self.catalog.profiles[self.labs[4]]['lab_name']

        def rerank(q):
            if q['query'] == '로봇':
                return [0.95 if d.startswith(disliked) else 0.0 for d in q['documents']]
            return [0.8 if d.startswith(disliked) else 0.5 for d in q['documents']]
        engine, _ = self.engine({'단백질 구조': self.flat(self.labs[4], 0.5), '로봇': {lid: 0.1 for lid in self.labs}}, rerank=rerank)
        ids = [c['id'] for c in engine.search('단백질 구조는 좋은데 로봇은 싫어')['labs']]
        self.assertNotEqual(ids[0], self.labs[4])

    def test_a_lab_about_a_dislike_is_left_out_even_from_the_first_three(self):
        disliked = self.catalog.profiles[self.labs[4]]['lab_name']

        def rerank(q):
            if q['query'] == '로봇':
                return [0.95 if d.startswith(disliked) else 0.0 for d in q['documents']]
            return [0.8 if d.startswith(disliked) else 0.001 for d in q['documents']]
        engine, _ = self.engine({'단백질 구조': self.flat(self.labs[4], 0.5), '로봇': {lid: 0.1 for lid in self.labs}}, rerank=rerank)
        result = engine.search('단백질 구조는 좋은데 로봇은 싫어')
        self.assertNotIn(self.labs[4], [c['id'] for c in result['labs']])
        self.assertEqual(result['excluded'], 1)
        engine._memo.clear()
        engine.dislike_exclude = False
        self.assertIn(self.labs[4], [c['id'] for c in engine.search('단백질 구조는 좋은데 로봇은 싫어')['labs']])  # off: discounted only

    def test_a_course_link_is_a_small_plus_on_the_reranker_probability(self):
        linked = {'x': (0.9, None, 'teaches')}
        judged = {'a': 0.9, 'b': 0.3, 'x': 0.25, 'c': 0.01}
        self.assertEqual(RagQueryEngine.course_plus(linked, ['a', 'b', 'c', 'd'], judged, bonus=0.1), ['a', 'x', 'b', 'c', 'd'])
        self.assertEqual(RagQueryEngine.course_plus(linked, ['a', 'b', 'c', 'd'], judged, bonus=0.0)[:3], ['a', 'b', 'x'])

    def test_a_broad_dislike_only_costs_labs_closer_to_it_than_to_the_likes(self):
        from curri.curated_query_engine import penalized_z
        scores, dislike = {'a': 0.9, 'b': 0.5, 'c': 0.4}, {'a': 0.8, 'b': 0.7, 'c': 0.1}
        liked = {'a': 0.9, 'b': 0.5, 'c': 0.4}
        self.assertLess(penalized_z(scores, [dislike])['a'], penalized_z(scores, [dislike], liked)['a'])
        self.assertLess(penalized_z(scores, [dislike], liked)['b'], penalized_z(scores, [])['b'])

    def test_course_labs_count_half_beside_other_interests(self):
        linked = {'x': (0.9, None, 'teaches'), 'y': (0.8, None, 'similar')}
        self.assertEqual(RagQueryEngine.rag_fuse(linked, False, ['a', 'b', 'c'])[:4], ['a', 'b', 'c', 'x'])
        self.assertEqual(RagQueryEngine.rag_fuse(linked, True, ['a', 'b'])[0], 'x')

    def test_the_llm_parse_replaces_the_rule_reading_and_can_refuse(self):
        from curri.rag.parse_llm import validate
        engine, broker = self.engine({'단백질 구조': self.flat(self.labs[3]), '로봇': self.flat(self.labs[4], 0.1)})
        engine.parser = lambda text, remote=True: validate({}, {'likes': ['단백질 구조'], 'dislikes': ['로봇'], 'methods_like': [],
                                                               'methods_dislike': [], 'courses': [], 'intent': 'search'})
        result = engine.search('단백질 구조는 끌리는데 로봇은 체질이 아니에요')
        self.assertEqual(result['interpretation'], {'likes': ['단백질 구조'], 'dislikes': ['로봇']})
        self.assertTrue(result['labs'])
        engine.parser = lambda text, remote=True: validate({}, {'likes': [], 'dislikes': [], 'methods_like': [], 'methods_dislike': [],
                                                               'courses': [], 'intent': 'career'})
        calls = len(broker.calls)
        result = engine.search('컨택 메일은 언제 보내요?')
        self.assertEqual((result['intent'], result['labs']), ('career', []))
        self.assertTrue(result['message'])
        self.assertEqual(len(broker.calls), calls)  # a refusal reaches no worker
        engine.parser = lambda text, remote=True: validate({}, {'likes': [], 'dislikes': [], 'methods_like': [], 'methods_dislike': [],
                                                               'courses': [], 'intent': 'too_broad'})
        self.assertEqual(engine.search('단백질 구조')['intent'], 'search')  # 'too broad' for a query the rules search: rule parse
        engine.parser = lambda text, remote=True: validate({}, {'likes': [], 'dislikes': [], 'methods_like': [], 'methods_dislike': [],
                                                               'courses': [], 'intent': 'nonsense'})
        self.assertEqual(engine.search('단백질 구조')['intent'], 'search')  # so is 'nonsense' ('os' live, 2026-11-29)
        engine.parser = lambda text, remote=True: None  # worker off: the rule parse
        self.assertEqual(engine.search('단백질 구조 연구')['interpretation']['likes'], ['단백질 구조 연구'])

    def test_the_llm_parse_keeps_the_invariants(self):
        from curri.rag.parse_llm import validate
        out = validate({}, {'likes': ['로봇', 'x', '로봇', 'AI'], 'dislikes': ['ai'], 'methods_like': ['시뮬레이션'],
                            'methods_dislike': ['동물실험'], 'courses': [], 'intent': 'search'})
        self.assertEqual(out['likes'], ['로봇'])  # one letter, duplicate and the disliked 'AI' dropped
        self.assertEqual(out['dislikes'], ['ai', '동물실험'])  # a disliked way of working is a dislike for the reranker
        self.assertEqual(validate({}, {'likes': [], 'dislikes': ['수학'], 'methods_like': [], 'methods_dislike': [],
                                       'courses': [], 'intent': 'search'})['intent'], 'need_likes')
        with self.assertRaises(ValueError):
            validate({}, {'likes': [], 'intent': 'maybe'})

    def test_the_dislikes_only_merge_keeps_the_rule_likes_it_did_not_misread(self):
        from curri.curated_query_engine import classify_curated_query
        from curri.rag.parse_llm import merge, validate
        llm = lambda likes, dislikes: validate({}, {'likes': likes, 'dislikes': dislikes, 'methods_like': [], 'methods_dislike': [],
                                                    'courses': [], 'intent': 'search'})
        text = '생성모델 좋아하고 분류 문제는 지겨워요'
        out = merge(classify_curated_query(text), llm(['생성모델'], ['분류 문제']), 'dislikes')
        self.assertEqual((out['likes'], out['dislikes'], out['intent']), (['생성모델'], ['분류 문제'], 'search'))
        out = merge(classify_curated_query('바이오 싫음. 반도체도 싫음'), llm([], ['바이오', '반도체']), 'dislikes')
        self.assertEqual((out['likes'], out['intent']), ([], 'need_likes'))

    def test_each_quality_switch_can_be_turned_off_for_measurement(self):
        switches = ('dislike_gate', 'dislike_rerank', 'course_judging', 'clean_rerank_query', 'rerank_floor', 'badge_floor',
                    'dislike_exclude', 'course_bonus')
        sent = []
        engine, _ = self.engine({'단백질 구조': self.flat(self.labs[3], 0.9), '로봇': self.flat(self.labs[4], 0.1)},
                                rerank=lambda q: sent.append(q['query']) or [0.9] + [0.001] * (len(q['documents']) - 1))
        for name in switches:
            self.assertTrue(getattr(engine, name))
            setattr(engine, name, False)
        result = engine.search('단백질 구조 만드는 연구는 좋은데 로봇은 싫어')
        self.assertEqual(len(result['labs']), 10)  # no floor
        self.assertEqual(len(sent), 1)  # no separate dislike query
        self.assertIn('만드는', sent[0])  # query not cleaned
        self.assertTrue(all(isinstance(c['matched_topics'], list) for c in result['labs']))

    def test_the_reranker_query_drops_words_without_a_topic(self):
        from curri.rag.rerank import query
        self.assertEqual(query(['NeRF 같은 거 너무 멋있어 보여', '모터 구동 어디서 해']), 'NeRF, 모터 구동')

    def test_a_chunk_closer_to_a_dislike_is_neither_evidence_nor_a_match(self):
        lab = self.labs[3]
        topic = self.catalog.card(lab)['topics'][0]
        likes = self.flat(lab, 0.5)  # this lab 0.95
        engine, _ = self.engine({'단백질 구조': likes, '로봇': {lid: 0.1 for lid in self.labs}})
        engine.retriever.chunks[f'c-{lab}']['meta'] = {'heading': topic['label']}
        card = next(c for c in engine.search('단백질 구조는 좋은데 로봇은 싫어')['labs'] if c['id'] == lab)
        self.assertEqual(card['evidence'][0]['chunk_id'], f'c-{lab}')
        self.assertIn(topic['id'], card['matched_topics'])
        engine, _ = self.engine({'단백질 구조': likes, '로봇': {lid: 0.99 if lid == lab else 0.1 for lid in self.labs}})
        engine.retriever.chunks[f'c-{lab}']['meta'] = {'heading': topic['label']}
        found = [c for c in engine.search('단백질 구조는 좋은데 로봇은 싫어')['labs'] if c['id'] == lab]
        for card in found:  # the lab may drop out of the list altogether
            self.assertFalse(any(e.get('chunk_id') == f'c-{lab}' for e in card['evidence']))
            self.assertNotIn(topic['id'], card['matched_topics'])

    def test_course_cards_the_search_did_not_find_still_list_matched_areas(self):
        # The page reads matched_topics on every card; a course lab outside the scored labs used to lack it.
        engine, _ = self.engine({'x': self.flat(self.labs[3])})
        labs = engine.search('데이터구조, 알고리즘 수업이 재밌었음')['labs']
        course = [c for c in labs if c['connection'] == 'course' and c['id'] not in self.labs]
        self.assertTrue(course)
        self.assertTrue(all(isinstance(c.get('matched_topics'), list) for c in labs))

    def test_refusals_never_reach_the_worker(self):
        engine, broker = self.engine({})
        self.assertEqual(engine.search('ㅋㅋㅋ')['intent'], 'nonsense')
        self.assertEqual(broker.calls, [])

    def test_the_llm_parse_replaces_the_rule_reading_and_can_refuse(self):
        from curri.rag.parse_llm import validate
        engine, broker = self.engine({'단백질 구조': self.flat(self.labs[3]), '로봇': self.flat(self.labs[4], 0.1)})
        engine.parser = lambda text, remote=True: validate({}, {'likes': ['단백질 구조'], 'dislikes': ['로봇'], 'methods_like': [],
                                                               'methods_dislike': [], 'courses': [], 'intent': 'search'})
        result = engine.search('단백질 구조는 끌리는데 로봇은 체질이 아니에요')
        self.assertEqual(result['interpretation'], {'likes': ['단백질 구조'], 'dislikes': ['로봇']})
        self.assertTrue(result['labs'])
        engine.parser = lambda text, remote=True: validate({}, {'likes': [], 'dislikes': [], 'methods_like': [], 'methods_dislike': [],
                                                               'courses': [], 'intent': 'career'})
        calls = len(broker.calls)
        result = engine.search('컨택 메일은 언제 보내요?')
        self.assertEqual((result['intent'], result['labs']), ('career', []))
        self.assertTrue(result['message'])
        self.assertEqual(len(broker.calls), calls)  # a refusal reaches no worker
        engine.parser = lambda text, remote=True: validate({}, {'likes': [], 'dislikes': [], 'methods_like': [], 'methods_dislike': [],
                                                               'courses': [], 'intent': 'too_broad'})
        self.assertEqual(engine.search('단백질 구조')['intent'], 'search')  # 'too broad' for a query the rules search: rule parse
        engine.parser = lambda text, remote=True: validate({}, {'likes': [], 'dislikes': [], 'methods_like': [], 'methods_dislike': [],
                                                               'courses': [], 'intent': 'nonsense'})
        self.assertEqual(engine.search('단백질 구조')['intent'], 'search')  # so is 'nonsense' ('os' live, 2026-11-29)
        engine.parser = lambda text, remote=True: None  # worker off: the rule parse
        self.assertEqual(engine.search('단백질 구조 연구')['interpretation']['likes'], ['단백질 구조 연구'])

    def test_the_llm_parse_keeps_the_invariants(self):
        from curri.rag.parse_llm import validate
        out = validate({}, {'likes': ['로봇', 'x', '로봇', 'AI'], 'dislikes': ['ai'], 'methods_like': ['시뮬레이션'],
                            'methods_dislike': ['동물실험'], 'courses': [], 'intent': 'search'})
        self.assertEqual(out['likes'], ['로봇'])  # one letter, duplicate and the disliked 'AI' dropped
        self.assertEqual(out['dislikes'], ['ai', '동물실험'])  # a disliked way of working is a dislike for the reranker
        self.assertEqual(validate({}, {'likes': [], 'dislikes': ['수학'], 'methods_like': [], 'methods_dislike': [],
                                       'courses': [], 'intent': 'search'})['intent'], 'need_likes')
        with self.assertRaises(ValueError):
            validate({}, {'likes': [], 'intent': 'maybe'})

    def test_the_dislikes_only_merge_keeps_the_rule_likes_it_did_not_misread(self):
        from curri.curated_query_engine import classify_curated_query
        from curri.rag.parse_llm import merge, validate
        llm = lambda likes, dislikes: validate({}, {'likes': likes, 'dislikes': dislikes, 'methods_like': [], 'methods_dislike': [],
                                                    'courses': [], 'intent': 'search'})
        text = '생성모델 좋아하고 분류 문제는 지겨워요'
        out = merge(classify_curated_query(text), llm(['생성모델'], ['분류 문제']), 'dislikes')
        self.assertEqual((out['likes'], out['dislikes'], out['intent']), (['생성모델'], ['분류 문제'], 'search'))
        out = merge(classify_curated_query('바이오 싫음. 반도체도 싫음'), llm([], ['바이오', '반도체']), 'dislikes')
        self.assertEqual((out['likes'], out['intent']), ([], 'need_likes'))

    def test_a_class_the_llm_names_joins_the_likes_and_is_reported(self):
        from curri.curated_query_engine import classify_curated_query
        from curri.rag.parse_llm import merge, validate
        text = '운영체제 들을 때 즐거웠고 분산 시스템이 궁금해요. 웹 개발은 별로예요'
        llm = validate({}, {'likes': ['분산 시스템'], 'dislikes': ['웹 개발'], 'methods_like': [], 'methods_dislike': [],
                            'courses': ['운영체제'], 'intent': 'search'})
        out = merge(classify_curated_query(text), llm)
        self.assertEqual((out['likes'], out['courses'], out['dislikes']), (['운영체제', '분산 시스템'], ['운영체제'], ['웹 개발']))
        llm = validate({}, {'likes': ['운영체제', '분산 시스템'], 'dislikes': ['선형대수'], 'methods_like': [], 'methods_dislike': [],
                            'courses': ['운영 체제', '선형대수'], 'intent': 'search'})
        out = merge(classify_curated_query(text), llm)  # a class also listed as a like is kept once; a disliked class is no like
        self.assertEqual((out['likes'], out['courses']), (['운영 체제', '분산 시스템'], ['운영 체제']))

    def test_a_wanted_way_of_working_is_searched_and_an_unnamed_class_is_only_reported(self):
        from curri.curated_query_engine import classify_curated_query
        from curri.rag.parse_llm import merge, validate
        text = '사람이 어떻게 인지하는지 궁금해. 확률 관련 수업들을 들었고 사람과 인터랙션 하는 연구실을 원해. 이론은 별로'
        llm = validate({}, {'likes': ['인간의 인지'], 'dislikes': ['이론'], 'methods_like': ['사람 대상 연구', '이론', '인간의 인지'],
                            'methods_dislike': [], 'courses': [], 'unnamed_courses': ['확률 관련 수업'], 'intent': 'search'})
        out = merge(classify_curated_query(text), llm)
        self.assertEqual((out['likes'], out['courses'], out['unnamed']), (['인간의 인지', '사람 대상 연구'], [], ['확률 관련 수업']))
        old = validate({}, {'likes': ['로봇'], 'dislikes': [], 'methods_like': [], 'methods_dislike': [], 'courses': [], 'intent': 'search'})
        self.assertEqual(merge(classify_curated_query('로봇'), old)['unnamed'], [])  # an answer made before the field existed

    def test_a_liked_way_of_working_counts_less_than_a_liked_topic(self):
        # lab 3 matches the topic, lab 4 the way of working more strongly: equal weights would put lab 4 first
        topic = {lid: 0.8 if lid == self.labs[3] else 0.6 if lid == self.labs[4] else 0.3 for lid in self.labs}
        engine, _ = self.engine({'단백질 구조': topic, '시뮬레이션': self.flat(self.labs[4], 0.3)})
        engine.method_weight = 0.3
        self.assertEqual(engine.ranked(['단백질 구조', '시뮬레이션'], [], weak=('시뮬레이션',))[0][0], self.labs[3])
        engine.method_weight = 1.0
        self.assertEqual(engine.ranked(['단백질 구조', '시뮬레이션'], [], weak=('시뮬레이션',))[0][0], self.labs[4])
        engine.method_weight = 0.3  # only ways of working: they are the search
        self.assertEqual(engine.ranked(['시뮬레이션'], [], weak=('시뮬레이션',))[0][0], self.labs[4])

    def test_a_dislike_costs_a_share_and_removes_no_lab(self):
        from curri.curated_query_engine import avoided_z, weighed
        likes = {'a': 0.9, 'b': 0.8, 'c': 0.3, 'd': 0.2}
        robot = {'a': 0.9, 'b': 0.1, 'c': 0.1, 'd': 0.1}
        self.assertEqual(weighed(likes, [], 0.3)[0], 'a')
        self.assertEqual(weighed(likes, [robot], 0.3)[:2], ['b', 'a'])  # lowered, and still in the list
        self.assertEqual(len(weighed(likes, [robot], 0.3)), 4)
        # two wordings of one dislike count once: the closest one
        self.assertEqual(avoided_z(list(likes), [robot, robot]), avoided_z(list(likes), [robot]))
        self.assertEqual(avoided_z(list(likes), [robot])['b'], 0.0)  # below average for the dislike: no cost, no bonus
        # a lab whose topic label holds the disliked word stays in the search's ranking
        lab = self.labs[3]
        engine, _ = self.engine({'단백질 구조': self.flat(lab)})
        engine.dislike_weight = 0.3  # the softer dislike is a switch (CURRI_DISLIKE_WEIGHT); off by default
        word = engine.catalog.profiles[lab]['topics'][0]['label_ko']
        query = {'norm': '단백질 구조', 'likes': ['단백질 구조'], 'dislikes': [word], 'message': None, 'uncertain': False, 'raw': '단백질 구조'}
        self.assertIn(lab, [card['id'] for card in engine.rag_search(query, True)['labs']])
        engine.dislike_weight = None  # the default (graded) rule removes it
        engine._memo.clear()
        self.assertNotIn(lab, [card['id'] for card in engine.rag_search(query, True)['labs']])

    def test_read_is_the_parse_a_search_uses(self):
        from curri.rag.parse_llm import validate
        engine, _ = self.engine({'단백질 구조': self.flat(self.labs[3])})
        waits = []
        def parser(text, remote=True, wait=None):
            waits.append((remote, wait))
            return validate({}, {'likes': ['단백질 구조'], 'dislikes': ['로봇'], 'methods_like': [], 'methods_dislike': [],
                                 'courses': [], 'intent': 'search'})
        engine.parser = parser
        read = engine.read('단백질 구조는 끌리는데 로봇은 체질이 아니에요', True, True, 15.0)
        self.assertEqual((read['parser'], read['likes'], read['dislikes']), ('llm', ['단백질 구조'], ['로봇']))
        self.assertEqual(engine.search('단백질 구조는 끌리는데 로봇은 체질이 아니에요')['interpretation'], {'likes': read['likes'], 'dislikes': read['dislikes']})
        self.assertEqual(waits, [(True, 15.0), (True, None)])
        engine.parser = lambda text, remote=True: None
        self.assertNotIn('parser', engine.read('단백질 구조 연구'))
        engine.parser = lambda text, remote=True: validate({}, {'likes': [], 'dislikes': [], 'methods_like': [], 'methods_dislike': [],
                                                               'courses': [], 'intent': 'too_broad'})
        self.assertEqual(engine.read('단백질 구조 연구')['parser'], 'rules')  # answered, and the rule parse kept


if __name__ == '__main__':
    unittest.main()


class BrokerCacheTests(unittest.TestCase):
    def test_cache_is_bounded_by_size_and_the_table_by_rows(self):
        from curri import embed_broker
        with tempfile.TemporaryDirectory() as tmp:
            store = Store(Path(tmp) / 'app.sqlite')
            saved = embed_broker.MAX_CACHE_BYTES, embed_broker.MAX_STORED, embed_broker.PRUNE_EVERY
            embed_broker.MAX_CACHE_BYTES, embed_broker.MAX_STORED, embed_broker.PRUNE_EVERY = 200, 3, 1
            try:
                broker = embed_broker.EmbedBroker('t', store=store)
                for n in range(6):
                    broker.answer(n, ['a', 'b'], {f'p{n}': [0.1, 0.2]}, {f'p{n}': [0, 1]})
                self.assertLessEqual(broker.bytes, 200)
                self.assertIn('p5', broker.cache)
                self.assertNotIn('p0', broker.cache)
                with store.db() as db:
                    self.assertLessEqual(db.execute('SELECT COUNT(*) FROM phrase_sims').fetchone()[0], 4)
            finally:
                embed_broker.MAX_CACHE_BYTES, embed_broker.MAX_STORED, embed_broker.PRUNE_EVERY = saved
