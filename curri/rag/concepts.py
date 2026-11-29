"""D3 ways of working and broad fields (docs/plans/2026-11-28-engine-rnd.md): a disliked phrase that names one ('실험은
싫어요', '웻랩 X', '하드웨어 직접 만드는 건 자신 없어요', '바이오는 별로') leaves out the labs whose main work it is.

Why: after R14 most dislike-violating labs left in parsed queries were about a way of working or a whole field, which
the reranker reading the dislike as a query of its own does not connect to a lab (73% had a dislike probability under
0.2). The labs carry their tags in data/sunwoo/curation/lab_concepts.json, judged once from each lab card with
evidence (level 2: most of the lab's work; 1: one line of it). Only level 2 leaves a lab out.

A phrase maps to the concepts whose words it contains, the longest words first: '동물실험' is `animal`, not also the
broader `experiment`. A concept the likes name too is not excluded ('배터리 ML 좋은데 배터리 실험은 싫어요' keeps
`battery`, drops `experiment`). A lab leaves only when every concept of one phrase is its main work: 'AI 반도체' is
not every ML lab.

Only EXCLUDABLE concepts leave a lab out. Chosen on dev (2026-11-29, Opus grades with a per-lab dislike check): per
concept, the labs it removed that violated the dislike against those graded a good fit (>= 2). Kept where violating
labs were the majority: `experiment` 52/41, `wetlab` 31/8, `animal` 14/1, `ml` 9/7, `theory` 5/4, and the rare ones
with no good lab lost. Left out: `fab` 1/15, `coding` 3/14, `biology` 2/13, `vision` 2/7, `hardware` 4/4 and the
other fields, where a student's dislike ('식물 생물학', '게임 엔진 개발', '소자 공정') is narrower than the lab's tag.

The same holds inside the kept concepts: on top of the LLM parse most lost good labs came from a phrase that narrows its
concept ('머신러닝 블랙박스', '딥러닝 유행 따라가기', '단순 반복 측정', '소자 측정', '뇌과학 실험'), so a phrase leaves labs
out only when it is the bare concept (`bare`). With the LLM parse (dev / test, Opus grades): every-phrase rule nDCG@10
-0.0052 / -0.0073 and violations per query -0.25 / -0.16; bare rule -0.0026 / +0.0013 and -0.22 / -0.09.
"""
import json
import re
from pathlib import Path

# concept -> words that name it in a disliked phrase (squashed, lower case)
WORDS = {
    'wetlab': ['웻랩', 'wetlab', '웻', '습식실험', '생물실험', '생물학적실험', '화학실험', '바이오실험', '피펫'],
    'cell_culture': ['세포배양', '세포실험', '세포키우', '세포다루', '배양'],
    'animal': ['동물실험', '동물모델', '마우스', '쥐실험', '동물'],
    'chem_synthesis': ['합성', '유기실험', '유기화학실험'],
    'experiment': ['실험', '측정', 'experiment'],
    'fab': ['공정', '클린룸', '팹', 'fab', '소자제작'],
    'hardware': ['하드웨어', 'hardware', '실물', '만드는', '제작', '납땜', '센서개발', '기기개발'],
    'circuit': ['회로', '칩설계', 'ic설계', '반도체설계', 'circuit'],
    'coding': ['코딩', '프로그래밍', '코드', 'coding', '개발'],
    'theory': ['이론', '수식', '증명', 'theory', '수학적'],
    'simulation': ['시뮬레이션', 'simulation', '전산모사', '계산'],
    'data_stats': ['통계', '데이터분석', '데이터다루', '실험데이터', 'statistics'],
    'human_subjects': ['사람대상', '피험자', '사용자실험', '사용자연구', '설문', '임상시험'],
    'cryogenic': ['극저온', '저온'],
    'biology': ['바이오', '생물', '생명', 'bio'],
    'medical': ['의료', '의학', '임상', '헬스케어', '병원', 'medical'],
    'neuroscience': ['뇌과학', '신경과학', '뇌'],
    'chemistry': ['화학', 'chemistry'],
    'physics': ['물리'],
    'quantum': ['양자', 'quantum'],
    'semiconductor': ['반도체', 'semiconductor'],
    'battery': ['배터리', '이차전지', '전지', 'battery'],
    'hydrogen_fuelcell': ['수소', '연료전지'],
    'display': ['디스플레이', 'display', 'oled'],
    'metals': ['철강', '금속', '제철'],
    'nuclear': ['원자력', '원자로', '핵분열', '원전'],
    'security': ['보안', '암호', 'security'],
    'network': ['네트워크', '통신', 'network'],
    'ml': ['머신러닝', '딥러닝', '인공지능', 'machinelearning', 'deeplearning', 'ai', 'ml'],
    'nlp_llm': ['자연어', 'llm', 'nlp', '언어모델'],
    'vision': ['비전', '영상', '이미지', 'vision'],
    'robotics': ['로봇', 'robot'],
    'xr': ['가상현실', '증강현실', 'vr', 'ar', 'xr', '메타버스'],
    'control': ['제어', 'control'],
    'optimization_or': ['최적화', 'or', '산업공학'],
    'civil_arch': ['건축', '토목'],
    'math_pure': ['순수수학', '해석학', '대수학', '위상수학'],
}
METHODS = {'wetlab', 'cell_culture', 'animal', 'chem_synthesis', 'experiment', 'fab', 'hardware', 'circuit', 'coding', 'theory',
           'simulation', 'data_stats', 'human_subjects', 'cryogenic'}
