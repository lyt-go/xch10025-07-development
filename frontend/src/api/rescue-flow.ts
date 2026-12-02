import { request } from './client'

export type FlowRecord = {
  id: number
  status?: string
  pending?: boolean
  abnormal?: boolean
  [field: string]: unknown
}

export type FlowResult<T = Record<string, unknown>> = {
  ok: boolean
  message: string
  data: T | null
}

export type FlowLists = {
  releases: FlowRecord[]
  handovers: FlowRecord[]
  readmits: FlowRecord[]
  rechecks: FlowRecord[]
}

export type ReleaseDetail = {
  release: FlowRecord
  handover: FlowRecord | null
  readmit: FlowRecord | null
  rechecks: FlowRecord[]
  original_acceptance: Record<string, string>
  cancel_reason: string
  actual_return: Record<string, unknown>
  executed: boolean
}

export type HandoverDetail = {
  handover: FlowRecord
  release: FlowRecord | null
  readmit: FlowRecord | null
  eligible_groups: string[]
  current_group: string
  custody_group: string
  cancel_reason: string
}

export type PickupRecord = {
  request_id: string
  group: string
  accepted: boolean
  message: string
  time: string
  '受理号'?: string
  data?: Record<string, unknown>
}

export type AnimalTrace = {
  animal: string
  rescue_records: FlowRecord[]
  releases: FlowRecord[]
  handovers: FlowRecord[]
  readmits: FlowRecord[]
  rechecks: FlowRecord[]
  genetic_samples: FlowRecord[]
}

export type RecheckContext = {
  sample: FlowRecord
  animal: string
  target_rescue_id: number
  target_rescue: FlowRecord
  readmit: FlowRecord
  handover: FlowRecord | null
  old_release: FlowRecord | null
  old_rescue_records: FlowRecord[]
  sample_original_rescue: string
  existing_rechecks: FlowRecord[]
  released: boolean
}

async function send<T>(path: string, init?: RequestInit): Promise<FlowResult<T>> {
  const response = await request(path, init)
  const payload = (await response.json()) as FlowResult<T>
  if (!response.ok) {
    return { ok: false, message: payload?.message ?? `接口返回 ${response.status}`, data: null }
  }
  return payload
}

export function getFlowLists(): Promise<FlowLists> {
  return request('/api/rescue-flow/lists').then((r) => r.json())
}

export function getRelease(releaseId: number): Promise<ReleaseDetail> {
  return request(`/api/rescue-flow/releases/${releaseId}`).then((r) => r.json())
}

export function getHandover(handoverId: number): Promise<HandoverDetail> {
  return request(`/api/rescue-flow/handovers/${handoverId}`).then((r) => r.json())
}

export function getAnimalTrace(animal: string): Promise<AnimalTrace> {
  return request(`/api/rescue-flow/animal/${encodeURIComponent(animal)}`).then((r) => r.json())
}

export function submitReadmit(payload: {
  rescue_record_id: number
  release_id: number
  symptoms: string
  doctor: string
}): Promise<FlowResult<{ rescue_record: FlowRecord; readmit: FlowRecord; release: FlowRecord; handover: FlowRecord }>> {
  return send('/api/rescue-flow/readmits', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function confirmPickup(
  handoverId: number,
  payload: { group: string; request_id: string },
): Promise<FlowResult> {
  return send(`/api/rescue-flow/handovers/${handoverId}/pickup`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function transferCustody(
  handoverId: number,
  payload: { from_group: string; to_group: string; note: string; request_id: string },
): Promise<FlowResult> {
  return send(`/api/rescue-flow/handovers/${handoverId}/transfer`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function confirmReturnTrip(
  handoverId: number,
  payload: { group: string; itinerary: string; request_id?: string },
): Promise<FlowResult> {
  return send(`/api/rescue-flow/handovers/${handoverId}/return-trip`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function registerArrival(
  handoverId: number,
  payload: { group: string; credential?: string; request_id?: string },
): Promise<FlowResult> {
  return send(`/api/rescue-flow/handovers/${handoverId}/arrival`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function confirmAdmission(
  handoverId: number,
  payload: { receiver: string; credential: string; request_id?: string },
): Promise<FlowResult> {
  return send(`/api/rescue-flow/handovers/${handoverId}/admit`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function getRecheckContext(sampleCode: string): Promise<FlowResult<RecheckContext>> {
  return send(`/api/rescue-flow/recheck/context?sample=${encodeURIComponent(sampleCode)}`)
}

export function registerRecheck(payload: {
  sample_code: string
  reviewer: string
  result: string
  note?: string
}): Promise<FlowResult<{ recheck: FlowRecord; target_rescue: FlowRecord }>> {
  return send('/api/rescue-flow/rechecks', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}

export function applyRelease(payload: {
  rescue_record_id: number
  recheck_id: number
  destination: string
  original_group?: string
  handover_point?: string
  applicant?: string
}): Promise<FlowResult<{ release: FlowRecord; recheck: FlowRecord; old_release: FlowRecord | null }>> {
  return send('/api/rescue-flow/releases', {
    method: 'POST',
    body: JSON.stringify(payload),
  })
}
