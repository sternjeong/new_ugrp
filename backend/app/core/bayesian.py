"""Rule-based Bayesian FDV update from interview answers."""
from .fdv_model import FDV, clamp

# Each question answer option maps to FDV dimension deltas
# Format: "question_id:option_key" -> {dim_path: delta}
# dim_path: "maslow.self_actualization", "riasec.I", "sdt.autonomy", "career_anchors.challenge"

ANSWER_DELTAS: dict[str, dict[str, float]] = {
    # Q1: 기억 소환 — 시간 가는 줄 모른 순간
    "q1:a": {"riasec.I": +0.25, "riasec.R": +0.15},       # 코드/수식 풀기
    "q1:b": {"riasec.R": +0.30, "riasec.I": +0.10},       # 실험/도구
    "q1:c": {"riasec.I": +0.35},                           # 분석/논문
    "q1:d": {"riasec.A": +0.30, "maslow.self_actualization": +0.10},  # 표현/창조
    "q1:e": {"riasec.S": +0.30, "sdt.relatedness": +0.15}, # 가르치기
    "q1:f": {"riasec.E": +0.30, "career_anchors.managerial": +0.15},  # 팀 리드
    "q1:g": {"riasec.C": +0.30},                           # 정리/구조화

    # Q2: 패턴 발견 — 그 순간의 느낌
    "q2:a": {"sdt.competence": +0.30, "maslow.esteem": +0.20},        # 성장감
    "q2:b": {"sdt.relatedness": +0.25, "maslow.belonging": +0.20},    # 연결감
    "q2:c": {"sdt.autonomy": +0.30, "career_anchors.autonomy": +0.15},# 주도감
    "q2:d": {"career_anchors.challenge": +0.30, "maslow.self_actualization": +0.15}, # 도전
    "q2:e": {"career_anchors.social": +0.25, "maslow.belonging": +0.20},  # 기여감

    # Q3: 가장 설레는 결과 상상
    "q3:a": {"career_anchors.challenge": +0.25, "riasec.I": +0.20},   # 새 발견
    "q3:b": {"career_anchors.social": +0.25, "maslow.self_actualization": +0.20},  # 삶의 변화
    "q3:c": {"career_anchors.entrepreneurial": +0.30, "riasec.E": +0.20},  # 사업화
    "q3:d": {"career_anchors.technical": +0.25, "sdt.competence": +0.20},  # 전문성
    "q3:e": {"riasec.S": +0.25, "sdt.relatedness": +0.20},            # 다음 세대 교육

    # Q4: 일하는 방식 — 혼자 vs 협업
    "q4:a": {"sdt.autonomy": +0.30, "career_anchors.autonomy": +0.25}, # 혼자 깊게
    "q4:b": {"sdt.relatedness": +0.25, "riasec.S": +0.20},             # 소수 팀
    "q4:c": {"riasec.E": +0.25, "career_anchors.managerial": +0.20},   # 조직 리드
    "q4:d": {"riasec.S": +0.30, "maslow.belonging": +0.20},            # 넓은 커뮤니티

    # Q5: 성공의 의미
    "q5:a": {"career_anchors.challenge": +0.30, "maslow.self_actualization": +0.20},  # 새 지식
    "q5:b": {"maslow.esteem": +0.25, "riasec.E": +0.20},               # 사회적 인정
    "q5:c": {"career_anchors.social": +0.30, "maslow.self_actualization": +0.15},  # 긍정적 변화
    "q5:d": {"maslow.safety": +0.30, "career_anchors.security": +0.25}, # 안정/풍요
    "q5:e": {"career_anchors.entrepreneurial": +0.30, "maslow.esteem": +0.15},  # 창업 성공

    # Q6: 도전과 안정 사이
    "q6:a": {"career_anchors.security": +0.30, "maslow.safety": +0.25}, # 안정 우선
    "q6:b": {"career_anchors.challenge": +0.25, "maslow.safety": +0.10}, # 적당한 균형
    "q6:c": {"career_anchors.entrepreneurial": +0.30, "career_anchors.challenge": +0.20}, # 불확실성 즐김
    "q6:d": {"sdt.autonomy": +0.30, "career_anchors.autonomy": +0.20}, # 자유 우선

    # Q7: 전문성 깊이 vs 폭
    "q7:a": {"career_anchors.technical": +0.35, "riasec.I": +0.20},    # 한 분야 최고
    "q7:b": {"riasec.E": +0.25, "career_anchors.managerial": +0.20},   # 전략적 조율
    "q7:c": {"riasec.A": +0.20, "career_anchors.entrepreneurial": +0.15},  # 새 분야 개척
    "q7:d": {"riasec.S": +0.25, "career_anchors.social": +0.20},       # 지식 전달

    # Q8: 행복 기억 — Slot A (RIASEC_I + SDT_Autonomy)
    "q8:a": {"riasec.I": +0.30, "sdt.autonomy": +0.25},               # 혼자 깊은 탐구
    "q8:b": {"riasec.I": +0.20, "sdt.competence": +0.25},             # 이해의 순간
    "q8:c": {"career_anchors.challenge": +0.30, "riasec.I": +0.15},   # 한계 극복
    "q8:d": {"riasec.C": +0.25, "sdt.competence": +0.20},             # 체계 정리

    # Q9: 행복 기억 — Slot B (RIASEC_S + SDT_Relatedness + Maslow_Belonging)
    "q9:a": {"riasec.S": +0.30, "sdt.relatedness": +0.25, "maslow.belonging": +0.20},  # 함께 성장
    "q9:b": {"riasec.S": +0.25, "sdt.relatedness": +0.20},            # 문제 해결 협력
    "q9:c": {"maslow.belonging": +0.30, "sdt.relatedness": +0.20},    # 깊은 연결
    "q9:d": {"sdt.relatedness": +0.15, "maslow.esteem": +0.20},       # 인정받기

    # Q10: 행복 기억 — Slot C (CA_Pure_Challenge + Maslow_Self_Actualization)
    "q10:a": {"career_anchors.challenge": +0.35, "maslow.self_actualization": +0.25},  # 어려운 문제
    "q10:b": {"maslow.self_actualization": +0.30, "career_anchors.challenge": +0.15},  # 성장 느낌
    "q10:c": {"career_anchors.challenge": +0.25, "riasec.I": +0.20},  # 정답 없는 탐색
    "q10:d": {"maslow.self_actualization": +0.25, "riasec.A": +0.15}, # 독창적 창조
}


def apply_answer(fdv: FDV, question_id: str, option_key: str, weight: float = 1.0) -> dict:
    """
    Apply a single answer to FDV and return the delta log.
    question_id: e.g., "q1", option_key: e.g., "a"
    weight: multiplier (default 1.0, can be reduced for less confident answers)
    """
    lookup = f"{question_id}:{option_key}"
    deltas = ANSWER_DELTAS.get(lookup, {})
    applied = {}

    for dim_path, raw_delta in deltas.items():
        delta = raw_delta * weight
        framework, dim = dim_path.split(".")
        target = getattr(fdv, framework)
        old_val = target[dim]
        new_val = clamp(old_val + delta)
        target[dim] = new_val
        applied[dim_path] = round(new_val - old_val, 4)

    if applied:
        log_key = lookup
        if log_key not in fdv.update_log:
            fdv.update_log[log_key] = []
        fdv.update_log[log_key].append({"deltas": applied})

    return applied
