import { useState, useEffect } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { useStore } from '../../lib/store'
import { submitDomainSelect, submitUCP, getCoursesByDomain } from '../../lib/api'
import type { ExperienceActivity } from '../../lib/api'

// ── 정적 데이터 ───────────────────────────────────────────────────────────────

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
  { value: 1, label: '1학년' }, { value: 2, label: '2학년' },
  { value: 3, label: '3학년' }, { value: 4, label: '4학년 이상' },
  { value: 5, label: '대학원' },
]

// L2 도메인 → 한글 학과 레이블 매핑 (과목 화면에서 사용)
const L2_TO_DEPT: Record<string, string> = {
  ml_ai: 'AI / 머신러닝',   systems: '시스템 / 보안',   data: '데이터 / 통계',
  sw_eng: 'SW 공학 / HCI',  theory_cs: 'CS 이론 / 수학',
  semiconductor: '반도체',   embedded: '임베디드 / 로보틱스', signal: '신호처리 / 통신',
  power: '전력 / 에너지',
  pure_math: '순수수학',     theo_physics: '이론물리',   comp_sci_math: '계산과학',
  stats_prob: '통계 / 확률',
  mol_cell: '분자 / 세포생물', sys_bio: '시스템 생물',   med_eng: '의공학',
  neuro: '신경과학',          comp_bio: '컴퓨테이셔널 바이오',
  organic_chem: '유기 / 무기화학', materials: '신소재 / 나노', energy_env: '에너지 소재',
  polymer: '고분자',
  sci_policy: '과학기술정책', econ_data: '경제 / 데이터경제', edu_edtech: '교육 / EdTech',
  psych_behav: '심리 / 행동과학', ethics_sts: '윤리 / STS',
}

// 학과 그룹: 과목 화면에서 버튼 순서 정의
const COURSE_DEPT_GROUPS = [
  { key: 'cs', label: 'CS / AI / 데이터', icon: '🤖', l2s: ['ml_ai','systems','data','sw_eng','theory_cs'] },
  { key: 'ee', label: '전자 / 하드웨어',  icon: '⚡', l2s: ['semiconductor','embedded','signal','power'] },
  { key: 'math', label: '수학 / 물리',    icon: '∞',  l2s: ['pure_math','theo_physics','comp_sci_math','stats_prob'] },
  { key: 'bio', label: '생명 / 바이오',   icon: '🧬', l2s: ['mol_cell','sys_bio','med_eng','neuro','comp_bio'] },
  { key: 'chem', label: '화학 / 소재',    icon: '⚗️', l2s: ['organic_chem','materials','energy_env','polymer'] },
  { key: 'social', label: '인문 / 사회',  icon: '🌐', l2s: ['sci_policy','econ_data','edu_edtech','psych_behav','ethics_sts'] },
]

const L1_DATA = [
  { key: 'sw_ai', label: '소프트웨어 / AI / 데이터', icon: '🤖', color: '#4F8EF7',
    l2: [ {key:'ml_ai',label:'머신러닝 / 딥러닝 / AI'},{key:'systems',label:'시스템 / 인프라 / 보안'},
          {key:'data',label:'데이터 분석 / 통계'},{key:'sw_eng',label:'소프트웨어 공학 / HCI / UX'},
          {key:'theory_cs',label:'이론 CS / 알고리즘'} ] },
  { key: 'electronics', label: '전자 / 하드웨어 / 임베디드', icon: '⚡', color: '#F7A94F',
    l2: [ {key:'semiconductor',label:'반도체 / 칩 설계'},{key:'embedded',label:'임베디드 / 로보틱스'},
          {key:'signal',label:'신호처리 / 통신'},{key:'power',label:'전력 / 에너지 시스템'} ] },
  { key: 'math_physics', label: '수학 / 이론물리 / 기초과학', icon: '∞', color: '#9B59B6',
    l2: [ {key:'pure_math',label:'순수수학 / 위상수학'},{key:'theo_physics',label:'이론물리 / 양자역학'},
          {key:'comp_sci_math',label:'계산과학 / 수치해석'},{key:'stats_prob',label:'통계학 / 확률론'} ] },
  { key: 'bio_health', label: '생명과학 / 바이오 / 의료', icon: '🧬', color: '#2ECC71',
    l2: [ {key:'mol_cell',label:'분자 / 세포생물학'},{key:'sys_bio',label:'시스템 생물학'},
          {key:'med_eng',label:'의공학 / 의료기기'},{key:'neuro',label:'신경과학'},
          {key:'comp_bio',label:'컴퓨테이셔널 바이오'} ] },
  { key: 'chem_materials', label: '화학 / 신소재 / 에너지', icon: '⚗️', color: '#E74C3C',
    l2: [ {key:'organic_chem',label:'유기 / 무기화학'},{key:'materials',label:'신소재 / 나노'},
          {key:'energy_env',label:'에너지 / 환경 소재'},{key:'polymer',label:'고분자 / 바이오소재'} ] },
  { key: 'social_policy', label: '사회 / 정책 / 인문 융합', icon: '🌐', color: '#1ABC9C',
    l2: [ {key:'sci_policy',label:'과학기술정책'},{key:'econ_data',label:'경제 / 데이터 경제학'},
          {key:'edu_edtech',label:'교육 / EdTech'},{key:'psych_behav',label:'심리 / 행동과학'},
          {key:'ethics_sts',label:'윤리 / STS'} ] },
]

