import unittest

from curri.rag import reasons


class ReasonTests(unittest.TestCase):
    def test_reason_jobs_use_the_reading_and_the_evidence_only(self):
        cards = [{'id': 'a', 'department': '컴공', 'evidence': [{'snippet': 'robot vision for grasping'}]}, {'id': 'b', 'evidence': []}]
        job = reasons.payload(['로봇 비전'], ['웻랩'], cards)
        self.assertEqual(job['check']['ids'], ['a'])
        self.assertIn('robot vision', job['prompt'])
        self.assertEqual(reasons.validate(job, {'items': [{'id': 'a', 'reason': '로봇이 물체를 집는 비전 연구를 해서 관심과 이어져요.'},
                                                          {'id': 'x', 'reason': '없는 연구실이에요 없는 연구실이에요'}]})['reasons'],
                         {'a': '로봇이 물체를 집는 비전 연구를 해서 관심과 이어져요.'})
        with self.assertRaises(ValueError):
            reasons.validate(job, {'items': [{'id': 'a', 'reason': '짧음'}]})
        self.assertIsNone(reasons.payload([], [], cards))


if __name__ == '__main__':
    unittest.main()
