import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'tools'))
import paper_identity as pi  # noqa: E402

PROF = {'name_ko': '김철홍', 'name_en': None}
LAB = {'id': 'lab1', 'professor': PROF, 'openalex': {'author_ids': ['A1']}, 'intro': {'text': ''}}
ORCID = '0000-0001-7249-1257'


def author(raw, aid=None, orcid=None, position='last', postech=False):
    return {'raw_author_name': raw, 'author': {'id': f'https://openalex.org/{aid}' if aid else None},
            'raw_orcid': f'https://orcid.org/{orcid}' if orcid else None, 'author_position': position,
            'institutions': [{'ror': 'https://ror.org/04xysgw12'}] if postech else []}


def work(i, title, year, authors, venue='Photoacoustics', kind='article', doi=None):
    return {'id': f'https://openalex.org/W{i}', 'title': title, 'publication_year': year, 'type': kind,
            'doi': doi, 'authorships': authors, 'primary_location': {'source': {'display_name': venue, 'type': 'journal'}}}


def listed(*entries):
    out = {}
    for title, year, venue in entries:
        out.setdefault(pi.key(title), []).append({'title': title, 'year': year, 'venue': venue})
    return out


def judge(works, lst, lab=LAB, reviews=None):
    rows, meta = pi.judge(lab, works, lst, reviews or {})
    return {r['work_id']: r for r in rows}, meta


T = ['Photoacoustic microscopy of the whole mouse brain in vivo',
     'Ultrasound localization microscopy with deep learning beamformers',
     'Label free histology by mid infrared photoacoustic imaging',
     'Wearable photoacoustic patch for continuous hemodynamic monitoring']


class EvidenceTest(unittest.TestCase):
    def test_list_title_year_and_author_name_confirm(self):
        rows, _ = judge([work(1, T[0], 2024, [author('Jin Young Kim'), author('Chulhong Kim', 'A1')])],
                        listed((T[0], 2024, 'Photoacoustics')))
        self.assertEqual(rows['W1']['status'], 'confirmed')
        self.assertEqual(rows['W1']['evidence'], ['school_list'])
        self.assertEqual(rows['W1']['author']['index'], 1)

    def test_profile_or_postech_affiliation_alone_is_not_evidence(self):
        # D-16: 이동현·박성우 got other people's papers from a confirmed profile
        rows, _ = judge([work(1, 'Regional climate simulations over East Asia', 2021,
                              [author('Chulhong Kim', 'A1', postech=True)])], {})
        self.assertEqual(rows['W1']['status'], 'held')
        self.assertEqual(rows['W1']['reasons'], ['no_evidence'])
        self.assertEqual(set(rows['W1']['hints']), {'profile_linked', 'postech_affiliation'})

    def test_title_in_the_intro_is_not_evidence(self):
        lab = dict(LAB, intro={'text': 'Related publication: ' + T[0]})
        rows, _ = judge([work(1, T[0], 2024, [author('Chulhong Kim', 'A1')])], {}, lab=lab)
        self.assertEqual(rows['W1']['status'], 'held')
        self.assertIn('cited_on_site', rows['W1']['hints'])

    def test_the_profile_name_is_not_the_paper_name(self):
        # OpenAlex linked the paper's "Jin Young Kim" to the profile "Chulhong Kim": the paper's own name decides
        rows, _ = judge([work(1, T[0], 2024, [author('Jin Young Kim', 'A1')])], listed((T[0], 2024, None)))
        self.assertEqual(rows['W1']['status'], 'held')
        self.assertEqual(rows['W1']['reasons'], ['author_not_found'])

    def test_author_without_an_openalex_id_is_found(self):
        # D-17: 손영환's papers carry "Younghwan Son" with no profile
        prof = {'name_ko': '손영환', 'name_en': None}
        rows, _ = judge([work(1, T[1], 2023, [author('Vitaly Bergelson', 'A9'), author('Younghwan Son')])],
                        listed((T[1], 2023, None)), lab=dict(LAB, professor=prof))
        self.assertEqual(rows['W1']['status'], 'confirmed')


