"""LLM wrapper — provider-agnostic via LiteLLM.

LLM_PROVIDER (env var) 하나로 provider 전환:
  groq            → groq/meta-llama/llama-4-scout-17b-16e-instruct  (기본, 10M context)
  groq_reasoning  → groq/qwen/qwen3-32b                             (추론 특화, 131K context)
  groq_fast       → groq/llama-3.1-8b-instant                       (빠른 테스트용)
  cerebras        → cerebras/llama-3.3-70b                          (초고속 무료)
  ollama          → ollama/qwen2.5:3b                               (로컬)
  ollama_7b       → ollama/qwen2.5:7b-q4_K_M                       (로컬 고품질)
  openrouter      → openrouter/meta-llama/llama-4-scout:free
  gemini          → gemini/gemini-2.0-flash-lite                    (레거시 fallback)
"""
import os
import logging
import litellm
from .fdv_model import FDV

logger = logging.getLogger(__name__)
litellm.drop_params = True  # 미지원 파라미터 자동 무시
litellm.suppress_debug_info = True

_PROVIDER_MODEL_MAP: dict[str, str] = {
    "groq":           "groq/meta-llama/llama-4-scout-17b-16e-instruct",
    "groq_reasoning": "groq/qwen/qwen3-32b",
    "groq_fast":      "groq/llama-3.1-8b-instant",
    "cerebras":       "cerebras/llama-3.3-70b",
    "ollama":         "ollama/qwen2.5:3b",
    "ollama_7b":      "ollama/qwen2.5:7b-q4_K_M",
    "openrouter":     "openrouter/meta-llama/llama-4-scout:free",
    "gemini":         "gemini/gemini-2.0-flash-lite",
}

SYSTEM_PROMPT = """당신은 3분커리의 AI 진로 분석 전문가입니다.
사용자의 FDV(욕망 벡터) 분석 결과와 매칭 점수를 바탕으로,
근거 있고 설득력 있는 진로 방향 보고서를 작성합니다.
구체적인 수치와 차원별 근거를 제시하며, 따뜻하고 명료한 한국어로 작성합니다.

중요: 반드시 한국어로만 작성하세요. 영어·중국어·일어 등 다른 언어를 절대 섞지 마세요."""


def _get_model() -> str:
    provider = os.environ.get("LLM_PROVIDER", "groq")
    return _PROVIDER_MODEL_MAP.get(provider, provider)


def _build_prompt(
    fdv: FDV,
    career_matches: list[dict],
    resource_matches: list[dict],
    domain_selections: list[str],
) -> str:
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
    career_summary = "\n".join(
        f"• {c['name']} (매칭 {c['score_pct']}%) — {c['market_note']}"
        for c in career_matches[:3]
    )
    resource_summary = "\n".join(
        f"• [{r['type']}] {r['name']} (매칭 {r['score_pct']}%)"
        for r in resource_matches[:5]
    )
    domains_str = ", ".join(domain_selections) if domain_selections else "미선택"
    return f"""다음 사용자의 진로 분석 결과를 바탕으로 개인화된 보고서를 작성해주세요.

[선택한 관심 도메인]
{domains_str}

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

보고서 길이: 약 400-500자 (한국어 기준). 따뜻하고 개인화된 톤으로 작성해주세요."""


def _template_report(
    fdv: FDV,
    career_matches: list[dict],
    resource_matches: list[dict],
) -> str:
    """모든 LLM 호출 실패 시 FDV 데이터 기반 템플릿 보고서."""
    top = career_matches[0] if career_matches else {}
    second = career_matches[1] if len(career_matches) > 1 else {}
    third = career_matches[2] if len(career_matches) > 2 else {}
    top_res = resource_matches[0] if resource_matches else {}

    dominant = max(
        {
            "자아실현 지향": fdv.maslow["self_actualization"],
            "사회기여 지향": fdv.career_anchors["social"],
            "기술 전문성 지향": fdv.career_anchors["technical"],
            "자율성 지향": fdv.sdt["autonomy"],
        }.items(),
        key=lambda x: x[1],
    )[0]

    lines = [
        "**핵심 욕망 프로파일**",
        f"당신은 {dominant} 성향이 두드러지며, "
        f"자아실현({fdv.maslow['self_actualization']:.0%})·"
        f"기술역량({fdv.career_anchors['technical']:.0%})·"
        f"자율성({fdv.sdt['autonomy']:.0%}) 차원에서 뚜렷한 욕망 벡터를 보입니다.",
        "",
        f"**추천 진로 1위: {top.get('name', '—')} ({top.get('score_pct', 0)}% 매칭)**",
        top.get("description", ""),
        "",
    ]
    if second:
        lines.append(
            f"**2위 {second.get('name','')} ({second.get('score_pct',0)}%)** "
            f"— {second.get('market_note','')}"
        )
    if third:
        lines.append(
            f"**3위 {third.get('name','')} ({third.get('score_pct',0)}%)** "
            f"— {third.get('market_note','')}"
        )
    if top_res:
        desc = top_res.get("description", "")[:60]
        lines += [
            "",
            f"**지금 시작할 수 있는 것**: [{top_res.get('type','')}] "
            f"{top_res.get('name','')} — {desc}…",
        ]
    lines += [
        "",
        "*(AI 요약 생성 실패 — 템플릿 보고서로 대체되었습니다. "
        "GROQ_API_KEY를 backend/.env에 설정해 주세요.)*",
    ]
    return "\n".join(lines)


def generate_report(
    fdv: FDV,
    career_matches: list[dict],
    resource_matches: list[dict],
    domain_selections: list[str],
) -> str:
    """LiteLLM을 통해 보고서를 생성한다. 실패 시 템플릿 fallback."""
    model = _get_model()
    prompt = _build_prompt(fdv, career_matches, resource_matches, domain_selections)

    try:
        response = litellm.completion(
            model=model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            max_tokens=1024,
            temperature=0.7,
        )
        text = response.choices[0].message.content
        if text and text.strip():
            return text.strip()
        logger.warning("Empty response from %s", model)
    except litellm.RateLimitError as e:
        logger.warning("Rate limit on %s: %s", model, e)
    except litellm.AuthenticationError as e:
        logger.error("Auth error on %s (키 확인 필요): %s", model, e)
    except litellm.BadRequestError as e:
        logger.error("Bad request to %s: %s", model, e)
    except Exception as e:
        logger.error("LLM call failed (%s): %s", model, e)

    return _template_report(fdv, career_matches, resource_matches)
