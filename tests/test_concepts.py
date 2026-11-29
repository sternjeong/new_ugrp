import json
import tempfile
import unittest
from pathlib import Path

from curri.rag.concepts import LabConcepts, concepts_of, excluded_concepts


class ConceptTests(unittest.TestCase):
    def test_the_longest_word_names_the_concept(self):
        self.assertEqual(concepts_of('동물실험'), {'animal'})
        self.assertEqual(concepts_of('세포 배양'), {'cell_culture'})
        self.assertEqual(concepts_of('하드웨어 센서 개발'), {'hardware'})

    def test_a_field_naming_where_a_method_happens_is_the_method(self):
        self.assertEqual(concepts_of('배터리 반복 실험'), {'experiment'})
        self.assertEqual(concepts_of('생물 화학 다'), {'biology', 'chemistry'})

    def test_latin_words_match_whole_words_only(self):
        self.assertEqual(concepts_of('AI 붙인거'), {'ml'})
        self.assertEqual(concepts_of('sensor chair'), set())

    def test_a_concept_the_likes_name_is_not_excluded(self):
        self.assertEqual(excluded_concepts(['배터리 수명 예측'], ['배터리 실험']), [{'experiment'}])
        self.assertEqual(excluded_concepts(['실험 좋아요'], ['실험']), [])

    def test_only_excludable_concepts_and_all_of_a_phrase(self):
        self.assertEqual(excluded_concepts([], ['AI 반도체']), [])  # a field the table cannot exclude: the reranker's job
        self.assertEqual(excluded_concepts([], ['소자 공정', '웻랩']), [{'wetlab'}])

    def test_a_phrase_narrower_than_its_concept_excludes_nothing(self):
        self.assertEqual(excluded_concepts(['확률모형'], ['머신러닝 블랙박스']), [])
        self.assertEqual(excluded_concepts(['분석화학'], ['단순 반복 측정']), [])
        self.assertEqual(excluded_concepts(['뉴로모픽 하드웨어'], ['뇌과학 실험']), [])
        self.assertEqual(excluded_concepts(['배터리 ML'], ['실험 위주 연구', '순수 이론만']), [{'experiment'}, {'theory'}])

    def test_only_a_main_concept_leaves_a_lab_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'tags.json'
            path.write_text(json.dumps({'labs': {
                'wet': {'wetlab': {'level': 2, 'evidence': '세포배양'}},
                'dry': {'biology': {'level': 2, 'evidence': '시퀀싱'}, 'wetlab': {'level': 1, 'evidence': '협업'}}}}))
            tags = LabConcepts(path)
            self.assertEqual(tags.left_out(['wet', 'dry', 'none'], ['생물정보학'], ['wet lab']), {'wet': ['wetlab']})
            self.assertEqual(tags.left_out(['wet', 'dry'], ['생물정보학'], []), {})


if __name__ == '__main__':
    unittest.main()