class AuthorTest(unittest.TestCase):
    def test_two_authors_with_the_name_are_held(self):
        prof = {'name_ko': '김진수', 'name_en': None}
        rows, _ = judge([work(1, T[0], 2024, [author('Jinsu Kim', 'A1'), author('Jinsu Kim', 'A7')])],
                        listed((T[0], 2024, None)), lab=dict(LAB, professor=prof))
        self.assertEqual(rows['W1']['reasons'], ['author_ambiguous'])

    def test_a_similar_coauthor_is_held_until_the_orcid_tells_them_apart(self):
        # 이정욱 "Jeong Wook Lee" (0.923) and 이준구 "Joongoo Lee" (0.909) on one paper
        lab = dict(LAB, professor={'name_ko': '이정욱', 'name_en': None})
        both = [author('Joongoo Lee', 'A7', orcid='0000-0002-0000-0001'), author('Jeong Wook Lee', 'A1', orcid=ORCID)]
        rows, _ = judge([work(9, T[3], 2025, both)], listed((T[3], 2025, None)), lab=lab)
        self.assertEqual(rows['W9']['reasons'], ['author_ambiguous'])
        works = [work(i, T[i], 2024, [author('Jeong Wook Lee', orcid=ORCID)]) for i in range(3)]
        lst = listed(*((T[i], 2024, None) for i in range(4)))
        lst[pi.key(T[3])][0]['year'] = 2025
        rows, _ = judge(works + [work(9, T[3], 2025, both)], lst, lab=lab)
        self.assertEqual(rows['W9']['author']['index'], 1)
        self.assertEqual(rows['W9']['evidence'], ['school_list', 'orcid'])

    def test_an_author_listed_twice_is_one_author(self):
        rows, _ = judge([work(1, T[0], 2024, [author('Chulhong Kim', 'A1'), author('Chulhong Kim', 'A1')])],
                        listed((T[0], 2024, None)))
        self.assertEqual(rows['W1']['status'], 'confirmed')

    def test_two_labs_claiming_one_author_are_both_held(self):
        rows = [{'lab_id': lab, 'work_id': 'W1', 'status': 'confirmed', 'evidence': ['school_list'],
                 'reasons': [], 'author': {'index': 0}} for lab in ('a', 'b')]
        pi.collisions(rows)
        self.assertEqual({r['status'] for r in rows}, {'held'})


class RecordTest(unittest.TestCase):
    def setUp(self):
        self.crossref = pi.crossref_years

    def tearDown(self):
        pi.crossref_years = self.crossref

    def test_one_year_gap_needs_a_crossref_date(self):
        w = work(1, T[0], 2023, [author('Chulhong Kim')], doi='https://doi.org/10.1/x')
        pi.crossref_years = lambda doi: {2023, 2024}  # online 2023, print 2024
        rows, _ = judge([w], listed((T[0], 2024, None)))
        self.assertEqual(rows['W1']['status'], 'confirmed')
        pi.crossref_years = lambda doi: {2023}
        rows, _ = judge([w], listed((T[0], 2024, None)))
        self.assertEqual(rows['W1']['reasons'], ['year_conflict'])
        pi.crossref_years = lambda doi: None  # not looked up: not a "no"
        rows, _ = judge([w], listed((T[0], 2024, None)))
        self.assertEqual(rows['W1']['reasons'], ['year_needs_lookup'])

    def test_two_year_gap_is_held(self):
        rows, _ = judge([work(1, T[0], 2021, [author('Chulhong Kim')])], listed((T[0], 2024, None)))
        self.assertEqual(rows['W1']['reasons'], ['year_conflict'])

    def test_preprint_of_a_published_paper_is_held(self):
        rows, _ = judge([work(1, T[0], 2024, [author('Chulhong Kim')], venue='arXiv (Cornell University)',
                              kind='preprint')], listed((T[0], 2024, 'Photoacoustics')))
        self.assertEqual(rows['W1']['reasons'], ['version_mismatch'])

    def test_titles_that_differ_only_in_symbols_are_held(self):
        # the ASCII key folds "α decay" and "β decay" together (D-19)
        rows, _ = judge([work(1, 'Lattice QCD inputs for α decay rates in heavy nuclei', 2024, [author('Chulhong Kim')])],
                        listed(('Lattice QCD inputs for β decay rates in heavy nuclei', 2024, None)))
        self.assertEqual(rows['W1']['reasons'], ['title_clash'])

    def test_venues(self):
        self.assertTrue(pi.venues_agree('Composites Part B Engineering', 'COMPOSITES PART BENGINEERING'))
        self.assertTrue(pi.venues_agree('Annales de l Institut Henri Poincaré Probabilités et Statistiques',
                                        'Annales de linstitut Henri Poincare (B) Probability and Statistics'))
        self.assertFalse(pi.venues_agree('ACS Nano', 'Nano Letters'))
        self.assertIsNone(pi.venues_agree('Lecture notes in computer science', 'European Conference on Computer Vision'))
        self.assertIsNone(pi.venues_agree(None, 'Nano Letters'))


