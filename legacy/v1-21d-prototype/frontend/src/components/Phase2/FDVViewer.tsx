import { useState } from 'react'
import { motion } from 'framer-motion'
import { RadarChart, PolarGrid, PolarAngleAxis, Radar, ResponsiveContainer, Tooltip } from 'recharts'
import { useStore } from '../../lib/store'
import { generateReport } from '../../lib/api'

interface Props { onComplete: () => void }

const FRAMEWORK_COLORS = {
  maslow: '#c9a97a',
  riasec: '#4F8EF7',
  sdt: '#2ECC71',
  career_anchors: '#9B59B6',
}

const FRAMEWORK_LABELS: Record<string, string> = {
  maslow: 'Maslow 욕구',
  riasec: 'RIASEC 성향',
  sdt: 'SDT 동기',
  career_anchors: 'Career Anchors',
}

export default function FDVViewer({ onComplete }: Props) {
  const { sessionId, fdv, setPhase, setReport } = useStore()
  const [isGenerating, setIsGenerating] = useState(false)
  const [genError, setGenError] = useState<string | null>(null)

  if (!fdv) return null

  // Build radar data per framework
  const radarData = {
    maslow: [
      { dim: '자아실현', value: Math.round(fdv.maslow.self_actualization * 100) },
      { dim: '존중/성취', value: Math.round(fdv.maslow.esteem * 100) },
      { dim: '소속/관계', value: Math.round(fdv.maslow.belonging * 100) },
      { dim: '안전/안정', value: Math.round(fdv.maslow.safety * 100) },
    ],
    riasec: [
      { dim: 'Realistic', value: Math.round(fdv.riasec.R * 100) },
      { dim: 'Investigative', value: Math.round(fdv.riasec.I * 100) },
      { dim: 'Artistic', value: Math.round(fdv.riasec.A * 100) },
      { dim: 'Social', value: Math.round(fdv.riasec.S * 100) },
      { dim: 'Enterprising', value: Math.round(fdv.riasec.E * 100) },
      { dim: 'Conventional', value: Math.round(fdv.riasec.C * 100) },
    ],
    sdt: [
      { dim: '자율성', value: Math.round(fdv.sdt.autonomy * 100) },
      { dim: '유능감', value: Math.round(fdv.sdt.competence * 100) },
      { dim: '관계성', value: Math.round(fdv.sdt.relatedness * 100) },
    ],
    career_anchors: [
      { dim: '기술/전문성', value: Math.round(fdv.career_anchors.technical * 100) },
      { dim: '조직관리', value: Math.round(fdv.career_anchors.managerial * 100) },
      { dim: '자율/독립', value: Math.round(fdv.career_anchors.autonomy * 100) },
      { dim: '안전/안정', value: Math.round(fdv.career_anchors.security * 100) },
      { dim: '창업/창의', value: Math.round(fdv.career_anchors.entrepreneurial * 100) },
      { dim: '사회 기여', value: Math.round(fdv.career_anchors.social * 100) },
      { dim: '순수 도전', value: Math.round(fdv.career_anchors.challenge * 100) },
      { dim: '라이프스타일', value: Math.round(fdv.career_anchors.lifestyle * 100) },
    ],
  }

  const handleGenerateReport = async () => {
    if (!sessionId) return
    setIsGenerating(true)
    setGenError(null)
    try {
      const data = await generateReport(sessionId, true)
      setReport(data)
      setPhase(4)
      onComplete()
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : '알 수 없는 오류'
      // axios error
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      const detail = (e as any)?.response?.data?.detail
      setGenError(detail ?? msg)
    } finally {
      setIsGenerating(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto px-6 py-10">
      <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
        <span className="text-xs font-semibold tracking-widest text-[#c9a97a]/70 uppercase">Phase 2 · 욕망 프로파일</span>
        <h2 className="text-2xl font-semibold text-white mt-2">당신의 Fundamental Desire Vector</h2>
        <p className="text-white/50 text-sm mt-2">21개 차원으로 분석된 근본적 욕망 프로파일입니다. 인터뷰 답변을 통해 Bayesian 업데이트된 결과예요.</p>

        <div className="grid grid-cols-2 gap-6 mt-8">
          {(Object.keys(radarData) as Array<keyof typeof radarData>).map((fw, i) => (
            <motion.div key={fw}
              initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }}
              transition={{ delay: i * 0.1 }}
              className="bg-white/3 border border-white/8 rounded-2xl p-5">
              <div className="flex items-center gap-2 mb-4">
                <div className="w-2 h-2 rounded-full" style={{ background: FRAMEWORK_COLORS[fw] }} />
                <span className="text-sm font-medium text-white/70">{FRAMEWORK_LABELS[fw]}</span>
              </div>
              <ResponsiveContainer width="100%" height={180}>
                <RadarChart data={radarData[fw]} margin={{ top: 10, right: 20, bottom: 10, left: 20 }}>
                  <PolarGrid stroke="rgba(255,255,255,0.06)" />
                  <PolarAngleAxis dataKey="dim" tick={{ fill: 'rgba(255,255,255,0.4)', fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{ background: '#0a1628', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 12 }}
                    // eslint-disable-next-line @typescript-eslint/no-explicit-any
                  formatter={((v: any) => [`${v}%`, '점수']) as any}
                  />
                  <Radar dataKey="value" stroke={FRAMEWORK_COLORS[fw]}
                    fill={FRAMEWORK_COLORS[fw]} fillOpacity={0.15} strokeWidth={2} />
                </RadarChart>
              </ResponsiveContainer>

              {/* Top dimension highlight */}
              <div className="mt-2 pt-3 border-t border-white/5">
                {[...radarData[fw]].sort((a, b) => b.value - a.value).slice(0, 2).map(d => (
                  <div key={d.dim} className="flex justify-between text-xs mt-1">
                    <span className="text-white/50">{d.dim}</span>
                    <span style={{ color: FRAMEWORK_COLORS[fw] }} className="font-semibold">{d.value}%</span>
                  </div>
                ))}
              </div>
            </motion.div>
          ))}
        </div>

        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.5 }}
          className="mt-8 p-5 bg-[#c9a97a]/5 border border-[#c9a97a]/20 rounded-2xl">
          <p className="text-sm text-white/70 leading-relaxed">
            이 프로파일이 <span className="text-[#c9a97a] font-medium">나를 잘 반영하나요?</span>
            {' '}지금은 수정 기능을 개발 중입니다. 프로파일을 기반으로 진로 방향과 추천 과목·연구실을 분석할게요.
          </p>
        </motion.div>

        {genError && (
          <div className="mt-4 p-4 rounded-xl border border-red-400/30 bg-red-400/5 text-sm text-red-400/80">
            보고서 생성 중 오류: {genError}
          </div>
        )}

        <motion.button whileTap={{ scale: 0.97 }}
          onClick={handleGenerateReport}
          disabled={isGenerating}
          className={`w-full mt-6 py-4 px-6 rounded-xl font-semibold text-sm transition-colors
            ${isGenerating
              ? 'bg-white/10 text-white/30 cursor-not-allowed'
              : 'bg-[#c9a97a] text-[#060d18] hover:bg-[#d4b896] shadow-[0_0_32px_rgba(201,169,122,0.3)]'}`}>
          {isGenerating ? '분석 중... (약 10~20초 소요)' : '진로 분석 보고서 생성하기 →'}
        </motion.button>
      </motion.div>
    </div>
  )
}
