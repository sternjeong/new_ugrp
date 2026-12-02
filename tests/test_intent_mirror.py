import unittest

from curri.intent_mirror import build_mirror, build_reading, clean_slots, course_names, course_pick

LONG = ('드론이나 로봇처럼 전력이 제한된 기기에서 추론할 때 정보를 줄이는 연구가 궁금해요. '
        'Python으로 빠르게 만들어 보고 피드백을 받는 방식이 좋아요. '
        '5개월 인턴이라 요구 사항이 너무 많은 곳은 부담돼요. 결과물은 실제로 움직이는 데모면 좋겠어요.')


class FakeCatalog:
    """Knows one class, the way CuratedCatalog.courses_named answers."""
    def courses_named(self, phrases, cue):
        return [({'code': 'CSED312', 'title': '운영체제'}, True)] if phrases == ['운영체제'] else []


class ReadingTest(unittest.TestCase):
    def test_a_phrase_written_as_a_class_is_a_course_and_the_rest_are_topics(self):
        reading = build_reading('운영체제 수업이 재밌었어요. 분산 시스템이 궁금해요. 회로 설계는 별로예요.',
                                likes=['운영체제', '분산 시스템'], dislikes=['회로 설계'], catalog=FakeCatalog())
        self.assertEqual(reading['courses'], [{'phrase': '운영체제', 'found': [{'code': 'CSED312', 'name': '운영체제', 'pick': '운영체제', 'exact': True}]}])
        self.assertEqual([t['phrase'] for t in reading['topics']], ['분산 시스템'])
        self.assertEqual(reading['avoid'], ['회로 설계'])
        self.assertEqual(reading['unnamed'], [])
        self.assertEqual(build_reading('확률 관련 수업을 들었어요.', likes=['확률'], unnamed=['확률 관련 수업'])['unnamed'], ['확률 관련 수업'])

    def test_a_class_the_catalog_does_not_know_is_reported_as_not_found(self):
        reading = build_reading('동역학 수업이 재밌었어요.', likes=['동역학'], catalog=FakeCatalog())
        self.assertEqual(reading['courses'], [{'phrase': '동역학', 'found': []}])

    def test_a_topic_sharing_a_class_name_stays_a_topic_and_names_the_class(self):
        topic = build_reading('운영체제가 궁금해요.', likes=['운영체제'], catalog=FakeCatalog())['topics'][0]
        self.assertEqual((topic['phrase'], topic['course']), ('운영체제', '운영체제'))

    def test_a_class_the_parser_named_is_a_course_whatever_the_wording(self):
        reading = build_reading('운영체제 들을 때 즐거웠고 분산 시스템이 궁금해요.', likes=['운영 체제', '분산 시스템'],
                                catalog=FakeCatalog(), courses=['운영체제'])
        self.assertEqual(([c['phrase'] for c in reading['courses']], [t['phrase'] for t in reading['topics']]), (['운영 체제'], ['분산 시스템']))

    def test_a_class_title_is_offered_in_the_form_the_lookup_reads_exactly(self):
        self.assertEqual([course_pick(t) for t in ('일반물리(H): 역학과 파동', '반도체 소자 I', '유기화학II', '운영체제')], ['일반물리', '반도체 소자', '유기화학', '운영체제'])

        class Two:
            courses = [{'title': '유기화학I'}, {'title': '유기화학II'}, {'title': '운영체제'}]
        self.assertEqual(course_names(Two()), ['운영체제', '유기화학'])

    def test_broad_and_long_topics_are_marked(self):
        long = '드론이나 로봇처럼 전력이 제한된 기기에서 추론할 때 정보를 줄이는 방법'
        topics = build_reading(f'AI랑 {long}이 궁금해요.', likes=['AI', long])['topics']
        self.assertEqual([(t['broad'], t['long']) for t in topics], [(True, False), (False, True)])


