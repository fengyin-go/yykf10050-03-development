/** 版本对照复核（版本对照视图 + 差异定位单 + 分段复核）接口封装。 */
import { fetchJson, request } from './client'

export type RiskLevel = '高风险' | '中风险' | '低风险' | string

export interface VrBasis {
  kind: string
  title: string
  detail: string
}

export interface OldSentence {
  old_id: string
  version_id: string
  version_label: string
  channel: string
  container: string
  title: string
  text: string
  risk_level: RiskLevel
  risk_score?: number
  basis: VrBasis[]
}

export interface MovedFrom {
  version_id?: string
  version_label?: string
  old_id?: string
  channel?: string
  container?: string
  text?: string
}

export interface VrSegment {
  segment_id: string
  version_id: string
  version_label: string
  channel: '正文' | '附件' | string
  container: string
  title: string
  text: string
  derived_from: string
  lineage: string
  lineage_note?: string
  risk_level: RiskLevel
  risk_score?: number
  basis: VrBasis[]
  moved_from: MovedFrom | null
  arrived: boolean
  arrived_at?: string | null
  same_level_as?: string[]
  review_state: string
  assignee?: string | null
  assigned_at?: string | null
  restore_history?: unknown[]
}

export interface SignatureRequest {
  request_id: string
  status: string
  channel: string
  created_at: string
  note?: string
  signed_at?: string
}

export interface SheetCheckIssue {
  code: string
  message: string
  added_segment_ids?: string
  frozen_map_revision?: string
  current_map_revision?: string
  [key: string]: string | undefined
}

export interface SheetHistoryItem {
  at: string
  action: string
  detail: string
}

export interface VrSheet {
  sheet_id: string
  compare_id?: number | null
  compare_no?: string
  contract_id: string
  title: string
  source_version: string
  target_version: string
  status: string
  target_segment_id: string
  target_channel: string
  target_snapshot: {
    segment_id: string
    version_label: string
    channel: string
    container: string
    title: string
    text: string
    risk_level: RiskLevel
  }
  opinion: string
  conclusion: string
  frozen_map_revision: number
  frozen_links: string[]
  signature_request: SignatureRequest | null
  checks: Array<{ at: string; passed: boolean; issues: SheetCheckIssue[]; stage?: string }>
  reopen_count: number
  review_id: string
  created_at: string
  updated_at?: string
  signed_at?: string
  history: SheetHistoryItem[]
}

export interface ReviewSnapshot {
  frozen_at: string
  version_id: string
  version_label: string
  channel: string
  segment_id: string
  container: string
  title: string
  text: string
  risk_level: RiskLevel
  risk_score?: number
  derived_from: string
  old_sentence?: OldSentence | null
  basis: VrBasis[]
  opinion: string
  conclusion: string
  sheet_id: string
}

export interface VrReview {
  review_id: string
  sheet_id: string
  compare_no?: string
  contract_id?: string
  status: string
  segment_id: string
  channel: string
  version_label: string
  opinion: string
  conclusion: string
  assignee: string
  snapshot: ReviewSnapshot | null
  created_at: string
  confirmed_at?: string | null
  risk_level?: RiskLevel
}

export interface VrVersion {
  version_id: string
  label: string
  code: string
  status: string
  created_at: string
  summary: string
}

export interface VrEvent {
  at: string
  kind: string
  title: string
  detail: string
}

export interface MappingGroup {
  old_sentence: OldSentence
  links: VrSegment[]
  body_links: VrSegment[]
  attachment_links: VrSegment[]
  levels: RiskLevel[]
  link_count: number
  correspondence_basis: string
}

export interface VrState {
  contract: {
    contract_id: string
    name: string
    party_a: string
    party_b: string
    reviewer: string
  }
  map_revision: number
  fingerprint: string
  versions: VrVersion[]
  old_sentences: OldSentence[]
  segments: VrSegment[]
  sheets: VrSheet[]
  reviews: VrReview[]
  events: VrEvent[]
  groups: MappingGroup[]
  checks: Record<string, SheetCheckIssue[]>
}

export interface LookbackResult {
  review_id: string
  sheet_id: string
  status: string
  opinion: string
  conclusion: string
  confirmed_at?: string | null
  snapshot: ReviewSnapshot | null
  immutable: boolean
}

export interface ActionEnvelope {
  ok: boolean
  message: string
  reason_code?: string
  sheet?: VrSheet
  review?: LookbackResult
  lookback?: LookbackResult
  segment?: VrSegment
  issues?: SheetCheckIssue[]
  passed?: boolean
  map_revision?: number
  affected_sheets?: Array<{
    sheet_id: string
    status: string
    check_passed: boolean
    reason_code?: string | null
    reason?: string | null
  }>
  untouched_segments?: Array<{ segment_id: string; title: string; channel: string; review_state: string }>
  original_text?: string
  original?: MovedFrom
  versions?: VrVersion[]
  [key: string]: unknown
}

const BASE = '/api/version-review'

export function fetchVrState(): Promise<VrState> {
  return fetchJson<VrState>(`${BASE}/state`)
}

export function fetchLookback(reviewId: string): Promise<{ ok: boolean; lookback: LookbackResult }> {
  return fetchJson<{ ok: boolean; lookback: LookbackResult }>(
    `${BASE}/reviews/${encodeURIComponent(reviewId)}/lookback`,
  )
}

async function postAction<T extends ActionEnvelope>(path: string, body: Record<string, unknown> = {}): Promise<T> {
  const response = await request(`${BASE}${path}`, {
    method: 'POST',
    body: JSON.stringify(body),
  })
  return (await response.json()) as T
}

export const saveSheetOpinion = (sheetId: string, opinion: string) =>
  postAction(`/sheets/${encodeURIComponent(sheetId)}/opinion`, { opinion })

export const submitSheetSignature = (sheetId: string) =>
  postAction(`/sheets/${encodeURIComponent(sheetId)}/submit`)

export const checkSheet = (sheetId: string) =>
  postAction(`/sheets/${encodeURIComponent(sheetId)}/check`)

export const signSheet = (sheetId: string, body: { opinion?: string; conclusion?: string } = {}) =>
  postAction(`/sheets/${encodeURIComponent(sheetId)}/sign`, body)

export const reopenSheet = (sheetId: string, body: { opinion?: string; target_segment_id?: string } = {}) =>
  postAction(`/sheets/${encodeURIComponent(sheetId)}/reopen`, body)

export const assignSegment = (segmentId: string, body: { assignee?: string; opinion?: string } = {}) =>
  postAction(`/segments/${encodeURIComponent(segmentId)}/assign`, body)

export const restoreSegmentOriginal = (segmentId: string) =>
  postAction(`/segments/${encodeURIComponent(segmentId)}/restore-original`)

export const arriveLateAttachment = () => postAction('/attachments/late-arrive')

export const addVersionC = () => postAction('/versions/add-c')

export const resetVrScenario = () => postAction<ActionEnvelope & { state?: VrState }>('/reset')
