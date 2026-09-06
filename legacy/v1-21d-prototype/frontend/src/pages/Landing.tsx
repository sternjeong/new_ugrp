import { motion } from 'framer-motion'
import { useStore } from '../lib/store'
import { startSession } from '../lib/api'

export default function Landing() {
  const { setSession, setPhase } = useStore()

  const handleStart = async () => {
    const data = await startSession()
    setSession(data.session_id)
    setPhase(0)   // go to domain selector
  }

  return (
    <div className="min-h-screen flex flex-col items-center justify-center px-6 relative overflow-hidden">
      {/* Background glow */}
      <div className="absolute inset-0 pointer-events-none">
        <div className="absolute top-1/3 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px]
          bg-[#c9a97a]/4 rounded-full blur-[120px]" />
        <div className="absolute top-2/3 left-1/4 w-[300px] h-[300px]
          bg-[#4F8EF7]/4 rounded-full blur-[80px]" />
      </div>

      <motion.div className="relative z-10 text-center max-w-2xl"
        initial={{ opacity: 0, y: 30 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.7 }}>

        {/* Logo */}
        <motion.div initial={{ scale: 0.8, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}
          transition={{ delay: 0.2 }}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-full border border-[#c9a97a]/20
            bg-[#c9a97a]/5 mb-8">
          <span className="w-2 h-2 rounded-full bg-[#c9a97a] animate-pulse" />
          <span className="text-[#c9a97a] text-sm font-medium tracking-wide">AI 진로 설계 파트너</span>
        </motion.div>

        {/* Title */}
        <motion.h1 initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.3 }}
          className="text-5xl sm:text-6xl font-bold text-white tracking-tight leading-none">
          3분커리
        </motion.h1>

        <motion.p initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.4 }}
          className="mt-6 text-lg text-white/50 leading-relaxed max-w-lg mx-auto">
          표면적 관심사 뒤에 숨은 <span className="text-white/80">근본적 욕망</span>을 발견하고,
          나에게 진정으로 맞는 진로를 찾아드립니다.
        </motion.p>

        {/* Features */}
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.5 }}
          className="grid grid-cols-3 gap-4 mt-10">
          {[
            { icon: '🎯', label: '욕망 분해', desc: '21차원 FDV 분석' },
            { icon: '🧠', label: '심리학 기반', desc: 'Maslow·RIASEC·SDT·Career Anchors' },
            { icon: '📊', label: '진로 매칭', desc: '12가지 방향 × 15개 자원' },
          ].map((f, i) => (
            <div key={i} className="p-4 rounded-2xl border border-white/8 bg-white/3">
              <div className="text-2xl mb-2">{f.icon}</div>
              <div className="text-sm font-medium text-white/80">{f.label}</div>
              <div className="text-xs text-white/40 mt-1">{f.desc}</div>
            </div>
          ))}
        </motion.div>

        {/* CTA */}
        <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.6 }}
          className="mt-10 flex flex-col items-center gap-3">
          <motion.button whileHover={{ scale: 1.03 }} whileTap={{ scale: 0.97 }}
            onClick={handleStart}
            className="px-10 py-4 rounded-2xl bg-[#c9a97a] text-[#060d18] font-bold text-base
              hover:bg-[#d4b896] transition-colors shadow-[0_0_40px_rgba(201,169,122,0.3)]">
            시작하기 — 약 5분 소요
          </motion.button>
          <p className="text-xs text-white/25">인터뷰 10문항 · 저장 없이 진행 · 언제든 다시 시작 가능</p>
        </motion.div>
      </motion.div>
    </div>
  )
}
