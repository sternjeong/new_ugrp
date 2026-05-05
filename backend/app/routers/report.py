"""Report generation router."""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from ..routers.session import require_session
from ..core.matching import match_resources, match_career_types, compute_ikigai_validation
from ..core.llm import generate_report
from ..data.domain_tree import DOMAIN_TREE

router = APIRouter(prefix="/api/report", tags=["report"])


class GenerateReportRequest(BaseModel):
    session_id: str
    use_llm: bool = True  # set False to skip Claude (testing without API key)


@router.post("/generate")
def generate(req: GenerateReportRequest):
    s = require_session(req.session_id)

    career_matches = match_career_types(s.fdv, top_k=3)
    resource_matches = match_resources(s.fdv, top_k=5)
    ikigai = compute_ikigai_validation(s.fdv)

    domain_labels = []
    for l1 in DOMAIN_TREE.values():
        for l2_key, l2_val in l1["l2"].items():
            if l2_key in s.domain_l2:
                domain_labels.append(l2_val["label"])

    report_text = ""
    if req.use_llm:
        try:
            report_text = generate_report(
                fdv=s.fdv,
                career_matches=career_matches,
                resource_matches=resource_matches,
                domain_selections=domain_labels,
            )
        except Exception as e:
            report_text = f"[LLM 보고서 생성 불가: {type(e).__name__}: {e}]"
    else:
        top = career_matches[0]
        report_text = (
            f"**{top['name']}** 방향이 {top['score_pct']}% 매칭됩니다.\n"
            f"(GEMINI_API_KEY 설정 후 상세 분석이 제공됩니다.)"
        )

    s.report_text = report_text
    s.phase = 4

    return {
        "session_id": req.session_id,
        "fdv": s.fdv.to_dict(),
        "career_matches": career_matches,
        "resource_matches": resource_matches,
        "ikigai": ikigai,
        "report_text": report_text,
        "domain_labels": domain_labels,
    }


@router.get("/{session_id}")
def get_report(session_id: str):
    s = require_session(session_id)
    if s.phase < 4:
        raise HTTPException(status_code=400, detail="Report not yet generated")
    career_matches = match_career_types(s.fdv, top_k=3)
    resource_matches = match_resources(s.fdv, top_k=5)
    ikigai = compute_ikigai_validation(s.fdv)
    return {
        "fdv": s.fdv.to_dict(),
        "career_matches": career_matches,
        "resource_matches": resource_matches,
        "ikigai": ikigai,
        "report_text": s.report_text,
    }