# Latin words match as whole words only ('ai' is not in 'chair', 'or' is not in 'sensor').
LATIN = re.compile(r'[a-z0-9]+')
TAGS = Path(__file__).resolve().parents[2] / 'data' / 'sunwoo' / 'curation' / 'lab_concepts.json'


def squash(text):
    return re.sub(r'\s+', '', text or '').lower()


def concepts_of(phrase):
    """Concepts a phrase names; a word inside a longer matched word ('실험' in '동물실험') does not count."""
    text = squash(phrase)
    hits = []
    for concept, words in WORDS.items():
        for w in words:
            if LATIN.fullmatch(w):
                spans = [m.span() for m in re.finditer(rf'(?<![a-z0-9]){w}(?![a-z0-9])', text)]
            else:
                spans = [m.span() for m in re.finditer(re.escape(w), text)]
            hits += [(s, e, concept) for s, e in spans]
    keep = {c for s, e, c in hits if not any(s2 <= s and e <= e2 and (e2 - s2) > (e - s) and c2 != c for s2, e2, c2 in hits)}
    # A field naming where a way of working happens ('배터리 반복 실험', '반도체 공정') is about the way of working.
    return keep & METHODS or keep


EXCLUDABLE = {'experiment', 'wetlab', 'animal', 'cell_culture', 'ml', 'theory', 'circuit', 'xr', 'cryogenic', 'civil_arch'}
# Words a phrase may carry besides its concepts and still mean the whole concept ('실험 위주 연구', '순수 이론만').
FILLER = ['위주', '중심', '연구실', '연구', '하는것', '하는', '하기', '것', '거', '건', '순수', '쪽', '분야', '같은', '직접', '주로',
          '기반', 'only', '곳', '랩', '일', '만하는', '만', '많은', '많이', '관련', '계열']
PARTICLE = re.compile(r'(?<![가-힣])[은는이가을를의도만](?![가-힣])')


def bare(phrase, concepts):
    """True when nothing but these concepts' words and filler is left: '머신러닝 블랙박스', '단순 반복 측정' and '뇌과학 실험'
    dislike something narrower than every ML or experimental lab, which is the reranker's job."""
    text = squash(phrase)
    for w in sorted([w for c in concepts for w in WORDS[c]] + FILLER, key=len, reverse=True):
        text = text.replace(w, ' ')
    text = re.sub(r'[^0-9a-z가-힣]', ' ', text)
    return not PARTICLE.sub('', text).strip()


def excluded_concepts(likes, dislikes):
    """[concepts of one disliked phrase, ...]: the excludable ones the likes do not name, from phrases that name only them
    (a liked field may stay: '배터리 실험' when the likes are about batteries); a lab must have all of a set."""
    liked = set().union(*(concepts_of(p) for p in likes)) if likes else set()
    out = []
    for p in dislikes or []:
        named = concepts_of(p) - liked
        if named and named <= EXCLUDABLE and named not in out and bare(p, named | liked):
            out.append(named)
    return out


class LabConcepts:
    def __init__(self, path=TAGS):
        try:
            data = json.loads(Path(path).read_text(encoding='utf-8'))
        except FileNotFoundError:
            data = {}
        self.main = {lid: {c for c, v in tags.items() if v.get('level') == 2} for lid, tags in data.get('labs', data).items()}
        self.labels = {c: text.split('(')[0].strip() for c, text in data.get('concepts', {}).items()}

    def reasons(self, lab_ids, likes, dislikes):
        """Readable names of the concepts that left these labs out, most labs first ('실험 위주 연구')."""
        counts = {}
        for concepts in self.left_out(lab_ids, likes, dislikes).values():
            for c in concepts:
                counts[c] = counts.get(c, 0) + 1
        return [self.labels.get(c, c) for c in sorted(counts, key=lambda c: -counts[c])]

    def left_out(self, lab_ids, likes, dislikes):
        """{lab id: [concepts]} for the labs whose main work is a concept the dislikes name and the likes do not."""
        avoid = excluded_concepts(likes, dislikes)
        out = {}
        for lid in lab_ids if avoid else ():
            hit = set().union(*(named for named in avoid if named <= self.main.get(lid, set())))
            if hit:
                out[lid] = sorted(hit)
        return out
