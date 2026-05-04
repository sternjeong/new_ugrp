import { useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useStore } from '../../lib/store'
import { submitDomainSelect, submitUCP } from '../../lib/api'

const DEPT_OPTIONS = [
  { key: 'cs_sw', label: '컴퓨터 / 소프트웨어' },
  { key: 'electronics', label: '전자 / 전기' },
  { key: 'math_physics', label: '수학 / 물리 / 기초과학' },
  { key: 'bio_health', label: '생명 / 바이오' },
  { key: 'chem_mat', label: '화학 / 신소재' },
  { key: 'social_hum', label: '인문 / 사회 / 융합' },
  { key: 'none', label: '없음 / 답하고 싶지 않음' },
]

const YEAR_OPTIONS = [
  { value: 1, label: '1학년' },
  { value: 2, label: '2학년' },
  { value: 3, label: '3학년' },
  { value: 4, label: '4학년 이상' },
  { value: 5, label: '대학원' },
]

const EXP_OPTIONS = [
  { key: 'coursework', label: '수업 프로젝트 / 과제' },
  { key: 'personal_project', label: '개인 사이드 프로젝트' },
  { key: 'research_internship', label: '학부 연구 참여' },
  { key: 'external_internship', label: '외부 인턴십 / 대외 활동' },
  { key: 'startup_lead', label: '창업 / 팀 프로젝트 리드' },
]

const L1_DATA = [
  { key: 'sw_ai', label: '소프트웨어 / AI / 데이터', icon: '🤖', color: '#4F8EF7',
    l2: [
      { key: 'ml_ai', label: '머신러닝 / 딥러닝 / AI' },
      { key: 'systems', label: '시스템 / 인프라 / 보안' },
      { key: 'data', label: '데이터 분석 / 통계' },
      { key: 'sw_eng', label: '소프트웨어 공학 / HCI / UX' },
      { key: 'theory_cs', label: '이론 CS / 알고리즘' },
    ]},
  { key: 'electronics', label: '전자 / 하드웨어 / 임베디드', icon: '⚡', color: '#F7A94F',
    l2: [
      { key: 'semiconductor', label: '반도체 / 칩 설계' },
      { key: 'embedded', label: '임베디드 / 로보틱스' },
      { key: 'signal', label: '신호처리 / 통신' },
      { key: 'power', label: '전력 / 에너지 시스템' },
    ]},
  { key: 'math_physics', label: '수학 / 이론물리 / 기초과학', icon: '∞', color: '#9B59B6',
    l2: [
      { key: 'pure_math', label: '순수수학 / 위상수학' },
      { key: 'theo_physics', label: '이론물리 / 양자역학' },
      { key: 'comp_sci_math', label: '계산과학 / 수치해석' },
      { key: 'stats_prob', label: '통계학 / 확률론' },
    ]},
  { key: 'bio_health', label: '생명과학 / 바이오 / 의료', icon: '🧬', color: '#2ECC71',
    l2: [
      { key: 'mol_cell', label: '분자 / 세포생물학' },
      { key: 'sys_bio', label: '시스템 생물학' },
      { key: 'med_eng', label: '의공학 / 의료기기' },
      { key: 'neuro', label: '신경과학' },
      { key: 'comp_bio', label: '컴퓨테이셔널 바이오' },
    ]},
  { key: 'chem_materials', label: '화학 / 신소재 / 에너지', icon: '⚗️', color: '#E74C3C',
    l2: [
      { key: 'organic_chem', label: '유기 / 무기화학' },
      { key: 'materials', label: '신소재 / 나노' },
      { key: 'energy_env', label: '에너지 / 환경 소재' },
      { key: 'polymer', label: '고분자 / 바이오소재' },
    ]},
  { key: 'social_policy', label: '사회 / 정책 / 인문 융합', icon: '🌐', color: '#1ABC9C',
    l2: [
      { key: 'sci_policy', label: '과학기술정책' },
      { key: 'econ_data', label: '경제 / 데이터 경제학' },
      { key: 'edu_edtech', label: '교육 / EdTech' },
      { key: 'psych_behav', label: '심리 / 행동과학' },
      { key: 'ethics_sts', label: '윤리 / STS' },
    ]},
]

interface Props { onComplete: () => void }

