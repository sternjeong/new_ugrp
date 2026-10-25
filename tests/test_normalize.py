import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import normalize as n  # noqa: E402


class LabNameTests(unittest.TestCase):
    def check(self, raw, full, acronym=None, alias=None, unsure=False):
        got = n.split_en_name(raw)
        self.assertEqual((got['full'], got['acronym'], got['alias'], got['unsure']), (full, acronym, alias, unsure), raw)

    def test_full_then_acronym(self):
        self.check('Artificial Complex Oxide Lab (ACOL)', 'Artificial Complex Oxide Lab', 'ACOL')
        self.check('Programming Languages (PL) Lab', 'Programming Languages Lab', 'PL Lab')
        self.check('System & Economic Decision Analytics (SEA) Lab.', 'System & Economic Decision Analytics Lab', 'SEA Lab')
        self.check('Innovative Device Engineering and Application(IDEA) Lab', 'Innovative Device Engineering and Application Lab', 'IDEA Lab')
        self.check('Center of Smart Display & Soft Electronics (CSS Research Group)', 'Center of Smart Display & Soft Electronics', 'CSS Research Group')

    def test_acronym_then_full(self):
        self.check('SMART(Sustainable Materials & Advanced Renewable Technologies) Lab',
                   'Sustainable Materials & Advanced Renewable Technologies Lab', 'SMART Lab')
        self.check('ACHES LAB (Advanced Chemical Hydrogen Energy and Storage Laboratory)',
                   'Advanced Chemical Hydrogen Energy and Storage Laboratory', 'ACHES Lab')
        self.check('eCatLab (Electrocatalysis Laboratory)', 'Electrocatalysis Laboratory', 'eCatLab')
        self.check('Com-X(Communications Research Lab)', 'Communications Research Lab', 'Com-X')
        self.check('THE System (Thermal-Hydraulics and Energy system) lab', 'Thermal-Hydraulics and Energy system Lab', 'THE System Lab')

    def test_slash_form(self):
        self.check('Statistics and Data Science / SDS / Lab.', 'Statistics and Data Science Lab', 'SDS Lab')
        self.check('Experience Design & Engineering / EDEN', 'Experience Design & Engineering', 'EDEN')

    def test_alias_is_not_an_acronym(self):
        self.check('Data Systems Lab (Big Data Lab)', 'Data Systems Lab', alias='Big Data Lab')
        self.check('Molecular Cluster Structural Chemistry Laboratory (Seo Research Group)',
                   'Molecular Cluster Structural Chemistry Laboratory', alias='Seo Research Group')

    def test_short_name_only(self):
        self.check('HERO Lab', None, 'HERO Lab')
        self.check('MAGIC LAB', None, 'MAGIC Lab')
        self.check('SEOL', None, 'SEOL')
        self.check('ComputerVision Lab', 'ComputerVision Lab')  # two words written together, not an acronym

    def test_capitals(self):
        self.check('PROJECT MANAGEMENT & SYSTEMS ENGINEERING LAB', 'Project Management & Systems Engineering Lab')
        self.check('LEE RESEARCH GROUP', 'Lee Research Group')
        self.check('KWON LAB', 'Kwon Lab')
        self.check('Smart Soft Materials lab', 'Smart Soft Materials Lab')
        self.check('Catalyst & Organic Synthesis Lab.', 'Catalyst & Organic Synthesis Lab')

    def test_unsure_goes_to_a_person(self):
        self.assertTrue(n.split_en_name('Computational Metallurgy Laboratory in GIFT  Advanced Structural Alloy Laboratory in MSE')['unsure'])
        self.assertTrue(n.split_en_name("MIcrobial MEtabolite Signal Transduction MIMEst (Ara's Lab)")['unsure'])

    def test_display_name(self):
        self.assertEqual(n.display_name('기계학습 연구실', None, 'ML Lab', None), '기계학습 연구실 (ML Lab)')
        self.assertEqual(n.display_name(None, 'Data Systems Lab', None, 'Big Data Lab'), 'Data Systems Lab (Big Data Lab)')
        self.assertEqual(n.display_name(None, None, 'HERO Lab', None), 'HERO Lab')

    def test_acronym_candidates_come_from_the_text(self):
        body = 'CTRL\nControl Theory Robotics and Learning Lab at POSTECH'
        self.assertIn('Control Theory Robotics and Learning', n.acronym_candidates('CTRL', body))
        self.assertEqual(n.acronym_candidates('CTRL', 'nothing here'), [])


class AreaTests(unittest.TestCase):
    def test_bullets_and_trailing_period(self):
        self.assertEqual(n.area('•Tissue development')['name'], 'Tissue development')
        self.assertEqual(n.area('- Stem cell biology')['name'], 'Stem cell biology')
        self.assertEqual(n.area('Human pose estimation.')['name'], 'Human pose estimation')

    def test_unchanged_area_keeps_no_raw(self):
        a = n.area('Graph Neural Networks')
        self.assertIsNone(a['raw'])
        self.assertEqual(n.area('- Aging')['raw'], '- Aging')

    def test_heading_and_sentence(self):
        self.assertEqual(n.area('Methods:')['kind'], 'heading')
        self.assertEqual(n.area('•Studying the effects of aging-induced changes in stem cells on delayed wound healing.')['kind'], 'sentence')
        self.assertEqual(n.area('Diverse Frontiers: Ferro- & Flexoelectricity to Spin-orbitronics & Superconductivity')['kind'], 'area')

    def test_two_languages(self):
        a = n.area('Regenerative Medicine (재생의학)')
        self.assertEqual((a['name_en'], a['name_ko']), ('Regenerative Medicine', '재생의학'))

    def test_capitals_keep_acronyms(self):
        self.assertEqual(n.area('MEMS/NEMS')['name'], 'MEMS/NEMS')
        self.assertEqual(n.area('TRANSITION METAL DICHALCOGENIDE (TMDC)')['name'], 'Transition Metal Dichalcogenide (TMDC)')
        self.assertEqual(n.area('SUPERCONDUCTIVITY FROM FIRST PRINCIPLES METHODS')['name'], 'Superconductivity from First Principles Methods')

    def test_duplicates_after_cleaning(self):
        self.assertEqual(len(n.areas(['Aging', '- aging', 'Aging.'])), 1)


class ValueTests(unittest.TestCase):
    def test_url_drops_only_session_parameters(self):
        self.assertEqual(n.url('http://www.sidp.kr/index.php?hCode=RESEARCH_03_02&PHPSESSID=89b4'), 'http://www.sidp.kr/index.php?hCode=RESEARCH_03_02')
        self.assertEqual(n.url('https://sites.google.com/view/jesungkoh?pli=1&authuser=0'), 'https://sites.google.com/view/jesungkoh')
        kept = 'https://hss.postech.ac.kr/sub02/sub0101.php?bn_no=4288&bn_category=%EC%A0%84%EC%9E%84%EA%B5%90%EC%88%98'
        self.assertEqual(n.url(kept), kept)
        self.assertEqual(n.url(' http://ml.postech.ac.kr '), 'http://ml.postech.ac.kr')

    def test_text_keeps_content(self):
        self.assertEqual(n.text('a  \r\n\r\n\r\n\r\nb​'), 'a\n\nb')
        self.assertIsNone(n.text('   '))

    def test_department(self):
        self.assertEqual(n.department('인문사회과학부'), '인문사회학부')
        self.assertEqual(n.department('물리학과'), '물리학과')


if __name__ == '__main__':
    unittest.main()
