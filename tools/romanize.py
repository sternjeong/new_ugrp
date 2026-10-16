"""
한글 이름 ↔ 영문 이름 매칭. OpenAlex 저자 후보를 한글 이름으로 고를 때 쓴다.

`feat/vectorRAG` 브랜치 `preprocessing/romanize.py`(d358143)에서 옮겼다. 바꾼 점: 성씨 변형에 한 Hahn, 고 Gho를 더했다(사례집 D-02)
(한세광 교수의 OpenAlex 표기가 Sei Kwang Hahn이라 대표 논문이 0편이었다).

연구자 DB에는 영문 이름이 없다. 한글 이름을 국어의 로마자 표기법(음운 변화 무시)으로 바꾸고,
성씨는 관용 표기 변형(이 Lee/Yi/Rhee, 정 Jung/Jeong/Chung 등)을 허용해 비교한다. 이름은 표기가
제각각이라(Myeongjae/Myung-Jae) 문자열 유사도로 보고, "W. B. Kim"처럼 이니셜만 있으면 음절
첫 글자로 비교한다.
"""

import difflib
import re

_INITIAL = ["g", "kk", "n", "d", "tt", "r", "m", "b", "pp", "s", "ss", "", "j", "jj", "ch", "k", "t", "p", "h"]
_VOWEL = ["a", "ae", "ya", "yae", "eo", "e", "yeo", "ye", "o", "wa", "wae", "oe", "yo", "u", "wo", "we", "wi",
          "yu", "eu", "ui", "i"]
_FINAL = ["", "k", "k", "k", "n", "n", "n", "t", "l", "k", "m", "l", "l", "l", "p", "l", "m", "p", "p", "t", "t",
          "ng", "t", "t", "k", "t", "p", "t"]

SURNAME_VARIANTS = {
    "봉": {"bong"},
    "나": {"na", "ra"},
    "하": {"ha"},
    "김": {"kim", "gim"}, "이": {"lee", "yi", "rhee", "rhie", "ri", "i"}, "박": {"park", "pak", "bak"},
    "정": {"jung", "jeong", "chung", "joung"}, "최": {"choi", "choe", "chey", "choy"}, "조": {"cho", "jo", "joe", "joh"},
    "강": {"kang", "gang"}, "윤": {"yoon", "yun"}, "장": {"jang", "chang"}, "임": {"lim", "im", "rim"},
    "한": {"han", "hahn"}, "오": {"oh", "o"}, "서": {"seo", "suh", "so"}, "신": {"shin", "sin", "sheen"}, "권": {"kwon", "gwon"},
    "황": {"hwang"}, "안": {"ahn", "an"}, "송": {"song"}, "전": {"jeon", "chun", "jun", "chon"},
    "홍": {"hong"}, "유": {"yoo", "yu", "ryu", "you", "ryu", "yoo"}, "류": {"ryu", "yoo", "yu", "ryoo", "lyu"}, "고": {"ko", "go", "koh", "gho"},
    "문": {"moon", "mun", "moun"}, "양": {"yang"}, "손": {"son", "sohn", "shon"}, "배": {"bae", "pae"}, "백": {"baek", "paik", "back", "baik", "paek"},
    "허": {"heo", "huh", "hur"}, "노": {"noh", "no", "roh", "rho"}, "남": {"nam"}, "심": {"shim", "sim"},
    "곽": {"kwak", "gwak"}, "성": {"sung", "seong"}, "차": {"cha"}, "주": {"joo", "ju", "chu"}, "우": {"woo", "wu"},
    "구": {"koo", "ku", "gu"}, "민": {"min"}, "진": {"jin", "chin"}, "지": {"ji", "jee", "chi", "jhi"}, "엄": {"eom", "um"},
    "채": {"chae"}, "원": {"won"}, "천": {"cheon", "chun"}, "방": {"bang"}, "공": {"kong", "gong"},
    "현": {"hyun", "hyeon"}, "함": {"ham"}, "변": {"byun", "byeon", "byon"}, "염": {"yeom", "yum"}, "여": {"yeo", "yoe"},
    "추": {"choo", "chu"}, "도": {"do", "doh"}, "석": {"seok", "suk"}, "설": {"seol", "sul"}, "마": {"ma"},
    "길": {"gil", "kil"}, "연": {"yeon", "yun"}, "위": {"wi", "wee"}, "표": {"pyo"}, "명": {"myung", "myeong", "myoung"},
    "기": {"ki", "gi"}, "반": {"ban"}, "라": {"ra", "la"}, "왕": {"wang"}, "금": {"keum", "geum"}, "옥": {"ok"},
    "육": {"yook", "yuk"}, "인": {"in"}, "맹": {"maeng"}, "제": {"je"}, "모": {"mo"}, "탁": {"tak"},
    "국": {"kook", "guk"}, "어": {"eo"}, "은": {"eun"}, "편": {"pyun", "pyeon"}, "용": {"yong"}, "예": {"ye"},
}


