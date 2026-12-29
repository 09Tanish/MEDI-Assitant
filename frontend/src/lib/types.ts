// Response shapes of the PreventVital API used by this interface (see preventvital/vita/*.py).
export interface User { id: string; email: string; roles: string[] }
/** `second_factor`: a staff member has given the password and must still give (verify) or set up (setup) the second step. */
export interface Me { signed_in: boolean; user: User | null; second_factor: "verify" | "setup" | null }

export interface Citation {
  n: number; chunk_id: string; doc_key: string; version: number; title: string; organization: string | null
  source_url: string | null; page?: number | null; section?: string | null; review_status: string
  excerpt: string; publication_date: string | null; geography?: string | null; population?: string | null
  content_kind?: string | null; applicability?: string | string[] | null
  passages?: { excerpt: string; section?: string | null; page?: number | null }[]
}
export interface Sentence { text: string; citations: number[] }
/** One side of a condition ("Symptoms"), quoted from sources; shown when the reader opens it. */
export interface AnswerPart { id: string; title: string; sentences: Sentence[] }
export interface BodyPlace { id: string; name: string; map_region: string; illustrations: string[] }
export interface Suggestion { text: string; personal?: boolean; status?: boolean }
/** Phase 19: why no answer (or only part of one) is given, and sources named for a question in another language. */
export interface Abstention { reason: string; explanation: string; next_steps: string[] }
export interface RelatedSource { title: string; organization: string | null; source_url: string | null
  review_status: string; language: string }
export interface PersonalItem {
  label: string; value: string | null; unit: string | null; date: string | null; source: string
  verification_status: string; limitations: string[]; method?: string | null; comparator?: string | null
  reference_range_text?: string | null; printed_flag_text?: string | null; test_id?: string; kind?: string
}
export interface Change { component: string; from: string; to: string; difference: string; unit: string | null
  from_date: string | null; to_date: string | null }
export type Block =
  | { type: "notice"; tone: "info" | "warning"; text: string }
  | { type: "answer"; title?: string | null; question: string; status: string; sentences: Sentence[]
      evidence_notes: string[]; topic_notices: unknown[]; notice: string | null; response: SafetyResponse | null
      query_class?: string | null; limitations?: string[]; premise_notice?: string | null; abstention?: Abstention | null
      parts?: AnswerPart[]; subject?: string | null; read_as?: { typed: string; read: string }[]; body?: BodyPlace | null }
  | { type: "conversation"; kind: string; text: string; emergency: string | null; suggestions: Suggestion[] }
  | { type: "personal_values"; title: string; group: string; items: PersonalItem[]; link: string }
  | { type: "history"; title: string; unit: string | null; items: PersonalItem[]; changes: Change[]
      total_confirmed: number; pending_confirmation?: number; link: string }
  | { type: "assessment_status"; title: string; assessment: string; text: string
      items: { label: string; value: string }[]; link: string }
  | { type: "profile_gaps"; title: string; items: { section: string; label: string; state: string }[]
      recorded_count: number; item_count: number; consents_missing: string[]; note: string; link: string }
  | { type: "generated_answer"; label: string; sentences: GeneratedSentence[]
      evidence: { evidence_id: string; title: string; organization: string | null; publication_date: string | null
        review_status: string; source_url: string | null }[] }

/** Phase 11: a model-drafted sentence that passed server verification (research configurations only). */
export interface GeneratedSentence { text: string; evidence: string[]
  facts: { fact_id: string; label: string; value: string | null; unit: string | null; date: string | null
    source: string | null }[] }
export interface RecordUsed { group: string; label: string; count: number; latest_date: string | null
  link: string | null }
export interface ToolUse { call_id: string; tool: string; title: string; status: string; reason: string | null
  personal: boolean; items: number; evidence: number; missing: number; duration_ms: number }
export interface AssistantInfo { mode: string; reason: string; provider?: string; model?: string | null
  tool_calls?: number; dropped_sentences?: Record<string, number> }
export interface VitaTool { name: string; title: string; description: string; personal: boolean; group: string
  authorized: boolean; reason: string | null; capability: string }

/** Items are texts; the kinds "sources" and "conditions" have objects, which the shared pages do not show. */
export interface ResponseBlock { kind: string; title?: string; text?: string; items?: (string | object)[]; ordered?: boolean
  level?: string }
export interface SafetyResponse { type?: string; title?: string; blocks?: ResponseBlock[] }

export interface EmergencyInfo {
  call: string; call_label: string; outside_india: string
  mental_health: { name: string; number: string; alt_number: string; label: string }
  pathway?: string | null; context?: string | null
}
export interface VitaResponse {
  mode: string; status: string; blocks: Block[]; citations: Citation[]; personal_context_used: boolean
  generation: { mode?: string; policy_mode?: string; policy_reason?: string; provider?: string }
  disclaimer: string; emergency?: EmergencyInfo; response?: SafetyResponse; refusal?: { reason: string }
  personal_refusal?: string; emergency_banner?: string | null; unreviewed?: boolean
  query_class?: string | null; related_sources?: RelatedSource[]; related_sources_note?: string | null
  stored?: boolean; storage_note?: string; conversation?: Conversation | null
  records_used?: RecordUsed[]; tools_used?: ToolUse[]; assistant?: AssistantInfo
  /** UX-06: the one visible state, decided by the server; null for a greeting or small talk. */
  answer_state?: string | null
}
export interface Conversation { id: string; title: string; created_at: string; updated_at: string; expires_at: string
  message_count?: number }
export interface StoredMessage { id: string; role: "user" | "assistant"; created_at: string; text?: string
  response?: VitaResponse }
export interface VitaStatus {
  personal: { available: boolean; reason: string | null; message: string | null }
  memory: { available: boolean; retention_days: number }
  consents: Record<string, boolean>
  generation: { mode: string; approved_models: string[]; evaluated_not_approved: string[]; note: string }
  suggestions: { text: string; personal: boolean }[]
  emergency: EmergencyInfo; disclaimer: string
  assistant?: { mode: string; tools: number; note: string }
  sources?: { unreviewed_allowed: boolean; approved: number }
}
export interface ContextPanel {
  status: "ok" | "unavailable"; reason?: string; message?: string; consents: Record<string, boolean>
  vitals?: PersonalItem[]
  lab_reports?: { report_id: string; sample_date: string | null; confirmed_results: number; source: string
    verification_status: string }[]
  history?: { id: string; label: string; state: string; state_text: string; value: string | null
    source: string | null; verification_status: string | null }[]
  lifestyle?: { id: string; label: string; state: string; state_text: string; value: string | null
    source: string | null; verification_status: string | null }[]
  missing?: { label: string; state: string }[]
  notes?: string[]
}