export default function DomainSelector({ onComplete }: Props) {
  const { sessionId, setPhase, setSelectedL1, setSelectedL2, setDeptKey } = useStore()
  const [step, setStep] = useState<'dept' | 'l1' | 'l2' | 'ucp'>('dept')
  const [deptKey, setLocalDeptKey] = useState('none')
  const [selL1, setSelL1] = useState<string[]>([])
  const [selL2, setSelL2] = useState<string[]>([])
  const [year, setYear] = useState(2)
  const [confidentDomains, setConfidentDomains] = useState<string[]>([])
  const [expTypes, setExpTypes] = useState<string[]>([])
  const [loading, setLoading] = useState(false)

  const activeL1 = L1_DATA.filter(l => selL1.includes(l.key))
  const allL2 = activeL1.flatMap(l => l.l2)

  const toggleL1 = (key: string) => {
    if (selL1.includes(key)) {
      setSelL1(selL1.filter(k => k !== key))
      const removed = L1_DATA.find(l => l.key === key)?.l2.map(x => x.key) ?? []
      setSelL2(selL2.filter(k => !removed.includes(k)))
    } else if (selL1.length < 2) {
      setSelL1([...selL1, key])
    }
  }

  const toggleL2 = (key: string) => {
    if (selL2.includes(key)) setSelL2(selL2.filter(k => k !== key))
    else if (selL2.length < 6) setSelL2([...selL2, key])
  }

  const toggleConf = (key: string) => {
    setConfidentDomains(d => d.includes(key) ? d.filter(k => k !== key) : [...d, key])
  }

  const toggleExp = (key: string) => {
    setExpTypes(d => d.includes(key) ? d.filter(k => k !== key) : [...d, key])
  }

  const handleSubmit = async () => {
    if (!sessionId) return
    setLoading(true)
    try {
      await submitDomainSelect(sessionId, selL1, selL2, deptKey)
      await submitUCP(sessionId, year, confidentDomains, expTypes)
      setSelectedL1(selL1); setSelectedL2(selL2); setDeptKey(deptKey)
      setPhase(1)
      onComplete()
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="max-w-3xl mx-auto px-6 py-10">
      <AnimatePresence mode="wait">

        {/* STEP: dept */}
        {step === 'dept' && (
          <motion.div key="dept"
            initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}>
            <StepHeader
              badge="선택 · Q0"
              title="현재 소속 전공·학과가 있나요?"
              sub="진로 추천에는 영향을 주지 않아요. 역량 초기값 설정에만 사용됩니다."
            />
            <div className="grid grid-cols-2 gap-3 mt-8">
              {DEPT_OPTIONS.map(d => (
                <ChipCard key={d.key} label={d.label} selected={deptKey === d.key}
                  onClick={() => setLocalDeptKey(d.key)} />
              ))}
            </div>
            <NextBtn onClick={() => setStep('l1')} disabled={false} label="다음" />
          </motion.div>
        )}

        {/* STEP: L1 */}
        {step === 'l1' && (
          <motion.div key="l1"
            initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}>
            <StepHeader
              badge="필수 · 1단계"
              title="어떤 지식 분야에 끌리나요?"
              sub="학과와 무관하게 관심 가는 곳을 골라보세요. 최대 2개 선택."
            />
            <div className="grid grid-cols-2 gap-4 mt-8">
              {L1_DATA.map(l1 => (
                <DomainCard
                  key={l1.key} label={l1.label} icon={l1.icon}
                  selected={selL1.includes(l1.key)}
                  disabled={selL1.length >= 2 && !selL1.includes(l1.key)}
                  onClick={() => toggleL1(l1.key)}
                />
              ))}
            </div>
            <div className="flex gap-3 mt-8">
              <BackBtn onClick={() => setStep('dept')} />
              <NextBtn onClick={() => setStep('l2')} disabled={selL1.length === 0} label="다음 (세부 영역 선택)" />
            </div>
          </motion.div>
        )}

        {/* STEP: L2 */}
        {step === 'l2' && (
          <motion.div key="l2"
            initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}>
            <StepHeader
              badge="필수 · 2단계"
              title="세부 영역을 골라보세요"
              sub={`선택한 분야 안에서 관심 가는 영역을 고르세요. 최대 6개.`}
            />
            {activeL1.map(l1 => (
              <div key={l1.key} className="mt-6">
                <div className="flex items-center gap-2 mb-3">
                  <span className="text-lg">{l1.icon}</span>
                  <span className="text-sm font-medium" style={{ color: l1.color }}>{l1.label}</span>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  {l1.l2.map(l2 => (
                    <ChipCard key={l2.key} label={l2.label}
                      selected={selL2.includes(l2.key)}
                      disabled={selL2.length >= 6 && !selL2.includes(l2.key)}
                      onClick={() => toggleL2(l2.key)} />
                  ))}
                </div>
              </div>
            ))}
            <div className="flex gap-3 mt-8">
              <BackBtn onClick={() => setStep('l1')} />
              <NextBtn onClick={() => setStep('ucp')} disabled={selL2.length === 0} label="다음 (역량 정보)" />
            </div>
          </motion.div>
        )}

        {/* STEP: UCP */}
        {step === 'ucp' && (
          <motion.div key="ucp"
            initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}>
            <StepHeader
              badge="선택 · 역량 프로파일"
              title="현재 역량을 알려주세요"
              sub="더 현실적인 진로 경로를 추천하는 데 사용됩니다."
            />

            <div className="mt-8">
              <p className="text-sm text-white/60 mb-3">현재 학년</p>
              <div className="flex gap-2 flex-wrap">
                {YEAR_OPTIONS.map(y => (
                  <ChipCard key={y.value} label={y.label} selected={year === y.value}
                    onClick={() => setYear(y.value)} small />
                ))}
              </div>
            </div>

            <div className="mt-7">
              <p className="text-sm text-white/60 mb-3">자신 있는 분야 (복수 선택 가능)</p>
              <div className="grid grid-cols-2 gap-2">
                {allL2.map(l2 => (
                  <ChipCard key={l2.key} label={l2.label}
                    selected={confidentDomains.includes(l2.key)}
                    onClick={() => toggleConf(l2.key)} />
                ))}
              </div>
            </div>

            <div className="mt-7">
              <p className="text-sm text-white/60 mb-3">해본 경험 (복수 선택)</p>
              <div className="grid grid-cols-2 gap-2">
                {EXP_OPTIONS.map(e => (
                  <ChipCard key={e.key} label={e.label}
                    selected={expTypes.includes(e.key)}
                    onClick={() => toggleExp(e.key)} />
                ))}
              </div>
            </div>

            <div className="flex gap-3 mt-8">
              <BackBtn onClick={() => setStep('l2')} />
              <NextBtn onClick={handleSubmit} disabled={loading}
                label={loading ? '처리 중...' : '인터뷰 시작하기 →'} primary />
            </div>
          </motion.div>
        )}

      </AnimatePresence>
    </div>
  )
}