class OrcidTest(unittest.TestCase):
    def lab_works(self, n_listed, extra):
        works = [work(i, T[i], 2024, [author('Chulhong Kim', orcid=ORCID)]) for i in range(n_listed)]
        return works + extra, listed(*((T[i], 2024, None) for i in range(n_listed)))

    def test_orcid_from_three_list_papers_confirms_unlisted_papers(self):
        works, lst = self.lab_works(3, [work(9, 'A paper missing from the school list so far', 2026,
                                             [author('Chulhong Kim', orcid=ORCID)])])
        rows, meta = judge(works, lst)
        self.assertEqual(meta['orcid'], ORCID)
        self.assertEqual(rows['W9']['evidence'], ['orcid'])

    def test_two_list_papers_are_not_enough(self):
        works, lst = self.lab_works(2, [work(9, 'A paper missing from the school list so far', 2026,
                                             [author('Chulhong Kim', orcid=ORCID)])])
        rows, meta = judge(works, lst)
        self.assertIsNone(meta['orcid'])
        self.assertEqual(rows['W9']['status'], 'held')

    def test_another_orcid_on_the_name_is_another_person(self):
        works, lst = self.lab_works(3, [work(9, 'Battery electrolytes for fast charging at low temperature', 2025,
                                             [author('Chulhong Kim', orcid='0000-0002-0000-0001')])])
        rows, _ = judge(works, lst)
        self.assertEqual(rows['W9']['status'], 'excluded')

    def test_list_title_with_another_orcid_is_a_conflict(self):
        works, lst = self.lab_works(3, [work(9, T[3], 2025, [author('Chulhong Kim', orcid='0000-0002-0000-0001')])])
        lst.update(listed((T[3], 2025, None)))
        rows, _ = judge(works, lst)
        self.assertEqual(rows['W9']['status'], 'held')
        self.assertIn('evidence_conflict', rows['W9']['reasons'])

    def test_orcid_resolves_a_spelling_the_romanizer_misses(self):
        # 이기택 "Kitack Lee" scores 0.727: the paper's ORCID identifies him
        prof = {'name_ko': '이기택', 'name_en': None}
        works = [work(i, T[i], 2024, [author('Ki Taek Lee', orcid=ORCID)]) for i in range(3)]
        works.append(work(9, 'Ocean acidification in the East Sea since the eighties', 2026,
                          [author('Kitack Lee', orcid=ORCID)]))
        rows, _ = judge(works, listed(*((T[i], 2024, None) for i in range(3))), lab=dict(LAB, professor=prof))
        self.assertEqual(rows['W9']['status'], 'confirmed')


class SpellingTest(unittest.TestCase):
    def test_a_spelling_on_every_list_paper_is_learned(self):
        # 최영주 "YoungJu Choie": the romanizer has no surname Choie
        lab = dict(LAB, professor={'name_ko': '최영주', 'name_en': None})
        works = [work(i, T[i], 2024, [author('Winfried Kohnen'), author('YoungJu Choie')]) for i in range(3)]
        rows, meta = judge(works, listed(*((T[i], 2024, None) for i in range(3))), lab=lab)
        self.assertEqual(meta['spelling'], 'youngjuchoie')
        self.assertEqual({r['status'] for r in rows.values()}, {'confirmed'})

    def test_a_frequent_coauthor_is_not_learned_when_the_name_rule_works(self):
        works = [work(i, T[i], 2024, [author('Jin Young Kim'), author('Chulhong Kim')]) for i in range(3)]
        _, meta = judge(works, listed(*((T[i], 2024, None) for i in range(3))))
        self.assertIsNone(meta['spelling'])

    def test_two_papers_teach_nothing(self):
        lab = dict(LAB, professor={'name_ko': '최영주', 'name_en': None})
        works = [work(i, T[i], 2024, [author('YoungJu Choie')]) for i in range(2)]
        rows, meta = judge(works, listed(*((T[i], 2024, None) for i in range(2))), lab=lab)
        self.assertIsNone(meta['spelling'])
        self.assertEqual({r['status'] for r in rows.values()}, {'held'})


class ReviewTest(unittest.TestCase):
    def test_a_review_overrides_with_its_source(self):
        review = {'status': 'confirmed', 'reason': 'publisher page lists the professor', 'evidence_url': 'https://x'}
        rows, _ = judge([work(1, 'Regional climate simulations over East Asia', 2021, [author('Chulhong Kim')])], {},
                        reviews={'W1': review})
        self.assertEqual(rows['W1']['evidence'], ['review'])


if __name__ == '__main__':
    unittest.main()
