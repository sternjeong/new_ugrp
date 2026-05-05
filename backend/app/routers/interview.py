"""Interview flow router: session creation, domain selection, answer submission."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from ..routers.session import create_session, require_session, Session
from ..core.fdv_model import apply_riasec_boost, FDV
from ..core.bayesian import apply_answer
from ..data.domain_tree import DOMAIN_TREE, DEPT_TO_L2_PRIOR, L2_TO_IDX, N_L2_DIMS
import numpy as np

router = APIRouter(prefix="/api/interview", tags=["interview"])

# ── Fixed interview questions ────────────────────────────────────────────────

QUESTIONS = [
    {
        "id": "q1",
        "slot": "A",
        "text": "최근 몇 달 안에, 하다 보니 시간이 훌쩍 지나 있었던 순간이 있었나요?",
        "subtext": "가장 가까운 것을 골라보세요 (복수 선택 가능)",
        "multi": True,
        "options": [
            {"key": "a", "text": "코드를 짜거나 수식·알고리즘을 직접 풀어낼 때"},
            {"key": "b", "text": "실험하거나 도구·장치를 손으로 다룰 때"},
            {"key": "c", "text": "개념·데이터·논문을 파고들며 분석하고 이해할 때"},
            {"key": "d", "text": "아이디어를 새로운 형태로 만들거나 표현할 때"},
            {"key": "e", "text": "누군가를 가르치거나 함께 문제를 풀어나갈 때"},
            {"key": "f", "text": "팀을 이끌거나 프로젝트를 기획하고 실행할 때"},
            {"key": "g", "text": "복잡한 정보를 정리하고 체계적으로 구조화할 때"},
        ],
    },
    {
        "id": "q2",
        "slot": "B",
        "text": "그 순간, 어떤 느낌이 들었나요?",
        "subtext": "가장 가까운 것을 골라보세요",
        "multi": False,
        "options": [
            {"key": "a", "text": "내가 잘하고 있거나 점점 나아지고 있다는 느낌"},
            {"key": "b", "text": "의미 있는 사람들과 함께한다는 따뜻한 느낌"},
            {"key": "c", "text": "내가 주도적으로 무언가를 만들어가고 있다는 느낌"},
            {"key": "d", "text": "어렵지만 흥미로운 한계에 부딪히는 짜릿한 느낌"},
            {"key": "e", "text": "내 능력이 세상에 기여하고 있다는 뿌듯한 느낌"},
        ],
    },
    {
        "id": "q3",
        "slot": "C",
        "text": "5년 뒤, 어떤 결과를 상상하면 가장 설레나요?",
        "subtext": "솔직하게 골라보세요",
        "multi": False,
        "options": [
            {"key": "a", "text": "아무도 풀지 못한 문제를 처음으로 해결하거나 새로운 발견을 한다"},
            {"key": "b", "text": "내 연구·제품이 수많은 사람들의 삶을 바꾼다"},
            {"key": "c", "text": "기술로 사업을 만들어 성장시키고 있다"},
            {"key": "d", "text": "특정 분야에서 손꼽히는 전문가로 인정받는다"},
            {"key": "e", "text": "내가 쌓은 지식을 다음 세대에게 전달하고 있다"},
        ],
    },
    {
        "id": "q4",
        "slot": "B",
        "text": "일할 때 가장 편안한 환경은 어떤 모습인가요?",
        "subtext": "하나만 골라보세요",
        "multi": False,
        "options": [
            {"key": "a", "text": "혼자, 깊은 집중이 보장되는 공간에서"},
            {"key": "b", "text": "소수의 신뢰하는 사람들과 긴밀하게 협력하며"},
            {"key": "c", "text": "다양한 사람들을 이끌고 조율하는 역할로"},
            {"key": "d", "text": "넓은 커뮤니티와 연결되어 영향을 주고받으며"},
        ],
    },
    {
        "id": "q5",
        "slot": "C",
        "text": "나에게 '성공'이란 어떤 의미인가요?",
        "subtext": "가장 가까운 것 하나를 골라보세요",
        "multi": False,
        "options": [
            {"key": "a", "text": "세상에 없던 지식이나 기술을 만들어낸 것"},
            {"key": "b", "text": "주변으로부터 실력을 인정받는 것"},
            {"key": "c", "text": "내 일이 사회나 특정 사람들에게 긍정적 변화를 가져온 것"},
            {"key": "d", "text": "경제적으로 안정되고 여유로운 삶을 사는 것"},
            {"key": "e", "text": "내 이름으로 된 무언가(회사·연구·책)를 만든 것"},
        ],
    },
    {
        "id": "q6",
        "slot": "E",
        "text": "도전적인 기회 vs 안정적인 경로, 어느 쪽에 더 끌리나요?",
        "subtext": "솔직하게 골라보세요",
        "multi": False,
        "options": [
            {"key": "a", "text": "안정이 먼저 — 토대가 있어야 도전도 가능하다"},
            {"key": "b", "text": "적당한 균형 — 어느 정도의 안전망 안에서 도전"},
            {"key": "c", "text": "불확실성을 즐긴다 — 리스크 있어도 가능성이 크면 간다"},
            {"key": "d", "text": "자유가 먼저 — 안정보다 내 방식대로 할 수 있는 환경"},
        ],
    },
    {
        "id": "q7",
        "slot": "A",
        "text": "전문성에 대해 어떤 태도를 갖고 있나요?",
        "subtext": "가장 나에 가까운 것을 골라보세요",
        "multi": False,
        "options": [
            {"key": "a", "text": "한 분야의 최고가 되고 싶다 — 깊이가 폭보다 중요하다"},
            {"key": "b", "text": "여러 분야를 연결해 전략적으로 조율하고 싶다"},
            {"key": "c", "text": "아직 없는 새로운 분야를 직접 개척하고 싶다"},
            {"key": "d", "text": "내가 아는 것을 나눠서 더 많은 사람이 성장하길 바란다"},
        ],
    },
    {
        "id": "q8",
        "slot": "A",
        "text": "혼자 집중해서 무언가를 탐구했을 때, 어떤 경험이 가장 기억에 남나요?",
        "subtext": "가장 비슷한 경험을 골라보세요",
        "multi": False,
        "options": [
            {"key": "a", "text": "밤새 코드·수식과 씨름하다 마침내 작동했을 때의 쾌감"},
            {"key": "b", "text": "복잡한 개념이 갑자기 명확하게 이해됐을 때의 순간"},
            {"key": "c", "text": "아무도 풀지 못한 문제에 내가 접근 방법을 찾았을 때"},
            {"key": "d", "text": "흩어진 정보들이 하나의 체계로 정리됐을 때의 시원함"},
        ],
    },
    {
        "id": "q9",
        "slot": "B",
        "text": "사람들과 함께 일했을 때, 어떤 순간이 가장 의미 있었나요?",
        "subtext": "가장 비슷한 경험을 골라보세요",
        "multi": False,
        "options": [
            {"key": "a", "text": "함께 배우고 성장하며 서로 다른 관점이 합쳐지는 순간"},
            {"key": "b", "text": "각자 잘하는 것으로 어려운 문제를 협력해 해결했을 때"},
            {"key": "c", "text": "신뢰하는 사람들과 깊이 연결된다는 느낌을 받았을 때"},
            {"key": "d", "text": "내 기여가 팀에게 인정받거나 결정적 역할을 했을 때"},
        ],
    },
]
# Q10(행복 질문)은 세션 FDV 기반으로 개인화되어 /happiness-question 엔드포인트에서 동적 제공


# ── Pydantic schemas ─────────────────────────────────────────────────────────

class StartRequest(BaseModel):
    pass

class DomainSelectRequest(BaseModel):
    session_id: str
    l1_keys: list[str]
    l2_keys: list[str]
    dept_key: str = "none"

class ExperienceActivity(BaseModel):
    category: str       # coursework | personal_project | research_internship | external_internship | startup_lead
    name: str           # 활동 이름 (자유 입력)
    satisfaction: int   # 1~10

class UCPRequest(BaseModel):
    session_id: str
    year: int
    dept_key: str = "none"
    completed_courses: list[str] = []
    activities: list[ExperienceActivity] = []
    # 하위 호환용 (구버전 클라이언트)
    confident_domains: list[str] = []
    experience_types: list[str] = []

class AnswerRequest(BaseModel):
    session_id: str
    question_id: str
    option_keys: list[str]  # supports multi-select


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.post("/start")
def start_session():
    s = create_session()
    return {"session_id": s.session_id, "phase": s.phase}


@router.get("/questions")
def get_questions():
    return {"questions": QUESTIONS}


@router.post("/domain-select")
def domain_select(req: DomainSelectRequest):
    s = require_session(req.session_id)
    s.domain_l1 = req.l1_keys
    s.domain_l2 = req.l2_keys

    # Apply RIASEC boost from selected L2 domains
    for l1_key, l1_val in DOMAIN_TREE.items():
        for l2_key, l2_val in l1_val["l2"].items():
            if l2_key in req.l2_keys:
                apply_riasec_boost(s.fdv, l2_val["riasec_boost"])

    # Apply weak dept prior to UCP (stored for later use)
    dept_domains = DEPT_TO_L2_PRIOR.get(req.dept_key, [])
    s.ucp["dept_prior_domains"] = dept_domains
    s.phase = 1

    return {"session_id": s.session_id, "phase": s.phase, "ok": True}


@router.post("/ucp")
def submit_ucp(req: UCPRequest):
    s = require_session(req.session_id)

    # 완료 과목 및 활동 저장
    s.completed_courses = req.completed_courses
    s.experience_activities = [a.model_dump() for a in req.activities]

    EXP_BASE = {
        "coursework": 0.08,
        "personal_project": 0.14,
        "research_internship": 0.22,
        "external_internship": 0.18,
        "startup_lead": 0.20,
    }

    ucp_vec = np.zeros(N_L2_DIMS)

    # 활동별 만족도(1~10) × 카테고리 기본값으로 가중치 계산
    for act in req.activities:
        sat_weight = act.satisfaction / 10.0  # 0.1 ~ 1.0
        bonus = EXP_BASE.get(act.category, 0.10) * sat_weight
        # 활동은 도메인 L2와 직접 매핑되지 않으므로 FDV 레벨에서 반영
        # career_anchors를 카테고리별로 소폭 boost
        if act.category == "research_internship":
            s.fdv.career_anchors["technical"] = min(1.0, s.fdv.career_anchors["technical"] + bonus * 0.5)
            s.fdv.career_anchors["challenge"] = min(1.0, s.fdv.career_anchors["challenge"] + bonus * 0.3)
        elif act.category == "startup_lead":
            s.fdv.career_anchors["entrepreneurial"] = min(1.0, s.fdv.career_anchors["entrepreneurial"] + bonus * 0.6)
            s.fdv.career_anchors["managerial"] = min(1.0, s.fdv.career_anchors["managerial"] + bonus * 0.3)
        elif act.category == "personal_project":
            s.fdv.career_anchors["autonomy"] = min(1.0, s.fdv.career_anchors["autonomy"] + bonus * 0.5)
            s.fdv.sdt["autonomy"] = min(1.0, s.fdv.sdt["autonomy"] + bonus * 0.3)
        elif act.category == "external_internship":
            s.fdv.career_anchors["security"] = min(1.0, s.fdv.career_anchors["security"] + bonus * 0.3)
            s.fdv.maslow["esteem"] = min(1.0, s.fdv.maslow["esteem"] + bonus * 0.3)
        elif act.category == "coursework":
            s.fdv.career_anchors["technical"] = min(1.0, s.fdv.career_anchors["technical"] + bonus * 0.3)
            s.fdv.sdt["competence"] = min(1.0, s.fdv.sdt["competence"] + bonus * 0.2)

    # 하위 호환: 구버전 experience_types 처리
    if req.experience_types and not req.activities:
        exp_bonus = sum(EXP_BASE.get(e, 0) for e in req.experience_types)
        for domain_key in req.confident_domains:
            if domain_key in L2_TO_IDX:
                ucp_vec[L2_TO_IDX[domain_key]] = min(0.50 + exp_bonus, 1.0)

    # 학과 prior 적용
    for domain_key in s.ucp.get("dept_prior_domains", []):
        if domain_key in L2_TO_IDX:
            idx = L2_TO_IDX[domain_key]
            if ucp_vec[idx] == 0:
                ucp_vec[idx] = 0.20

    s.ucp = {
        "year": req.year,
        "completed_courses": req.completed_courses,
        "activities": [a.model_dump() for a in req.activities],
        "vector": ucp_vec.tolist(),
    }
    return {"ok": True}


@router.get("/courses")
def get_courses():
    """과목 목록을 POSTECH 학과 기준으로 그룹화해서 반환."""
    from ..core.data_loader import get_resources
    resources = get_resources()
    grouped: dict[str, list[dict]] = {}
    for r in resources:
        # labs는 제외하고 courses만 (id가 COURSE_ 로 시작하는 것)
        if not r.get("id", "").startswith("COURSE_"):
            continue
        dept = r.get("department") or "기타"
        grouped.setdefault(dept, []).append({"id": r["id"], "name": r["name"]})
    return {"courses_by_department": grouped}


# 행복 질문 개인화 데이터
_HAPPINESS_VARIANTS: dict[str, dict] = {
    "challenge": {
        "text": "당신은 지금까지 답변에서 새로운 도전과 탐구에 강하게 이끌리는 것으로 보여요. 그렇다면, 인생에서 진짜 '살아있다'는 느낌을 주는 순간은 언제인가요?",
        "options": [
            {"key": "a", "text": "아무도 풀지 못한 문제에 처음으로 접근 방법을 찾았을 때"},
            {"key": "b", "text": "실패해도 다시 도전하는 내 자신이 자랑스러울 때"},
            {"key": "c", "text": "지식의 경계를 밀어붙이며 새 가능성을 발견할 때"},
            {"key": "d", "text": "불확실한 상황에서도 내 방식대로 길을 만들어 나갈 때"},
        ],
    },
    "social": {
        "text": "당신은 지금까지 답변에서 사람과의 연결, 기여, 관계에 깊이 가치를 두는 것으로 보여요. 그렇다면, 인생에서 진짜 '살아있다'는 느낌을 주는 순간은 언제인가요?",
        "options": [
            {"key": "a", "text": "내가 한 일이 누군가의 삶을 실제로 바꿨다는 걸 알았을 때"},
            {"key": "b", "text": "신뢰하는 사람들과 깊이 연결되어 함께 무언가를 이뤄낼 때"},
            {"key": "c", "text": "내 지식과 경험이 다음 사람에게 전달되고 성장으로 이어질 때"},
            {"key": "d", "text": "공동체 안에서 내 역할이 분명하게 느껴질 때"},
        ],
    },
    "technical": {
        "text": "당신은 지금까지 답변에서 깊은 전문성과 기술적 성취에 강하게 끌리는 것으로 보여요. 그렇다면, 인생에서 진짜 '살아있다'는 느낌을 주는 순간은 언제인가요?",
        "options": [
            {"key": "a", "text": "복잡한 기술 문제를 마침내 해결했을 때의 쾌감"},
            {"key": "b", "text": "내가 아는 것이 점점 깊어지고 있다는 걸 느낄 때"},
            {"key": "c", "text": "내 손으로 만든 것이 실제로 작동하는 순간"},
            {"key": "d", "text": "특정 분야에서 내가 기여할 수 있는 게 명확해질 때"},
        ],
    },
    "autonomy": {
        "text": "당신은 지금까지 답변에서 자율성과 스스로 결정하는 것을 중요하게 여기는 것으로 보여요. 그렇다면, 인생에서 진짜 '살아있다'는 느낌을 주는 순간은 언제인가요?",
        "options": [
            {"key": "a", "text": "내 시간을 내 방식대로 쓰면서 몰입할 때"},
            {"key": "b", "text": "누가 시키지 않아도 스스로 프로젝트를 완성했을 때"},
            {"key": "c", "text": "내 판단이 옳았음을 결과로 증명했을 때"},
            {"key": "d", "text": "기존 틀을 벗어나 새로운 방식을 직접 만들어낼 때"},
        ],
    },
    "relatedness": {
        "text": "당신은 지금까지 답변에서 진심 어린 관계와 소속감에서 에너지를 얻는 것으로 보여요. 그렇다면, 인생에서 진짜 '살아있다'는 느낌을 주는 순간은 언제인가요?",
        "options": [
            {"key": "a", "text": "오랜 시간 함께한 팀과 마침내 목표를 달성했을 때"},
            {"key": "b", "text": "서로 다른 사람들이 나를 통해 연결될 때"},
            {"key": "c", "text": "나를 있는 그대로 이해해주는 사람들과 함께일 때"},
            {"key": "d", "text": "내가 속한 커뮤니티에서 긍정적인 파장을 만들어낼 때"},
        ],
    },
    "self_actualization": {
        "text": "당신은 지금까지 답변에서 자아실현과 성장 자체를 삶의 목적으로 삼는 것으로 보여요. 그렇다면, 인생에서 진짜 '살아있다'는 느낌을 주는 순간은 언제인가요?",
        "options": [
            {"key": "a", "text": "어제의 나보다 확실히 나아졌다는 걸 실감할 때"},
            {"key": "b", "text": "내가 믿는 가치관대로 살고 있다는 걸 확인할 때"},
            {"key": "c", "text": "잠재력의 한계를 넘어서는 순간"},
            {"key": "d", "text": "내가 진짜 하고 싶은 일을 하고 있다는 느낌이 들 때"},
        ],
    },
}


@router.get("/happiness-question/{session_id}")
def get_happiness_question(session_id: str):
    """세션의 현재 FDV를 분석해 개인화된 행복 질문 반환."""
    s = require_session(session_id)
    fdv = s.fdv

    scores = {
        "challenge": fdv.career_anchors["challenge"],
        "social": fdv.career_anchors["social"],
        "technical": fdv.career_anchors["technical"],
        "autonomy": fdv.sdt["autonomy"],
        "relatedness": fdv.sdt["relatedness"],
        "self_actualization": fdv.maslow["self_actualization"],
    }
    top_dim = max(scores, key=lambda k: scores[k])
    q = _HAPPINESS_VARIANTS[top_dim]
    return {
        "id": "q_happiness",
        "slot": "H",
        "text": q["text"],
        "subtext": "지금까지의 답변을 바탕으로 만들어진 질문이에요. 솔직하게 골라보세요.",
        "multi": False,
        "options": q["options"],
        "dominant_dim": top_dim,
    }


@router.post("/answer")
def submit_answer(req: AnswerRequest):
    s = require_session(req.session_id)
    all_deltas = {}
    for option_key in req.option_keys:
        deltas = apply_answer(s.fdv, req.question_id, option_key)
        all_deltas.update(deltas)
    s.answers.append({"question_id": req.question_id, "options": req.option_keys})
    return {"ok": True, "deltas": all_deltas}


@router.get("/fdv/{session_id}")
def get_fdv(session_id: str):
    s = require_session(session_id)
    return {"fdv": s.fdv.to_dict(), "phase": s.phase}