def romanize_syllable(ch: str) -> str:
    code = ord(ch) - 0xAC00
    if not 0 <= code < 11172:
        return ch
    return _INITIAL[code // 588] + _VOWEL[(code % 588) // 28] + _FINAL[code % 28]


def split_en(name_en: str) -> tuple[str | None, str]:
    """영문 이름 → (성, 이름). "Baek, Seung Tae" / "Prof. Jae-Hyung Jeon" / "W. B. Kim" 모두 처리."""
    s = re.sub(r"\b(prof|professor|dr)\.?\s+", "", name_en.strip(), flags=re.I)
    if "," in s:
        last, first = [x.strip() for x in s.split(",", 1)]
    else:
        parts = s.split()
        if len(parts) < 2:
            return None, ""
        # 성이 앞에 오는 표기("Kim Jong-Hoon")도 있어 호출부에서 양쪽 다 시도한다
        first, last = " ".join(parts[:-1]), parts[-1]
    return last.lower().strip("."), first


def canon(s: str) -> str:
    """로마자 표기 변이를 접어서 비교한다: Seon/Sun, Gyu/Kyu, Myeong/Myung, Seung/Sung, Hee/Hi."""
    s = re.sub(r"[^a-z]", "", s.lower())
    for a, b in (("eo", "u"), ("eu", "u"), ("oo", "u"), ("ee", "i"), ("ae", "e"), ("wo", "o"),
                 ("sh", "s"), ("ch", "j"), ("k", "g"), ("p", "b"), ("t", "d"), ("r", "l")):
        s = s.replace(a, b)
    return s


def match_score(name_ko: str, name_en: str) -> float:
    """0~1. 성씨 표기가 맞지 않으면 0. 연구자 DB의 외국인 교수(로마자 이름)는 토큰 비교."""
    if not re.search(r"[가-힣]", name_ko):
        a = set(re.findall(r"[a-z]+", name_ko.lower()))
        b = set(re.findall(r"[a-z]+", name_en.lower()))
        return len(a & b) / len(a) if a else 0.0
    if len(name_ko) < 2:
        return 0.0
    best = 0.0
    s = re.sub(r"\b(prof|professor|dr)\.?\s+", "", name_en.strip(), flags=re.I)
    parts = s.replace(",", " ").split()
    candidates = [split_en(name_en)]
    if len(parts) >= 2:   # 성-이름 순서 표기
        candidates.append((parts[0].lower().strip("."), " ".join(parts[1:])))
    sur_ko, given_ko = name_ko[0], name_ko[1:]
    given_rom = [romanize_syllable(c) for c in given_ko]
    for last, first in candidates:
        if not last or last not in SURNAME_VARIANTS.get(sur_ko, {romanize_syllable(sur_ko)}):
            continue
        tokens = [t for t in re.split(r"[\s\-.]+", first) if t]
        if tokens and all(len(t) == 1 for t in tokens):   # 이니셜만: W. B.
            ok = len(tokens) == len(given_rom) and all(t.lower() == g[0] for t, g in zip(tokens, given_rom))
            best = max(best, 0.9 if ok else 0.0)
            continue
        # "Ki Hean"(기현)처럼 이름 표기가 특이해도 음절 수와 음절 첫소리가 맞으면 인정
        if len(tokens) == len(given_rom) and all(canon(t)[:1] == canon(g)[:1] for t, g in zip(tokens, given_rom)):
            best = max(best, 0.85)
        en = re.sub(r"[^a-z]", "", first.lower())
        best = max(best, difflib.SequenceMatcher(None, en, "".join(given_rom)).ratio(),
                   difflib.SequenceMatcher(None, canon(en), canon("".join(given_rom))).ratio())
    return best
