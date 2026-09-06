import { motion } from 'framer-motion'
import { useStore } from '../../lib/store'

const TYPE_ICON: Record<string, string> = { course: '📘', lab: '🔬' }

export default function Report() {
  const { careerMatches, resourceMatches, ikigai, reportText, domainLabels, reset } = useStore()

  return (
    <div className="max-w-3xl mx-auto px-6 py-10">
      <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}>
        <span className="text-xs font-semibold tracking-widest text-[#c9a97a]/70 uppercase">Phase 4 · 진로 분석 보고서</span>
        <h2 className="text-2xl font-semibold text-white mt-2">나의 진로 방향 분석</h2>
        {domainLabels.length > 0 && (
          <div className="flex flex-wrap gap-2 mt-3">
            {domainLabels.map(l => (
              <span key={l} className="text-xs px-2.5 py-1 rounded-full bg-white/8 text-white/50 border border-white/8">{l}</span>
            ))}
          </div>
        )}

        {/* LLM Report */}
        {reportText && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.2 }}
            className="mt-8 p-6 bg-white/3 border border-white/8 rounded-2xl">
            <p className="text-sm font-semibold text-[#c9a97a] mb-3">AI 분석 요약</p>
            <p className="text-white/75 text-sm leading-relaxed whitespace-pre-wrap">{reportText}</p>
          </motion.div>
        )}

        {/* Career Matches */}
        <div className="mt-8">
          <p className="text-sm font-semibold text-white/60 mb-4 uppercase tracking-wider">진로 방향 매칭</p>
          <div className="space-y-4">
            {careerMatches.map((c, i) => (
              <motion.div key={c.id}
                initial={{ opacity: 0, x: -20 }} animate={{ opacity: 1, x: 0 }}
                transition={{ delay: 0.1 * i }}
                className={`p-5 rounded-2xl border transition-all ${
                  i === 0
                    ? 'border-[#c9a97a]/40 bg-[#c9a97a]/8 shadow-[0_0_30px_rgba(201,169,122,0.1)]'
                    : 'border-white/8 bg-white/3'
                }`}>
                <div className="flex items-start justify-between gap-4">
                  <div className="flex items-center gap-3">
                    {i === 0 && <span className="text-[#c9a97a] font-bold text-lg">#1</span>}
                    {i > 0 && <span className="text-white/30 font-semibold">#{i + 1}</span>}
                    <div>
                      <p className={`font-semibold ${i === 0 ? 'text-[#c9a97a]' : 'text-white/80'}`}>{c.name}</p>
                      <p className="text-xs text-white/40 mt-0.5">{c.market_note}</p>
                    </div>
                  </div>
                  <div className="text-right flex-shrink-0">
                    <span className={`text-2xl font-bold ${i === 0 ? 'text-[#c9a97a]' : 'text-white/50'}`}>{c.score_pct}%</span>
                    <p className="text-xs text-white/30">매칭</p>
                  </div>
                </div>
                <p className="text-sm text-white/50 mt-3 leading-relaxed">{c.description}</p>

                {/* Breakdown bars */}
                <div className="mt-4 grid grid-cols-2 gap-x-6 gap-y-2">
                  {Object.entries(c.breakdown).map(([k, v]) => (
                    <div key={k}>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="text-white/30 capitalize">{k.replace('_', ' ')}</span>
                        <span className="text-white/50">{v}%</span>
                      </div>
                      <div className="h-1 bg-white/5 rounded-full overflow-hidden">
                        <motion.div className="h-full rounded-full"
                          style={{ background: i === 0 ? '#c9a97a' : 'rgba(255,255,255,0.2)' }}
                          initial={{ width: 0 }} animate={{ width: `${v}%` }} transition={{ delay: 0.3 + i * 0.1 }} />
                      </div>
                    </div>
                  ))}
                </div>
              </motion.div>
            ))}
          </div>
        </div>

        {/* Resource Matches */}
        <div className="mt-8">
          <p className="text-sm font-semibold text-white/60 mb-4 uppercase tracking-wider">추천 과목 / 연구실</p>
          <div className="space-y-3">
            {resourceMatches.map((r, i) => (
              <motion.div key={r.id}
                initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.05 * i }}
                className="flex items-start gap-4 p-4 rounded-xl border border-white/8 bg-white/3 hover:border-white/15 transition-all">
                <span className="text-xl mt-0.5 flex-shrink-0">{TYPE_ICON[r.type]}</span>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-white/30 uppercase">{r.type}</span>
                    <span className="text-xs text-white/20">·</span>
                    <span className="text-xs font-mono text-white/30">{r.id}</span>
                  </div>
                  <p className="text-sm font-medium text-white/80 mt-0.5">{r.name}</p>
                  <p className="text-xs text-white/40 mt-1 leading-relaxed line-clamp-2">{r.description}</p>
                </div>
                <div className="flex-shrink-0 text-right">
                  <span className="text-sm font-bold text-[#c9a97a]">{r.score_pct}%</span>
                </div>
              </motion.div>
            ))}
          </div>
        </div>

        {/* Ikigai */}
        {ikigai && (
          <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.5 }}
            className="mt-8 p-5 bg-white/3 border border-white/8 rounded-2xl">
            <p className="text-sm font-semibold text-white/60 mb-4">Ikigai 균형 검증</p>
            <div className="grid grid-cols-4 gap-3">
              {Object.entries(ikigai).map(([k, v]) => {
                const labels: Record<string, string> = {
                  passion: '열정 (Passion)', profession: '실력 (Profession)',
                  mission: '사명 (Mission)', vocation: '생계 (Vocation)',
                }
                const score = Math.round(v * 100)
                const isLow = score < 40
                return (
                  <div key={k} className="text-center">
                    <div className={`text-2xl font-bold ${isLow ? 'text-red-400/70' : 'text-[#c9a97a]'}`}>{score}%</div>
                    <div className="text-xs text-white/40 mt-1 leading-tight">{labels[k]}</div>
                    {isLow && <div className="text-xs text-red-400/60 mt-1">보완 필요</div>}
                  </div>
                )
              })}
            </div>
          </motion.div>
        )}

        {/* Restart */}
        <motion.button whileTap={{ scale: 0.97 }}
          onClick={reset}
          className="w-full mt-8 py-3 px-6 rounded-xl border border-white/10 text-sm text-white/40 hover:text-white/60 hover:border-white/20 transition-all">
          처음부터 다시 하기
        </motion.button>
      </motion.div>
    </div>
  )
}
