import axios from 'axios'

const api = axios.create({ baseURL: '/api' })

export type FDV = {
  maslow: { self_actualization: number; esteem: number; belonging: number; safety: number }
  riasec: { R: number; I: number; A: number; S: number; E: number; C: number }
  sdt: { autonomy: number; competence: number; relatedness: number }
  career_anchors: {
    technical: number; managerial: number; autonomy: number; security: number
    entrepreneurial: number; social: number; challenge: number; lifestyle: number
  }
  happiness_anchors: string[]
}

export type CareerMatch = {
  id: string; name: string; description: string; market_note: string
  score: number; score_pct: number
  breakdown: { maslow: number; riasec: number; sdt: number; career_anchors: number }
}

export type ResourceMatch = {
  id: string; type: string; name: string; description: string
  l2_domains: string[]; score: number; score_pct: number
}

export type ReportResponse = {
  session_id: string; fdv: FDV
  career_matches: CareerMatch[]
  resource_matches: ResourceMatch[]
  ikigai: { passion: number; profession: number; mission: number; vocation: number }
  report_text: string
  domain_labels: string[]
}

export type Question = {
  id: string; slot: string; text: string; subtext: string; multi: boolean
  options: { key: string; text: string }[]
}

export type ExperienceActivity = {
  category: string
  name: string
  satisfaction: number  // 1~10
}

// ── API calls ────────────────────────────────────────────────────────────────

export const startSession = () =>
  api.post<{ session_id: string; phase: number }>('/interview/start').then(r => r.data)

export const getDomains = () =>
  api.get<{ domains: Record<string, unknown> }>('/domains').then(r => r.data)

export const getCoursesByDepartment = () =>
  api.get<{ courses_by_department: Record<string, { id: string; name: string }[]> }>('/interview/courses').then(r => r.data)

export const submitDomainSelect = (session_id: string, l1_keys: string[], l2_keys: string[], dept_key = 'none') =>
  api.post('/interview/domain-select', { session_id, l1_keys, l2_keys, dept_key }).then(r => r.data)

export const submitUCP = (
  session_id: string,
  year: number,
  dept_key: string,
  completed_courses: string[],
  activities: ExperienceActivity[],
) =>
  api.post('/interview/ucp', { session_id, year, dept_key, completed_courses, activities }).then(r => r.data)

export const getQuestions = () =>
  api.get<{ questions: Question[] }>('/interview/questions').then(r => r.data)

export const getHappinessQuestion = (session_id: string) =>
  api.get<Question & { dominant_dim: string }>(`/interview/happiness-question/${session_id}`).then(r => r.data)

export const submitAnswer = (session_id: string, question_id: string, option_keys: string[]) =>
  api.post('/interview/answer', { session_id, question_id, option_keys }).then(r => r.data)

export const getFDV = (session_id: string) =>
  api.get<{ fdv: FDV; phase: number }>(`/interview/fdv/${session_id}`).then(r => r.data)

export const generateReport = (session_id: string, use_llm = true) =>
  api.post<ReportResponse>('/report/generate', { session_id, use_llm }).then(r => r.data)