// ── Sub-components ────────────────────────────────────────────────────────────

function StepHeader({ badge, title, sub }: { badge: string; title: string; sub: string }) {
  return (
    <div>
      <span className="text-xs font-semibold tracking-widest text-[#c9a97a]/70 uppercase">{badge}</span>
      <h2 className="text-2xl font-semibold text-white mt-2 leading-snug">{title}</h2>
      <p className="text-white/50 text-sm mt-2">{sub}</p>
    </div>
  )
}

function DomainCard({ label, icon, selected, disabled, onClick }:
  { label: string; icon: string; selected: boolean; disabled?: boolean; onClick: () => void }) {
  return (
    <motion.button whileTap={{ scale: 0.97 }}
      onClick={onClick} disabled={disabled}
      className={`
        relative p-4 rounded-2xl border text-left transition-all duration-200
        ${selected
          ? 'border-[#c9a97a]/50 bg-[#c9a97a]/10 shadow-[0_0_24px_rgba(201,169,122,0.12)]'
          : disabled
            ? 'border-white/5 bg-white/2 opacity-30 cursor-not-allowed'
            : 'border-white/8 bg-white/3 hover:border-white/20 hover:bg-white/5 cursor-pointer'}
      `}>
      <span className="text-2xl block mb-2">{icon}</span>
      <span className={`text-sm font-medium ${selected ? 'text-[#c9a97a]' : 'text-white/70'}`}>{label}</span>
      {selected && (
        <span className="absolute top-3 right-3 w-5 h-5 rounded-full bg-[#c9a97a] flex items-center justify-center text-[10px] text-[#060d18] font-bold">✓</span>
      )}
    </motion.button>
  )
}

function ChipCard({ label, selected, disabled, onClick, small }:
  { label: string; selected: boolean; disabled?: boolean; onClick: () => void; small?: boolean }) {
  return (
    <motion.button whileTap={{ scale: 0.97 }}
      onClick={onClick} disabled={disabled}
      className={`
        px-4 py-2.5 rounded-xl border text-sm text-left transition-all duration-200
        ${selected
          ? 'border-[#c9a97a]/50 bg-[#c9a97a]/10 text-[#c9a97a]'
          : disabled
            ? 'border-white/5 bg-white/2 text-white/20 cursor-not-allowed'
            : 'border-white/8 bg-white/3 text-white/60 hover:border-white/20 hover:text-white/80 cursor-pointer'}
        ${small ? 'text-xs py-1.5' : ''}
      `}>
      {label}
    </motion.button>
  )
}

function NextBtn({ onClick, disabled, label, primary }:
  { onClick: () => void; disabled: boolean; label: string; primary?: boolean }) {
  return (
    <motion.button whileTap={{ scale: 0.97 }}
      onClick={onClick} disabled={disabled}
      className={`
        flex-1 py-3 px-6 rounded-xl text-sm font-semibold transition-all duration-200
        ${disabled
          ? 'bg-white/5 text-white/20 cursor-not-allowed'
          : primary
            ? 'bg-[#c9a97a] text-[#060d18] hover:bg-[#d4b896] shadow-[0_0_24px_rgba(201,169,122,0.25)]'
            : 'bg-white/8 text-white/80 hover:bg-white/12 border border-white/10'}
      `}>
      {label}
    </motion.button>
  )
}

function BackBtn({ onClick }: { onClick: () => void }) {
  return (
    <button onClick={onClick}
      className="px-4 py-3 rounded-xl text-sm text-white/40 hover:text-white/70 transition-colors">
      ← 이전
    </button>
  )
}
