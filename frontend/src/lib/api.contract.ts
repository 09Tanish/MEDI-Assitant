// Made by tools/api_contract.py; do not edit. The types that the pages use for the answers of the server, compared with the
// description of the API (audit package 6, AUD-01-010). An error here means: the server does not give what a page reads.
// `npm run typecheck` is the check; nothing of this file is in the bundle.
import type { Answers } from "@/lib/api.generated"
import type { Group, ObsRow, Summary } from "@/components/DataQuality"
import type { EvidenceIntel } from "@/components/EvidenceIntelligence"
import type { Setup } from "@/components/SecondFactor"
import type { Dashboard } from "@/components/evidence"
import type { AccountProfile } from "@/components/health/AboutYou"
import type { CardioAssessment } from "@/components/health/CardioMethodology"
import type { DqSummary } from "@/components/health/InputReadiness"
import type { Comparison } from "@/components/health/ReportCompare"
import type { PilotStatus } from "@/components/health/StudyParticipation"
import type { Appointment, Reading } from "@/components/health/Timeline"
import type { ToolReadiness } from "@/components/health/ToolLock"
import type { DocIntel } from "@/components/labs/DocumentIntelligenceResearch"
import type { Topic } from "@/components/labs/ResultsByTopic"
import type { ConsentStatus, Purpose } from "@/components/page"
import type { Completeness, ConfirmedObservation, LabReport, ReportSummary, ResultCard, ReviewObservation, Trend, VitalTrend } from "@/lib/health"
import type { ContextPanel, Conversation, Me, SafetyResponse, StoredMessage, VitaResponse, VitaTool } from "@/lib/types"
import type { Detail, Systems } from "@/pages/BodyPage"
import type { CareItem } from "@/pages/CarePlanPage"
import type { Catalogue, Goal, Vital } from "@/pages/HealthProfilePage"
import type { Le8 } from "@/pages/HeartPage"
import type { Invitation, Pilot } from "@/pages/InvitationsPage"
import type { Obj } from "@/pages/KnowledgeAdminPage"
import type { Chunk, Health, KAnswer, Topic as Topic_, Topics } from "@/pages/KnowledgePage"
import type { Processing } from "@/pages/LabsPage"
import type { Deletion, Export, Records } from "@/pages/MyDataPage"
import type { Home } from "@/pages/OverviewPage"
import type { Catalogue as Catalogue_, Enrollment, ProgressData, Recs } from "@/pages/ProgramsPage"
import type { Corpus, Coverage, Evaluation, Overview, Release, VitaStatus } from "@/pages/ResearchPage"
import type { Item, ItemSummary } from "@/pages/ReviewPage"
import type { Risks } from "@/pages/RisksPage"
import type { MyConsents } from "@/pages/SettingsPage"
import type { Functions, Suspension } from "@/pages/SuspensionPage"
import type { History, Score } from "@/pages/VitalScorePage"
import type { Workspace } from "@/pages/WorkspacePage"

/** Texts with a fixed set of values count as text: the description does not know the sets. */
type Loose<T> = unknown extends T ? any : T extends string ? string : T extends boolean ? boolean : T extends number ? number
  : T extends null | undefined ? T : T extends Array<infer U> ? Loose<U>[] : { [K in keyof T]: Loose<T[K]> }
declare function answer<K extends keyof Answers>(k: K): Loose<Answers[K]>
declare function page<T>(read: Loose<T>): void
/** The answer has several forms, and the description has them as one, with what only some forms have as optional. The page
 * looks at the kind first. So here: what is given has the type that the page reads. */
type Partly<T> = T extends Array<infer U> ? Partly<U>[] : T extends object ? { [K in keyof T]?: Partly<T[K]> } : T
declare function pageByKind<T>(read: Partly<Loose<Flat<T>>>): void
type Keys<T> = T extends unknown ? keyof T : never
type At<T, K extends PropertyKey> = T extends unknown ? K extends keyof T ? T[K] : never : never
/** A union of objects as one object with all their fields. */
type Flat<T> = T extends Array<infer U> ? Flat<U>[] : [T] extends [object | null | undefined]
  ? { [K in Keys<NonNullable<T>>]: Flat<At<NonNullable<T>, K>> } | Extract<T, null | undefined> : T

