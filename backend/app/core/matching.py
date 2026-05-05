"""Resource and career type matching using FDV cosine similarity."""
import numpy as np
from .fdv_model import FDV, profile_to_vector, cosine_sim
from .data_loader import get_resources
from ..data.career_types import CAREER_TYPES


def _infer_type(resource_id: str) -> str:
    """id 접두어로 리소스 타입을 파생 (type 필드 제거 대응)."""
    if resource_id.startswith("LAB_"):
        return "lab"
    return "course"


def match_resources(fdv: FDV, top_k: int = 5) -> list[dict]:
    """Return top-k resources ranked by cosine similarity with FDV."""
    resources = get_resources()
    fdv_vec = fdv.to_vector()
    results = []
    for resource in resources:
        res_vec = profile_to_vector(resource["fdv_profile"])
        score = cosine_sim(fdv_vec, res_vec)
        results.append({
            "id": resource["id"],
            "type": resource.get("type") or _infer_type(resource["id"]),
            "name": resource["name"],
            "description": resource["description"],
            "l2_domains": resource.get("l2_domains", []),
            "score": round(score, 4),
            "score_pct": round(score * 100, 1),
        })
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]


def match_career_types(fdv: FDV, top_k: int = 3) -> list[dict]:
    """Return top-k career types ranked by FDV cosine similarity."""
    fdv_vec = fdv.to_vector()
    results = []
    for ct in CAREER_TYPES:
        ct_vec = profile_to_vector(ct["fdv_profile"])
        score = cosine_sim(fdv_vec, ct_vec)

        # Compute per-framework breakdown for explainability
        maslow_score   = cosine_sim(fdv_vec[:4],   ct_vec[:4])
        riasec_score   = cosine_sim(fdv_vec[4:10],  ct_vec[4:10])
        sdt_score      = cosine_sim(fdv_vec[10:13], ct_vec[10:13])
        ca_score       = cosine_sim(fdv_vec[13:],   ct_vec[13:])

        results.append({
            "id": ct["id"],
            "name": ct["name"],
            "description": ct["description"],
            "market_note": ct["market_note"],
            "score": round(score, 4),
            "score_pct": round(score * 100, 1),
            "breakdown": {
                "maslow":         round(maslow_score * 100, 1),
                "riasec":         round(riasec_score * 100, 1),
                "sdt":            round(sdt_score * 100, 1),
                "career_anchors": round(ca_score * 100, 1),
            },
        })
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:top_k]


def compute_ikigai_validation(fdv: FDV) -> dict:
    """Map FDV to Ikigai 4 elements for balance check."""
    r = fdv.riasec
    m = fdv.maslow
    s = fdv.sdt
    ca = fdv.career_anchors
    return {
        "passion":    round((r["I"] + r["A"] + m["self_actualization"] + s["autonomy"]) / 4, 3),
        "profession": round((ca["technical"] + ca["challenge"] + s["competence"]) / 3, 3),
        "mission":    round((ca["social"] + m["belonging"] + s["relatedness"]) / 3, 3),
        "vocation":   round((m["safety"] + ca["security"] + r["E"]) / 3, 3),
    }