const EXP_CATEGORIES = [
  { key: 'coursework',          label: '수업 프로젝트 / 과제',    icon: '📚' },
  { key: 'personal_project',    label: '개인 사이드 프로젝트',    icon: '💡' },
  { key: 'research_internship', label: '학부 연구 / 연구실 참여', icon: '🔬' },
  { key: 'external_internship', label: '외부 인턴십 / 대외 활동', icon: '🏢' },
  { key: 'startup_lead',        label: '창업 / 팀 프로젝트 리드', icon: '🚀' },
]

// ── 타입 ──────────────────────────────────────────────────────────────────────

type Step = 'profile' | 'courses' | 'l1' | 'l2' | 'experiences'
type ActivityEntry = { id: number; name: string; satisfaction: number }

interface Props { onComplete: () => void }

// ── 메인 컴포넌트 ─────────────────────────────────────────────────────────────

export default function DomainSelector({ onComplete }: Props) {
  const { sessionId, setPhase, setSelectedL1, setSelectedL2, setDeptKey } = useStore()

  const [step, setStep] = useState<Step>('profile')

  // profile step
  const [deptKey, setLocalDeptKey] = useState('none')
  const [year, setYear] = useState(2)

  // courses step
  const [coursesByDomain, setCoursesByDomain] = useState<Record<string, { id: string; name: string }[]>>({})
  const [openDeptGroup, setOpenDeptGroup] = useState<string | null>(null)
  const [selectedCourses, setSelectedCourses] = useState<string[]>([])
  const [courseSearch, setCourseSearch] = useState('')

  // l1/l2 step
  const [selL1, setSelL1] = useState<string[]>([])
  const [selL2, setSelL2] = useState<string[]>([])

  // experiences step
  const [activityMap, setActivityMap] = useState<Record<string, ActivityEntry[]>>(
    Object.fromEntries(EXP_CATEGORIES.map(c => [c.key, []]))
  )
  const [nextId, setNextId] = useState(0)

  const [loading, setLoading] = useState(false)

  // 과목 데이터 fetch
  useEffect(() => {
    getCoursesByDomain().then(d => setCoursesByDomain(d.courses_by_domain)).catch(() => {})
  }, [])

  // ── courses step helpers ────────────────────────────────────────────────────

  const toggleCourse = (id: string) => {
    setSelectedCourses(prev =>
      prev.includes(id) ? prev.filter(c => c !== id) : [...prev, id]
    )
  }

  const getGroupCourses = (group: typeof COURSE_DEPT_GROUPS[0]) => {
    const all: { id: string; name: string; l2: string }[] = []
    for (const l2 of group.l2s) {
      for (const c of (coursesByDomain[l2] ?? [])) {
        if (!courseSearch || c.name.toLowerCase().includes(courseSearch.toLowerCase())) {
          all.push({ ...c, l2 })
        }
      }
    }
    return all
  }

  // ── l1/l2 helpers ──────────────────────────────────────────────────────────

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

  // ── experiences step helpers ───────────────────────────────────────────────

  const addActivity = (catKey: string) => {
    setActivityMap(prev => ({
      ...prev,
      [catKey]: [...prev[catKey], { id: nextId, name: '', satisfaction: 5 }],
    }))
    setNextId(n => n + 1)
  }

  const removeActivity = (catKey: string, id: number) => {
    setActivityMap(prev => ({
      ...prev,
      [catKey]: prev[catKey].filter(a => a.id !== id),
    }))
  }

  const updateActivity = (catKey: string, id: number, patch: Partial<ActivityEntry>) => {
    setActivityMap(prev => ({
      ...prev,
      [catKey]: prev[catKey].map(a => a.id === id ? { ...a, ...patch } : a),
    }))
  }

  const allActivities: ExperienceActivity[] = Object.entries(activityMap).flatMap(([cat, entries]) =>
    entries.filter(e => e.name.trim()).map(e => ({ category: cat, name: e.name.trim(), satisfaction: e.satisfaction }))
  )

  // ── submit ─────────────────────────────────────────────────────────────────

  const handleSubmit = async () => {
    if (!sessionId) return
    setLoading(true)
    try {
      await submitDomainSelect(sessionId, selL1, selL2, deptKey)
      await submitUCP(sessionId, year, deptKey, selectedCourses, allActivities)
      setSelectedL1(selL1); setSelectedL2(selL2); setDeptKey(deptKey)
      setPhase(1)
      onComplete()
    } finally {
      setLoading(false)
    }
  }

  // ── render ─────────────────────────────────────────────────────────────────

  return (
    <div className="max-w-3xl mx-auto px-6 py-10">
      <AnimatePresence mode="wait">

        {/* ── STEP: profile ── */}
        {step === 'profile' && (
          <motion.div key="profile"
            initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}>
            <StepHeader
              badge="Step 1 · 기본 정보"
              title="간단한 정보를 알려주세요"
              sub="더 정확한 진로 분석을 위해 사용됩니다."
            />

            <div className="mt-8">
              <p className="text-sm text-white/60 mb-3">현재 소속 전공 / 학과</p>
              <div className="grid grid-cols-2 gap-2">
                {DEPT_OPTIONS.map(d => (
                  <ChipCard key={d.key} label={d.label} selected={deptKey === d.key}
                    onClick={() => setLocalDeptKey(d.key)} />
                ))}
              </div>
            </div>

            <div className="mt-7">
              <p className="text-sm text-white/60 mb-3">현재 학년</p>
              <div className="flex gap-2 flex-wrap">
                {YEAR_OPTIONS.map(y => (
                  <ChipCard key={y.value} label={y.label} selected={year === y.value}
                    onClick={() => setYear(y.value)} small />
                ))}
              </div>
            </div>

            <NextBtn onClick={() => setStep('courses')} disabled={false} label="다음 → 수강 과목 입력" />
          </motion.div>
        )}

        {/* ── STEP: courses ── */}
        {step === 'courses' && (
          <motion.div key="courses"
            initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}>
            <StepHeader
              badge="Step 2 · 수강 과목"
              title="지금까지 들은 과목을 골라주세요"
              sub="없어도 괜찮아요. 선택할수록 추천이 더 정확해집니다."
            />

            {/* 검색 */}
            <input
              type="text"
              placeholder="과목명 검색..."
              value={courseSearch}
              onChange={e => setCourseSearch(e.target.value)}
              className="mt-6 w-full px-4 py-2.5 rounded-xl bg-white/5 border border-white/10 text-sm text-white placeholder-white/30 focus:outline-none focus:border-[#c9a97a]/40"
            />

            {/* 선택된 개수 */}
            {selectedCourses.length > 0 && (
              <p className="mt-2 text-xs text-[#c9a97a]/70">{selectedCourses.length}개 선택됨</p>
            )}

            {/* 학과 토글 그룹 */}
            <div className="mt-4 space-y-2">
              {COURSE_DEPT_GROUPS.map(group => {
                const courses = getGroupCourses(group)
                const isOpen = openDeptGroup === group.key
                const selectedInGroup = courses.filter(c => selectedCourses.includes(c.id)).length
                return (
                  <div key={group.key} className="rounded-2xl border border-white/8 overflow-hidden">
                    {/* 학과 버튼 */}
                    <button
                      onClick={() => setOpenDeptGroup(isOpen ? null : group.key)}
                      className="w-full flex items-center justify-between px-5 py-3.5 bg-white/3 hover:bg-white/5 transition-colors">
                      <div className="flex items-center gap-3">
                        <span className="text-lg">{group.icon}</span>
                        <span className="text-sm font-medium text-white/80">{group.label}</span>
                        {selectedInGroup > 0 && (
                          <span className="text-xs px-2 py-0.5 rounded-full bg-[#c9a97a]/20 text-[#c9a97a]">
                            {selectedInGroup}개 선택
                          </span>
                        )}
                      </div>
                      <span className="text-white/30 text-sm">{isOpen ? '▲' : '▼'}</span>
                    </button>

                    {/* 과목 목록 (토글) */}
                    <AnimatePresence>
                      {isOpen && (
                        <motion.div
                          initial={{ height: 0, opacity: 0 }}
                          animate={{ height: 'auto', opacity: 1 }}
                          exit={{ height: 0, opacity: 0 }}
                          transition={{ duration: 0.2 }}
                          className="overflow-hidden">
                          <div className="px-4 py-3 grid grid-cols-1 gap-1 max-h-64 overflow-y-auto">
                            {courses.length === 0 && (
                              <p className="text-xs text-white/30 py-2">검색 결과가 없습니다.</p>
                            )}
                            {courses.map(c => (
                              <button key={c.id}
                                onClick={() => toggleCourse(c.id)}
                                className={`text-left text-sm px-3 py-2 rounded-lg transition-all
                                  ${selectedCourses.includes(c.id)
                                    ? 'bg-[#c9a97a]/15 text-[#c9a97a] border border-[#c9a97a]/30'
                                    : 'text-white/60 hover:bg-white/5 hover:text-white/80'}`}>
                                {selectedCourses.includes(c.id) && <span className="mr-1.5">✓</span>}
                                {c.name}
                                <span className="ml-1.5 text-xs text-white/25">{L2_TO_DEPT[c.l2]}</span>
                              </button>
                            ))}
                          </div>
                        </motion.div>
                      )}
                    </AnimatePresence>
                  </div>
                )
              })}
            </div>

            <div className="flex gap-3 mt-8">
              <BackBtn onClick={() => setStep('profile')} />
              <NextBtn onClick={() => setStep('l1')} disabled={false} label="다음 → 관심 분야 선택" />
            </div>
          </motion.div>
        )}

        {/* ── STEP: l1 ── */}
        {step === 'l1' && (
          <motion.div key="l1"
            initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}>
            <StepHeader
              badge="Step 3 · 관심 분야"
              title="어떤 지식 분야에 끌리나요?"
              sub="학과와 무관하게 관심 가는 곳을 골라보세요. 최대 2개."
            />
            <div className="grid grid-cols-2 gap-4 mt-8">
              {L1_DATA.map(l1 => (
                <DomainCard key={l1.key} label={l1.label} icon={l1.icon}
                  selected={selL1.includes(l1.key)}
                  disabled={selL1.length >= 2 && !selL1.includes(l1.key)}
                  onClick={() => toggleL1(l1.key)} />
              ))}
            </div>
            <div className="flex gap-3 mt-8">
              <BackBtn onClick={() => setStep('courses')} />
              <NextBtn onClick={() => setStep('l2')} disabled={selL1.length === 0} label="다음 → 세부 영역" />
            </div>
          </motion.div>
        )}

        {/* ── STEP: l2 ── */}
        {step === 'l2' && (
          <motion.div key="l2"
            initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}>
            <StepHeader
              badge="Step 4 · 세부 영역"
              title="세부 영역을 골라보세요"
              sub="선택한 분야 안에서 관심 가는 영역을 고르세요. 최대 6개."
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
              <NextBtn onClick={() => setStep('experiences')} disabled={selL2.length === 0} label="다음 → 경험 입력" />
            </div>
          </motion.div>
        )}

        {/* ── STEP: experiences ── */}
        {step === 'experiences' && (
          <motion.div key="experiences"
            initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -20 }}>
            <StepHeader
              badge="Step 5 · 경험 프로파일"
              title="지금까지 해본 경험을 구체적으로 적어주세요"
              sub="각 활동 오른쪽 슬라이더로 '이 경험이 얼마나 좋았는지' 표현해주세요."
            />

            <div className="mt-6 space-y-6">
              {EXP_CATEGORIES.map(cat => (
                <div key={cat.key} className="p-4 rounded-2xl border border-white/8 bg-white/2">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <span className="text-lg">{cat.icon}</span>
                      <span className="text-sm font-medium text-white/80">{cat.label}</span>
                    </div>
                    {activityMap[cat.key].length < 4 && (
                      <button onClick={() => addActivity(cat.key)}
                        className="text-xs text-[#c9a97a]/70 hover:text-[#c9a97a] border border-[#c9a97a]/20 hover:border-[#c9a97a]/40 px-2.5 py-1 rounded-lg transition-all">
                        + 활동 추가
                      </button>
                    )}
                  </div>

                  {activityMap[cat.key].length === 0 && (
                    <p className="text-xs text-white/25 py-1">해당 경험이 없거나 아직 없으면 비워두세요.</p>
                  )}

                  <div className="space-y-3">
                    {activityMap[cat.key].map(entry => (
                      <div key={entry.id} className="flex items-center gap-3">
                        {/* 활동명 입력 */}
                        <input
                          type="text"
                          maxLength={60}
                          placeholder="활동 이름 (예: 졸업 논문 프로젝트)"
                          value={entry.name}
                          onChange={e => updateActivity(cat.key, entry.id, { name: e.target.value })}
                          className="flex-1 px-3 py-2 rounded-lg bg-white/5 border border-white/10 text-sm text-white placeholder-white/25 focus:outline-none focus:border-[#c9a97a]/40"
                        />

                        {/* 만족도 슬라이더 */}
                        <div className="flex flex-col items-center gap-0.5 min-w-[80px]">
                          <span className="text-[10px] text-white/30">만족도</span>
                          <input
                            type="range" min={1} max={10} step={1}
                            value={entry.satisfaction}
                            onChange={e => updateActivity(cat.key, entry.id, { satisfaction: Number(e.target.value) })}
                            className="w-full accent-[#c9a97a] cursor-pointer"
                          />
                          <div className="flex justify-between w-full">
                            <span className="text-[9px] text-white/25">낮음</span>
                            <span className="text-[10px] text-[#c9a97a] font-semibold">{entry.satisfaction}</span>
                            <span className="text-[9px] text-white/25">높음</span>
                          </div>
                        </div>

                        {/* 삭제 */}
                        <button onClick={() => removeActivity(cat.key, entry.id)}
                          className="text-white/20 hover:text-red-400/60 transition-colors text-lg leading-none">
                          ×
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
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
    <motion.button whileTap={{ scale: 0.97 }} onClick={onClick} disabled={disabled}
      className={`relative p-4 rounded-2xl border text-left transition-all duration-200
        ${selected
          ? 'border-[#c9a97a]/50 bg-[#c9a97a]/10 shadow-[0_0_24px_rgba(201,169,122,0.12)]'
          : disabled
            ? 'border-white/5 bg-white/2 opacity-30 cursor-not-allowed'
            : 'border-white/8 bg-white/3 hover:border-white/20 hover:bg-white/5 cursor-pointer'}`}>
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
    <motion.button whileTap={{ scale: 0.97 }} onClick={onClick} disabled={disabled}
      className={`px-4 py-2.5 rounded-xl border text-sm text-left transition-all duration-200
        ${selected
          ? 'border-[#c9a97a]/50 bg-[#c9a97a]/10 text-[#c9a97a]'
          : disabled
            ? 'border-white/5 bg-white/2 text-white/20 cursor-not-allowed'
            : 'border-white/8 bg-white/3 text-white/60 hover:border-white/20 hover:text-white/80 cursor-pointer'}
        ${small ? 'text-xs py-1.5' : ''}`}>
      {label}
    </motion.button>
  )
}

function NextBtn({ onClick, disabled, label, primary }:
  { onClick: () => void; disabled: boolean; label: string; primary?: boolean }) {
  return (
    <motion.button whileTap={{ scale: 0.97 }} onClick={onClick} disabled={disabled}
      className={`flex-1 py-3 px-6 rounded-xl text-sm font-semibold transition-all duration-200
        ${disabled
          ? 'bg-white/5 text-white/20 cursor-not-allowed'
          : primary
            ? 'bg-[#c9a97a] text-[#060d18] hover:bg-[#d4b896] shadow-[0_0_24px_rgba(201,169,122,0.25)]'
            : 'bg-white/8 text-white/80 hover:bg-white/12 border border-white/10'}`}>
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
