"""Gemini API wrapper for report generation."""
import os
from google import genai
from google.genai import types
from ..core.fdv_model import FDV

_client: genai.Client | None = None

SYSTEM_PROMPT = """당신은 3분커리의 AI 진로 분석 전문가입니다.
사용자의 FDV(욕망 벡터) 분석 결과와 매칭 점수를 바탕으로,
근거 있고 설득력 있는 진로 방향 보고서를 작성합니다.
구체적인 수치와 차원별 근거를 제시하며, 따뜻하고 명료한 한국어로 작성합니다."""


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set. Please add it to backend/.env")
        _client = genai.Client(api_key=api_key)
    return _client


def generate_report(
    fdv: FDV,
    career_matches: list[dict],
    resource_matches: list[dict],
    domain_selections: list[str],
) -> str:
    """Generate a personalized career report using Gemini."""
    client = _get_client()

    fdv_summary = (
        f"[FDV 욕망 프로파일]\n"
        f"• Maslow: 자아실현 {fdv.maslow['self_actualization']:.2f} / "
        f"존중 {fdv.maslow['esteem']:.2f} / "
        f"소속 {fdv.maslow['belonging']:.2f} / "
        f"안전 {fdv.maslow['safety']:.2f}\n"
        f"• RIASEC: R={fdv.riasec['R']:.2f} I={fdv.riasec['I']:.2f} "
        f"A={fdv.riasec['A']:.2f} S={fdv.riasec['S']:.2f} "
        f"E={fdv.riasec['E']:.2f} C={fdv.riasec['C']:.2f}\n"
        f"• SDT: 자율성 {fdv.sdt['autonomy']:.2f} / "
        f"유능감 {fdv.sdt['competence']:.2f} / "
        f"관계성 {fdv.sdt['relatedness']:.2f}\n"
        f"• Career Anchors: 기술 {fdv.career_anchors['technical']:.2f} / "
        f"도전 {fdv.career_anchors['challenge']:.2f} / "
        f"자율 {fdv.career_anchors['autonomy']:.2f} / "
        f"사회기여 {fdv.career_anchors['social']:.2f}"
    )

    career_summary = "\n".join([
        f"• {c['name']} (매칭 {c['score_pct']}%) — {c['market_note']}"
        for c in career_matches[:3]
    ])

    resource_summary = "\n".join([
        f"• [{r['type']}] {r['name']} (매칭 {r['score_pct']}%)"
        for r in resource_matches[:5]
    ])

    prompt = f"""다음 사용자의 진로 분석 결과를 바탕으로 개인화된 보고서를 작성해주세요.

[선택한 관심 도메인]
{', '.join(domain_selections) if domain_selections else '미선택'}

{fdv_summary}

[진로 방향 매칭 Top 3]
{career_summary}

[추천 과목/연구실 Top 5]
{resource_summary}

[보고서 구성]
1. **핵심 욕망 프로파일 요약** (2-3문장, FDV 수치 기반)
2. **추천 진로 방향 1위 심층 분석** — 왜 이 경로가 나에게 맞는지, 어떤 FDV 차원이 일치하는지
3. **진로 방향 2·3위 간략 설명**
4. **지금 바로 시작할 수 있는 것** — 추천 과목/연구실 중 1-2개 집중 소개
5. **Ikigai 균형 체크** — 4원소 중 보완이 필요한 부분이 있다면 조언

보고서 길이: 약 400-500자 (한국어 기준). 따뜻하고 개인화된 톤으로 작성해주세요.
"""

    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            max_output_tokens=1024,
        ),
    )
    return response.text
