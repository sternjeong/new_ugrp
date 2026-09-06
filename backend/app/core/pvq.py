"""PVQ-RR 응답을 Schwartz 19가치 우선순위로 채점한다."""

from ..data.pvq_forms import FORMS


SCORING_VERSION = "pvq-rr-19-mean-centered-complete-v1"
SCORING_SOURCE = "https://doi.org/10.13140/RG.2.2.35393.56165"
VALUE_ITEMS = {
    "self_direction_thought": (1, 23, 39),
    "self_direction_action": (16, 30, 56),
    "stimulation": (10, 28, 43),
    "hedonism": (3, 36, 46),
    "achievement": (17, 32, 48),
    "power_dominance": (6, 29, 41),
    "power_resources": (12, 20, 44),
    "face": (9, 24, 49),
    "security_personal": (13, 26, 53),
    "security_societal": (2, 35, 50),
    "tradition": (18, 33, 40),
    "conformity_rules": (15, 31, 42),
    "conformity_interpersonal": (4, 22, 51),
    "humility": (7, 38, 54),
    "universalism_nature": (8, 21, 45),
    "universalism_concern": (5, 37, 52),
    "universalism_tolerance": (14, 34, 57),
    "benevolence_caring": (11, 25, 47),
    "benevolence_dependability": (19, 27, 55),
}


def score_pvq(responses: list[int | None], *, form_id: str) -> dict:
    """배열 위치가 문항 번호인 57칸 배열을 채점한다. None은 미응답이다."""
    if not isinstance(form_id, str) or form_id not in FORMS:
        raise ValueError("등록되지 않은 설문 형식입니다.")
    if not isinstance(responses, list) or len(responses) != 57:
        raise ValueError("응답은 문항 순서대로 정확히 57칸인 배열이어야 합니다.")
    for item_id, response in enumerate(responses, 1):
        if response is not None and (type(response) is not int or not 1 <= response <= 6):
            raise ValueError(f"문항 {item_id}: 응답은 1~6 정수 또는 None이어야 합니다.")

    missing = [i for i, response in enumerate(responses, 1) if response is None]
    result = {
        "schema_version": "pvq-value-profile-v1",
        "instrument": "PVQ-RR",
        "form_id": form_id,
        **FORMS[form_id],
        "use_status": "internal_review",
        "scoring_version": SCORING_VERSION,
        "scoring_source": SCORING_SOURCE,
        "dimension_order": list(VALUE_ITEMS),
        "responses": responses.copy(),
        "status": "incomplete" if missing else "complete",
        "answered_count": 57 - len(missing),
        "missing_item_ids": missing,
        "mrat": None,
        "values": None,
        "quality_flags": [],
    }
    if missing:
        return result

    mrat = sum(responses) / 57
    result["mrat"] = mrat
    result["values"] = {}
    for value, item_ids in VALUE_ITEMS.items():
        raw = sum(responses[i - 1] for i in item_ids) / 3
        result["values"][value] = {"raw": raw, "centered": raw - mrat}
    if len(set(responses)) == 1:
        result["quality_flags"].append("uniform_responses")
    return result
