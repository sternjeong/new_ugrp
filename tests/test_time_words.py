import unittest

from curri.curated_catalog import search_terms, snippet
from curri.curated_query_engine import classify_curated_query


class TimeWordTests(unittest.TestCase):
    def test_time_is_no_topic_but_time_topics_are(self):
        self.assertEqual(classify_curated_query('수업 시간에 배운 제어공학이 재밌었어요')['likes'], ['제어공학'])
        self.assertNotIn('시간', search_terms('시간에 따라 변하는 신호 처리'))
        self.assertIn('시간해상도', search_terms('시간 해상도 높은 이미징'))
        self.assertIn('해상도', search_terms('해상도'))  # '도' is part of the word, not a particle
        self.assertIn('realtime', search_terms('실시간 영상')['실시간'])
        self.assertEqual(snippet('우리는 실시간 제어를 한다.', [v for vs in search_terms('시간에 따라 변하는').values() for v in vs])[1], [])


if __name__ == '__main__':
    unittest.main()
