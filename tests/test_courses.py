import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import build_courses as b  # noqa: E402


class MaskTest(unittest.TestCase):
    def masked(self, s):
        counts = Counter()
        return b.mask(s, counts), counts

    def test_contacts_are_masked(self):
        out, counts = self.masked('조교 김민우 kmwolive@postech.ac.kr, 054-279-2390 / 문의: 행정팀 279-2712')
        self.assertNotIn('@', out)
        self.assertNotIn('279-', out)
        self.assertEqual((counts['email'], counts['phone']), (1, 2))

    def test_class_access_details_are_masked(self):
        out, counts = self.masked('Zoom: https://postech-ac-kr.zoom.us/j/85039383375?pwd=abc\n회의 ID: 850 3938 3375  암호: 364231')
        self.assertNotIn('zoom.us', out)
        self.assertNotIn('3375', out)
        self.assertNotIn('364231', out)
        self.assertEqual(counts['access'], 3)

    def test_years_course_numbers_and_urls_stay(self):
        s = 'the Reform of MIT, 1930-1957; Math 621-2020 notes; arxiv.org/pdf/0706.3188.pdf'
        self.assertEqual(self.masked(s)[0], s)


class FieldTest(unittest.TestCase):
    def test_placeholder_description_is_missing(self):
        self.assertIsNone(b.description({'description': '.', 'Lesson Objectives': '.'}))
        self.assertEqual(b.description({'description': 'Linear algebra\r\nbasics'}), 'Linear algebra\nbasics')


class LinkTest(unittest.TestCase):
    professors = {
        '김영진': [{'id': 'ee', 'professor': {'departments': ['전자전기공학과']}},
                {'id': 'me', 'professor': {'departments': ['기계공학과']}}],
        '박수진': [{'id': 'cs', 'professor': {'departments': ['컴퓨터공학과', '인공지능대학원']}}],
    }

    def test_department_tells_namesakes_apart(self):
        self.assertEqual(b.link('김영진', '기계공학과', 'department', self.professors),
                         {'name': '김영진', 'lab_id': 'me', 'basis': 'name_and_department'})
        self.assertEqual(b.link('김영진', '융합대학원', 'program', self.professors)['basis'], 'namesake_unresolved')

    def test_unique_name_links_across_departments(self):
        self.assertEqual(b.link('박수진', '융합대학원', 'program', self.professors)['basis'], 'name_only_unique')
        self.assertEqual(b.link('박수진', '인공지능대학원', 'department', self.professors)['basis'], 'name_and_department')
        self.assertEqual(b.link('홍길동', '수학과', 'department', self.professors)['basis'], 'not_in_lab_data')

    def test_renamed_department_maps_to_the_lab_name(self):
        table = b.units({'units': {'의공학과': {'kind': 'department', 'former_names': ['IT융합공학과']}}})
        self.assertEqual(table['IT융합공학과'], ('의공학과', 'department'))


if __name__ == '__main__':
    unittest.main()
