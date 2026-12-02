import unittest

from curri.intent_mirror import build_reading, course_names, course_pick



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


class MultiSentenceTopicTests(unittest.TestCase):
    def test_topic_survives_when_other_sentences_name_style_and_conditions(self):
        from curri.curated_query_engine import classify_curated_query
        text = '로봇 비전을 연구하고 싶어요. 파이썬으로 빠르게 데모를 만들어 보고 싶고, 방학 동안 2개월 인턴이면 좋겠어요.'
        read = classify_curated_query(text)
        self.assertIn('로봇 비전', read['likes'])  # read sentence by sentence: the topic is not swallowed by the rest


if __name__ == '__main__':
    unittest.main()
