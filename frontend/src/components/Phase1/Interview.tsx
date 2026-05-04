import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useStore } from '../../lib/store'
import { getQuestions, submitAnswer, getFDV } from '../../lib/api'
import type { Question } from '../../lib/api'

interface Props { onComplete: () => void }

export default function Interview({ onComplete }: Props) {
  const { sessionId, setFDV, setPhase } = useStore()
  const [questions, setQuestions] = useState<Question[]>([])
  const [idx, setIdx] = useState(0)
  const [selected, setSelected] = useState<string[]>([])
  const [loading, setLoading] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    setLoading(true)
    getQuestions().then(r => setQuestions(r.questions)).finally(() => setLoading(false))
  }, [])

  if (loading || questions.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-white/40 text-sm animate-pulse">인터뷰 준비 중...</div>
      </div>
    )
  }

  const q = questions[idx]
  const isLast = idx === questions.length - 1
  const progress = ((idx + 1) / questions.length) * 100

  const toggle = (key: string) => {
    if (q.multi) {
      setSelected(prev => prev.includes(key) ? prev.filter(k => k !== key) : [...prev, key])
    } else {
      setSelected([key])
    }
  }

  const handleNext = async () => {
    if (!sessionId || selected.length === 0) return
    setSubmitting(true)
    try {
      await submitAnswer(sessionId, q.id, selected)
      if (isLast) {
        const fdvData = await getFDV(sessionId)
        setFDV(fdvData.fdv)
        setPhase(2)
        onComplete()
      } else {
        setIdx(i => i + 1)
        setSelected([])
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="max-w-2xl mx-auto px-6 py-10">
      {/* Progress */}
      <div className="mb-8">
        <div className="flex justify-between text-xs text-white/40 mb-2">
          <span>질문 {idx + 1} / {questions.length}</span>
          <span>{Math.round(progress)}% 완료</span>
        </div>
        <div className="h-1 bg-white/8 rounded-full overflow-hidden">
          <motion.div className="h-full bg-[#c9a97a] rounded-full"
            initial={{ width: 0 }} animate={{ width: `${progress}%` }} transition={{ duration: 0.4 }} />
        </div>
      </div>

      <AnimatePresence mode="wait">
        <motion.div key={q.id}
          initial={{ opacity: 0, x: 30 }} animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: -30 }} transition={{ duration: 0.3 }}>

          {/* Slot badge */}
          <span className="text-xs font-semibold tracking-widest text-[#c9a97a]/60 uppercase">
            Slot {q.slot}
          </span>

          {/* Question */}
          <h2 className="text-2xl font-semibold text-white mt-3 leading-snug">{q.text}</h2>
          <p className="text-white/40 text-sm mt-2">{q.subtext}</p>

          {/* Options */}
          <div className="mt-8 space-y-3">
            {q.options.map((opt, i) => {
              const isSelected = selected.includes(opt.key)
              return (
                <motion.button key={opt.key}
                  initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.05 }}
                  onClick={() => toggle(opt.key)}
                  className={`
                    w-full text-left px-5 py-4 rounded-2xl border transition-all duration-200 group
                    ${isSelected
                      ? 'border-[#c9a97a]/50 bg-[#c9a97a]/10 shadow-[0_0_20px_rgba(201,169,122,0.1)]'
                      : 'border-white/8 bg-white/3 hover:border-white/20 hover:bg-white/5'}
                  `}>
                  <div className="flex items-start gap-4">
                    <span className={`
                      mt-0.5 w-6 h-6 rounded-full border flex-shrink-0 flex items-center justify-center text-xs font-bold
                      transition-all duration-200
                      ${isSelected
                        ? 'border-[#c9a97a] bg-[#c9a97a] text-[#060d18]'
                        : 'border-white/20 text-white/30 group-hover:border-white/40'}
                    `}>
                      {isSelected ? '✓' : opt.key.toUpperCase()}
                    </span>
                    <span className={`text-sm leading-relaxed ${isSelected ? 'text-white' : 'text-white/60 group-hover:text-white/80'}`}>
                      {opt.text}
                    </span>
                  </div>
                </motion.button>
              )
            })}
          </div>

          {/* Next */}
          <div className="mt-8 flex gap-3">
            {idx > 0 && (
              <button onClick={() => { setIdx(i => i - 1); setSelected([]) }}
                className="px-4 py-3 text-sm text-white/40 hover:text-white/70 transition-colors">
                ← 이전
              </button>
            )}
            <motion.button whileTap={{ scale: 0.97 }}
              onClick={handleNext}
              disabled={selected.length === 0 || submitting}
              className={`
                flex-1 py-3 px-6 rounded-xl text-sm font-semibold transition-all duration-200
                ${selected.length === 0 || submitting
                  ? 'bg-white/5 text-white/20 cursor-not-allowed'
                  : isLast
                    ? 'bg-[#c9a97a] text-[#060d18] hover:bg-[#d4b896] shadow-[0_0_24px_rgba(201,169,122,0.25)]'
                    : 'bg-white/10 text-white/80 hover:bg-white/15 border border-white/10'}
              `}>
              {submitting ? '처리 중...' : isLast ? '욕망 분석 결과 보기 →' : '다음 질문'}
            </motion.button>
          </div>
        </motion.div>
      </AnimatePresence>
    </div>
  )
}