class IntentMirrorTest(unittest.TestCase):
    def test_short_text_gets_no_mirror(self):
        self.assertIsNone(build_mirror('로봇 제어가 궁금해요', likes=['로봇 제어']))

    def test_confirm_step_always_gets_all_dimensions(self):
        mirror = build_mirror('로봇 좋아요', likes=['로봇'], always=True)
        self.assertEqual([s['key'] for s in mirror['slots']], ['topic'])
        self.assertEqual(mirror['missing'], ['하고 싶은 방식', '만들고 싶은 결과', '환경·조건'])
        self.assertEqual(build_mirror('아무거나', always=True)['slots'], [])

    def test_long_text_naming_one_dimension_gets_no_mirror(self):
        text = '로봇 제어가 궁금해요. ' * 6
        self.assertIsNone(build_mirror(text, likes=['로봇 제어']))

    def test_every_value_and_quote_comes_from_the_text(self):
        mirror = build_mirror(LONG, likes=['전력이 제한된 기기 추론'])
        self.assertIsNotNone(mirror)
        for slot in mirror['slots']:
            if slot['key'] != 'topic':
                for value in slot['values']:
                    self.assertIn(value, LONG)
            if slot['quote']:
                self.assertIn(slot['quote'], LONG)

    def test_dimensions_and_quotes(self):
        mirror = build_mirror(LONG, likes=['정보를 줄이는 연구'])
        slots = {s['key']: s for s in mirror['slots']}
        self.assertEqual(set(slots), {'topic', 'style', 'output', 'constraint'})
        self.assertIn('Python', slots['style']['values'])
        self.assertIn('데모', slots['output']['values'])
        self.assertIn('5개월', slots['constraint']['values'])
        self.assertTrue(slots['topic']['quote'].startswith('드론이나 로봇'))
        self.assertEqual(mirror['missing'], [])

    def test_unmentioned_dimensions_are_listed_missing_not_filled(self):
        text = '신약 개발에 AI를 쓰는 연구가 궁금하고, 파이썬으로 직접 만들어 보는 걸 좋아해요. 이번 방학에 해 보고 싶어요.'
        mirror = build_mirror(text, likes=['신약 개발 AI'])
        keys = {s['key'] for s in mirror['slots']}
        self.assertNotIn('output', keys)
        self.assertEqual(mirror['missing'], ['만들고 싶은 결과'])

    def test_english_words_do_not_trigger_keywords(self):
        text = 'I want a shipping API for packaging robots, and research on grip control for several weeks now.'
        self.assertIsNone(build_mirror(text, likes=['grip control']))

    def test_dislikes_are_passed_through_without_new_claims(self):
        mirror = build_mirror(LONG, likes=['정보를 줄이는 연구'], dislikes=['C++ 개발'])
        self.assertEqual(mirror['avoid'], ['C++ 개발'])

    def test_sentence_sized_topic_from_the_interpreter_is_not_shown(self):
        tail = '로봇처럼 전력이 제한된 환경에서 추론할 때 입력 정보를 본질만 남기는 연구 Python으로 빠르게 만들어 보고'
        mirror = build_mirror(LONG, likes=['드론', tail])
        topic = next(s for s in mirror['slots'] if s['key'] == 'topic')
        self.assertEqual(topic['values'], ['드론'])
        only_tail = build_mirror(LONG, likes=[tail])
        self.assertNotIn('topic', {s['key'] for s in only_tail['slots']})

    def test_long_sentence_quote_is_a_bounded_slice(self):
        text = '로봇 ' * 60 + '데모를 만들고 싶어요. 파이썬으로 설계하는 걸 좋아해요.'
        mirror = build_mirror(text)
        for slot in mirror['slots']:
            self.assertLessEqual(len(slot['quote']), 100)
            self.assertIn(slot['quote'], text)


class CleanSlotsTest(unittest.TestCase):
    def test_keeps_student_edits_trimmed_and_deduplicated(self):
        slots = [{'key': 'style', 'values': ['  Python ', 'Python', '직접   만들기']}, {'key': 'output', 'values': []}]
        self.assertEqual(clean_slots(slots), [{'key': 'style', 'label': '하고 싶은 방식', 'values': ['Python', '직접 만들기']}])

    def test_empty_list_clears(self):
        self.assertEqual(clean_slots([]), [])

    def test_rejects_unknown_keys_duplicates_and_oversize(self):
        for bad in ('x', [{'key': 'who_you_are', 'values': ['a']}], [{'key': 'style', 'values': ['a']}, {'key': 'style', 'values': ['b']}],
                    [{'key': 'style', 'values': ['가' * 41]}], [{'key': 'style', 'values': [1]}], [{'key': 'style', 'values': ['a'] * 9}], ['style']):
            with self.assertRaises(ValueError):
                clean_slots(bad)


if __name__ == '__main__':
    unittest.main()


class MultiSentenceTopicTests(unittest.TestCase):
    def test_topic_survives_when_other_sentences_name_style_and_conditions(self):
        from curri.curated_query_engine import classify_curated_query
        text = '로봇 비전을 연구하고 싶어요. 파이썬으로 빠르게 데모를 만들어 보고 싶고, 방학 동안 2개월 인턴이면 좋겠어요.'
        read = classify_curated_query(text)
        mirror = build_mirror(text, read['likes'], read['dislikes'])
        topic = next(s for s in mirror['slots'] if s['key'] == 'topic')
        self.assertEqual(topic['values'], ['로봇 비전'])
