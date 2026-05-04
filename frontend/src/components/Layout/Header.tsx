interface HeaderProps {
  phase: number
  totalPhases?: number
}

const PHASE_LABELS = ['도메인 탐색', '인터뷰', '욕망 확인', '결과 보고서']
const PHASE_MAP: Record<number, number> = { 0: 0, 1: 1, 2: 2, 4: 3 }

export default function Header({ phase }: HeaderProps) {
  const step = PHASE_MAP[phase] ?? 0

  return (
    <header className="w-full border-b border-white/5 bg-[#060d18]/80 backdrop-blur-sm sticky top-0 z-50">
      <div className="max-w-3xl mx-auto px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="text-[#c9a97a] font-bold text-lg tracking-tight">3분커리</span>
          <span className="text-white/20 text-sm">·</span>
          <span className="text-white/40 text-sm">AI 진로 설계 파트너</span>
        </div>
        <div className="flex items-center gap-2">
          {PHASE_LABELS.map((label, i) => (
            <div key={i} className="flex items-center gap-2">
              <div className={`
                flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-medium transition-all
                ${i === step
                  ? 'bg-[#c9a97a]/20 text-[#c9a97a] border border-[#c9a97a]/30'
                  : i < step
                    ? 'text-white/30'
                    : 'text-white/20'}
              `}>
                <span className={`
                  w-4 h-4 rounded-full flex items-center justify-center text-[10px]
                  ${i < step ? 'bg-[#c9a97a]/30 text-[#c9a97a]' : i === step ? 'bg-[#c9a97a] text-[#060d18]' : 'bg-white/10 text-white/30'}
                `}>
                  {i < step ? '✓' : i + 1}
                </span>
                <span className="hidden sm:block">{label}</span>
              </div>
              {i < PHASE_LABELS.length - 1 && (
                <div className={`w-4 h-px ${i < step ? 'bg-[#c9a97a]/40' : 'bg-white/10'}`} />
              )}
            </div>
          ))}
        </div>
      </div>
    </header>
  )
}
