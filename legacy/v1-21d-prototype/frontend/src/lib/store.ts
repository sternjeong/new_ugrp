import { create } from 'zustand'
import type { FDV, CareerMatch, ResourceMatch } from './api'

type Phase = -1 | 0 | 1 | 2 | 4  // -1 = landing

interface AppState {
  sessionId: string | null
  phase: Phase
  selectedL1: string[]
  selectedL2: string[]
  deptKey: string
  currentQuestionIdx: number
  fdv: FDV | null
  careerMatches: CareerMatch[]
  resourceMatches: ResourceMatch[]
  ikigai: { passion: number; profession: number; mission: number; vocation: number } | null
  reportText: string
  domainLabels: string[]

  setSession: (id: string) => void
  setPhase: (p: Phase) => void
  setSelectedL1: (l1: string[]) => void
  setSelectedL2: (l2: string[]) => void
  setDeptKey: (k: string) => void
  nextQuestion: () => void
  setFDV: (fdv: FDV) => void
  setReport: (data: {
    career_matches: CareerMatch[]
    resource_matches: ResourceMatch[]
    ikigai: AppState['ikigai']
    report_text: string
    domain_labels: string[]
  }) => void
  reset: () => void
}

const initialState = {
  sessionId: null,
  phase: -1 as Phase,
  selectedL1: [],
  selectedL2: [],
  deptKey: 'none',
  currentQuestionIdx: 0,
  fdv: null,
  careerMatches: [],
  resourceMatches: [],
  ikigai: null,
  reportText: '',
  domainLabels: [],
}

export const useStore = create<AppState>((set) => ({
  ...initialState,
  setSession: (id) => set({ sessionId: id }),
  setPhase: (p) => set({ phase: p }),
  setSelectedL1: (l1) => set({ selectedL1: l1 }),
  setSelectedL2: (l2) => set({ selectedL2: l2 }),
  setDeptKey: (k) => set({ deptKey: k }),
  nextQuestion: () => set((s) => ({ currentQuestionIdx: s.currentQuestionIdx + 1 })),
  setFDV: (fdv) => set({ fdv }),
  setReport: (data) => set({
    careerMatches: data.career_matches,
    resourceMatches: data.resource_matches,
    ikigai: data.ikigai,
    reportText: data.report_text,
    domainLabels: data.domain_labels,
  }),
  reset: () => set(initialState),
}))
