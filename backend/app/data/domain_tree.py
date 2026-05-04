"""L1/L2 domain tree — department-agnostic knowledge domain taxonomy."""

DOMAIN_TREE = {
    "sw_ai": {
        "label": "소프트웨어 / AI / 데이터",
        "icon": "🤖",
        "color": "#4F8EF7",
        "l2": {
            "ml_ai":        {"label": "머신러닝 / 딥러닝 / AI",          "riasec_boost": {"I": 0.35, "C": 0.15}},
            "systems":      {"label": "시스템 프로그래밍 / 인프라 / 보안", "riasec_boost": {"R": 0.15, "C": 0.35}},
            "data":         {"label": "데이터 분석 / 통계 / BI",          "riasec_boost": {"I": 0.25, "C": 0.30}},
            "sw_eng":       {"label": "소프트웨어 공학 / HCI / UX",       "riasec_boost": {"A": 0.20, "S": 0.15}},
            "theory_cs":    {"label": "이론 컴퓨터과학 / 알고리즘",        "riasec_boost": {"I": 0.40, "C": 0.20}},
        },
    },
    "electronics": {
        "label": "전자 / 하드웨어 / 임베디드",
        "icon": "⚡",
        "color": "#F7A94F",
        "l2": {
            "semiconductor": {"label": "반도체 / 칩 설계",             "riasec_boost": {"R": 0.25, "I": 0.25}},
            "embedded":      {"label": "임베디드 / 로보틱스",           "riasec_boost": {"R": 0.35, "I": 0.20}},
            "signal":        {"label": "신호처리 / 통신",              "riasec_boost": {"I": 0.30, "C": 0.20}},
            "power":         {"label": "전력 / 에너지 시스템",          "riasec_boost": {"R": 0.20, "I": 0.20}},
        },
    },
    "math_physics": {
        "label": "수학 / 이론물리 / 기초과학",
        "icon": "∞",
        "color": "#9B59B6",
        "l2": {
            "pure_math":     {"label": "순수수학 / 위상수학",           "riasec_boost": {"I": 0.45, "C": 0.15}},
            "theo_physics":  {"label": "이론물리 / 양자역학",           "riasec_boost": {"I": 0.45}},
            "comp_sci_math": {"label": "계산과학 / 수치해석",           "riasec_boost": {"I": 0.35, "C": 0.25}},
            "stats_prob":    {"label": "통계학 / 확률론",              "riasec_boost": {"I": 0.30, "C": 0.30}},
        },
    },
    "bio_health": {
        "label": "생명과학 / 바이오 / 의료",
        "icon": "🧬",
        "color": "#2ECC71",
        "l2": {
            "mol_cell":      {"label": "분자 / 세포생물학",            "riasec_boost": {"I": 0.35, "R": 0.20}},
            "sys_bio":       {"label": "시스템 생물학",               "riasec_boost": {"I": 0.30, "C": 0.20}},
            "med_eng":       {"label": "의공학 / 의료기기",            "riasec_boost": {"R": 0.25, "I": 0.25}},
            "neuro":         {"label": "신경과학",                    "riasec_boost": {"I": 0.40}},
            "comp_bio":      {"label": "컴퓨테이셔널 바이오",          "riasec_boost": {"I": 0.35, "C": 0.25}},
        },
    },
    "chem_materials": {
        "label": "화학 / 신소재 / 에너지",
        "icon": "⚗️",
        "color": "#E74C3C",
        "l2": {
            "organic_chem":  {"label": "유기 / 무기화학",             "riasec_boost": {"I": 0.35, "R": 0.20}},
            "materials":     {"label": "신소재 / 나노",               "riasec_boost": {"R": 0.25, "I": 0.25}},
            "energy_env":    {"label": "에너지 / 환경 소재",           "riasec_boost": {"R": 0.20, "I": 0.20}},
            "polymer":       {"label": "고분자 / 바이오소재",          "riasec_boost": {"R": 0.20, "I": 0.25}},
        },
    },
    "social_policy": {
        "label": "사회 / 정책 / 인문 융합",
        "icon": "🌐",
        "color": "#1ABC9C",
        "l2": {
            "sci_policy":    {"label": "과학기술정책",                 "riasec_boost": {"E": 0.25, "S": 0.20}},
            "econ_data":     {"label": "경제 / 데이터 경제학",          "riasec_boost": {"I": 0.25, "C": 0.25}},
            "edu_edtech":    {"label": "교육 / EdTech",               "riasec_boost": {"S": 0.35, "A": 0.15}},
            "psych_behav":   {"label": "심리 / 행동과학",              "riasec_boost": {"I": 0.25, "S": 0.25}},
            "ethics_sts":    {"label": "윤리 / STS",                  "riasec_boost": {"S": 0.20, "I": 0.20}},
        },
    },
}

# Flat L2 key → index mapping (for UCP vector)
L2_TO_IDX: dict[str, int] = {}
IDX_TO_L2: dict[int, str] = {}
_idx = 0
for _l1_key, _l1 in DOMAIN_TREE.items():
    for _l2_key in _l1["l2"]:
        L2_TO_IDX[_l2_key] = _idx
        IDX_TO_L2[_idx] = _l2_key
        _idx += 1

N_L2_DIMS = _idx  # ~28

# Major/department → likely strong L2 domains (weak UCP prior)
DEPT_TO_L2_PRIOR: dict[str, list[str]] = {
    "cs_sw":       ["ml_ai", "systems", "theory_cs", "sw_eng"],
    "electronics": ["semiconductor", "embedded", "signal"],
    "math_physics":["pure_math", "theo_physics", "stats_prob", "comp_sci_math"],
    "bio_health":  ["mol_cell", "sys_bio", "neuro", "comp_bio"],
    "chem_mat":    ["organic_chem", "materials", "energy_env", "polymer"],
    "social_hum":  ["sci_policy", "econ_data", "edu_edtech", "psych_behav"],
    "none":        [],
}