export function check() {
  page<DocIntel>(answer("GET /api/v1/admin/assurance/document-intelligence"))
  page<{ total?: number }>(answer("GET /api/v1/admin/assurance/incidents"))
  page<Overview>(answer("GET /api/v1/admin/assurance/research-overview"))
  page<{ items: ItemSummary[] }>(answer("GET /api/v1/admin/assurance/review-items"))
  page<{ item: Item }>(answer("GET /api/v1/admin/assurance/review-items/{item_id}"))
  page<{ items: number; by_state: Record<string, number> }>(answer("GET /api/v1/admin/assurance/review-queue"))
  page<Workspace>(answer("GET /api/v1/admin/experience/workspace"))
  page<{ claims: Obj[] }>(answer("GET /api/v1/admin/knowledge/claims"))
  page<Corpus>(answer("GET /api/v1/admin/knowledge/corpus"))
  page<Obj & { health: Obj; sources_total: number; corpus_files: number }>(answer("GET /api/v1/admin/knowledge/corpus"))
  page<Coverage>(answer("GET /api/v1/admin/knowledge/coverage"))
  page<{ profile_counts: Record<string, { complete: number; partial: number; missing: number }> }>(answer("GET /api/v1/admin/knowledge/coverage"))
  page<{ count: number; documents: Obj[] }>(answer("GET /api/v1/admin/knowledge/documents"))
  page<{ total?: number }>(answer("GET /api/v1/admin/knowledge/documents"))
  page<{ count: number; note?: string; duplicate_groups: { text_sha: string; chunks: { doc_key: string; section?: string }[] }[] }>(answer("GET /api/v1/admin/knowledge/duplicates"))
  page<{ errors: Obj[] }>(answer("GET /api/v1/admin/knowledge/errors"))
  page<Evaluation>(answer("GET /api/v1/admin/knowledge/evaluation"))
  page<EvidenceIntel>(answer("GET /api/v1/admin/knowledge/evidence-intelligence"))
  page<{ registry?: { documents: number; chunks: number; review_status?: Obj }; acquisition?: Obj
    backlog?: { summary: Obj & { open_items: number }; top_items: Obj[] }; review_packages?: Record<string, Obj> }>(answer("GET /api/v1/admin/knowledge/expansion"))
  page<{ blocked_or_failed_sources: Obj[]; requested_not_acquired?: unknown; least_covered_conditions?: { name: string
      counts: { complete: number; partial: number; missing: number } }[] }>(answer("GET /api/v1/admin/knowledge/gaps"))
  page<{ sources: Obj[] }>(answer("GET /api/v1/admin/knowledge/register"))
  page<Pilot>(answer("GET /api/v1/admin/pilot"))
  page<{ invitations: Invitation[]; total?: number }>(answer("GET /api/v1/admin/pilot/invitations"))
  page<Suspension>(answer("GET /api/v1/admin/service/suspension"))
  page<Dashboard>(answer("GET /api/v1/assurance/dashboard"))
  page<Functions>(answer("GET /api/v1/assurance/release-status"))
  page<Release>(answer("GET /api/v1/assurance/release-status"))
  page<{ csrf_token: string }>(answer("GET /api/v1/auth/csrf"))
  page<Me>(answer("GET /api/v1/auth/me"))
  page<{ confirmed_recently: boolean; recovery_codes_left: number }>(answer("GET /api/v1/auth/second-factor"))
  page<CardioAssessment>(answer("GET /api/v1/cardio/assessment"))
  page<{ purposes: Purpose[] }>(answer("GET /api/v1/consents/purposes"))
  page<{ observations: ObsRow[] }>(answer("GET /api/v1/data-quality/observations"))
  page<{ original: { value: string | null; unit: string | null }
    amendments: { version: number; fields: string[]; reason: string; at: string; changes: Record<string, { from: string | null; to: string | null }> }[]
    pre_confirmation_corrections: { sequence: number; changes: Record<string, { from: unknown; to: unknown }>; created_at: string }[] }>(answer("GET /api/v1/data-quality/observations/{obs_id}/history"))
  page<{ groups: Group[] }>(answer("GET /api/v1/data-quality/review"))
  page<DqSummary>(answer("GET /api/v1/data-quality/summary"))
  pageByKind<Summary>(answer("GET /api/v1/data-quality/summary"))
  page<Systems>(answer("GET /api/v1/experience/body-systems"))
  page<{ systems: Topic[] }>(answer("GET /api/v1/experience/body-systems"))
  page<Detail>(answer("GET /api/v1/experience/body-systems/{system_id}"))
  page<{ items: Appointment[] }>(answer("GET /api/v1/experience/care"))
  page<{ items: CareItem[]; note: string }>(answer("GET /api/v1/experience/care"))
  page<Le8>(answer("GET /api/v1/experience/le8-readiness"))
  page<Comparison>(answer("GET /api/v1/experience/reports/compare"))
  page<{ calculations: { value: string; unit: string; formula: string
    formula_version: string; calculated_at: string; limitations: string[]; inputs: { value: string; measured_at: string }[] }[] }>(answer("GET /api/v1/health/calculations"))
  page<Catalogue>(answer("GET /api/v1/health/catalogue"))
  page<{ kinds: { kind: string; label: string }[] }>(answer("GET /api/v1/health/catalogue"))
  page<Completeness>(answer("GET /api/v1/health/completeness"))
  page<{ entries: { id: string; entry_type: string; answer?: string
    details?: Record<string, string | number> }[] }>(answer("GET /api/v1/health/family-history"))
  page<{ goals: Goal[] }>(answer("GET /api/v1/health/goals"))
  page<{ entries: { id: string; category: string; none_reported: boolean
    details: Record<string, unknown>; label: string }[] }>(answer("GET /api/v1/health/history"))
  page<{ entries: { id: string; recorded_for: string; answers: Record<string, unknown> }[] }>(answer("GET /api/v1/health/lifestyle"))
  page<VitalTrend>(answer("GET /api/v1/health/trends"))
  page<{ observations: Reading[] }>(answer("GET /api/v1/health/vitals"))
  page<{ observations: Vital[] }>(answer("GET /api/v1/health/vitals"))
  page<Chunk>(answer("GET /api/v1/knowledge/chunks/{chunk_id}"))
  page<Health>(answer("GET /api/v1/knowledge/health"))
  page<Topics>(answer("GET /api/v1/knowledge/topics"))
  page<Topic_>(answer("GET /api/v1/knowledge/topics/{condition_id}"))
  page<{ tests: { id: string; name: string }[] }>(answer("GET /api/v1/labs/catalogue"))
  page<{ observations: ConfirmedObservation[] }>(answer("GET /api/v1/labs/observations"))
  page<{ reports: LabReport[] }>(answer("GET /api/v1/labs/reports"))
  page<{ report: LabReport }>(answer("GET /api/v1/labs/reports/{report_id}"))
  page<{ cards: ResultCard[] }>(answer("GET /api/v1/labs/reports/{report_id}/cards"))
  page<{ observations: ReviewObservation[] }>(answer("GET /api/v1/labs/reports/{report_id}/observations"))
  page<{ processing: Processing }>(answer("GET /api/v1/labs/reports/{report_id}/status"))
  page<ReportSummary>(answer("GET /api/v1/labs/reports/{report_id}/summary"))
  page<{ tests: { test_id: string; test_name: string; results: number; comparable: number }[]; notice: string }>(answer("GET /api/v1/labs/trends"))
  page<Trend>(answer("GET /api/v1/labs/trends/{test_id}"))
  page<ConsentStatus>(answer("GET /api/v1/me/consents"))
  page<MyConsents>(answer("GET /api/v1/me/consents"))
  page<Records>(answer("GET /api/v1/me/consents"))
  page<{ deletion_requests: Deletion[] }>(answer("GET /api/v1/me/deletion-requests"))
  page<Home>(answer("GET /api/v1/me/home"))
  page<{ profile: AccountProfile }>(answer("GET /api/v1/me/profile"))
  page<PilotStatus>(answer("GET /api/v1/pilot/status"))
  page<Catalogue_>(answer("GET /api/v1/programs"))
  page<{ enrollments: Enrollment[]; note: string }>(answer("GET /api/v1/programs/enrollments"))
  page<ProgressData>(answer("GET /api/v1/programs/enrollments/{enrollment_id}/progress"))
  page<Recs>(answer("GET /api/v1/programs/recommendations"))
  page<Risks>(answer("GET /api/v1/risks"))
  page<ToolReadiness>(answer("GET /api/v1/risks/{evaluation_id}"))
  page<ContextPanel>(answer("GET /api/v1/vita/context"))
  page<{ conversations: Conversation[] }>(answer("GET /api/v1/vita/conversations"))
  pageByKind<{ messages: StoredMessage[] }>(answer("GET /api/v1/vita/conversations/{conv_id}"))
  page<VitaStatus>(answer("GET /api/v1/vita/status"))
  page<{ tools: VitaTool[] }>(answer("GET /api/v1/vita/tools"))
  page<Score>(answer("GET /api/v1/vital-score"))
  page<History>(answer("GET /api/v1/vital-score/history"))
  page<ToolReadiness>(answer("GET /api/v1/vital-score/readiness"))
  page<{ result: unknown }>(answer("POST /api/v1/admin/knowledge/corpus/import"))
  page<{ note: string; source_id: string }>(answer("POST /api/v1/admin/knowledge/source-candidates"))
  page<{ invitation: { code: string; study_number: string; expires_at: string } }>(answer("POST /api/v1/admin/pilot/invitations"))
  page<Suspension>(answer("POST /api/v1/admin/service/suspension"))
  page<{ note: string; emergency?: SafetyResponse }>(answer("POST /api/v1/assurance/incidents"))
  page<{ second_factor_needed: boolean }>(answer("POST /api/v1/auth/password/reset"))
  page<{ recovery_codes: string[] }>(answer("POST /api/v1/auth/second-factor/recovery-codes"))
  page<Setup>(answer("POST /api/v1/auth/second-factor/setup"))
  page<{ recovery_codes: string[] }>(answer("POST /api/v1/auth/second-factor/setup/confirm"))
  page<{ ended: number }>(answer("POST /api/v1/auth/sessions/revoke-others"))
  page<KAnswer>(answer("POST /api/v1/knowledge/ask"))
  page<{ deletion_request: Deletion }>(answer("POST /api/v1/me/deletion-requests"))
  page<Export>(answer("POST /api/v1/me/export"))
  page<{ participation: string; message: string }>(answer("POST /api/v1/pilot/withdrawal"))
  pageByKind<VitaResponse>(answer("POST /api/v1/vita/messages"))
}
