// Response shapes of the PreventVital lab, health and assessment APIs used by the Phase 12 pages.
// Every status shown in the interface comes from these server responses; the interface computes no clinical status.
import type { Citation } from "./types"

export type Bucket = "within" | "below" | "above" | "outside_expected" | "unavailable"

export interface Change { delta: string; unit: string; assessment: null; percent?: { value: string | null; reason: string | null } }
export interface TrendPoint {
  observation_id: string; report_id: string; sample_date: string | null; value_as_reported: string | null
  comparator: string | null; unit_as_reported: string | null; reported_range: string | null; plotted: boolean
  plot_value: string | null; change_from_previous: Change | null; excluded_reason: string | null
  // PO-01: the server's comparison with the range printed on the same report. range_used is null when the printed
  // limits are in another unit than the chart (range_in_other_unit). Absent for readings that have no printed range.
  range_comparison?: string; range_used?: RangeUsed | null; range_in_other_unit?: boolean
}
export interface Trend {
  test_id: string; test_name: string; plot_unit: string | null; order: string; points: TrendPoint[]
  plotted_count: number; excluded_count: number; notice: string; trend_assessment: null
  trend_assessment_status: string
}
export interface RangeUsed { low: string | null; high: string | null; low_inclusive: boolean; high_inclusive: boolean }
export interface PreviousCompatible {
  status: "available" | "no_previous" | "not_comparable"; reason: string | null; change: Change | null
  current_plot_value?: string | null
  previous: null | { observation_id: string; report_id: string; sample_date: string | null; value: string
    unit: string | null; value_as_reported: string | null; unit_as_reported: string | null
    reported_range: string | null }
}
export interface SummaryObservation {
  observation_id: string; name: string; name_on_report: string | null; test_id: string | null; value: string | null
  comparator: string | null; unit: string | null; reported_range: string | null; range_used: RangeUsed | null
  comparison: Bucket; comparison_reason: string | null; printed_flag: string | null; printed_flag_text: string | null
  lab_critical: boolean; sample_date: string | null; previous_compatible: PreviousCompatible | null
  limitations: { code: string; text: string }[]
}
export interface ReportSummary {
  summary_version: string
  report: { id: string; status: string; lab_name: string | null; sample_date: string | null; confirmed_at: string | null
    created_at: string; source: string }
  totals: Record<Bucket | "observations" | "compared", number>
  distribution: { key: Bucket; label: string; count: number }[]
  lab_flagged: string[]; lab_critical: string[]; outside_range: string[]
  comparison_unavailable: { observation_id: string; name: string; reason: string; text: string }[]
  missing_information: { field: string; text: string; observation_id?: string }[]
  repeated_tests: string[]
  discussion_points: { observation_id: string; kind: string; text: string }[]
  observations: SummaryObservation[]; notice: string; method: string
}
export interface Education {
  status: "available" | "unavailable"; message?: string | null; reason?: string
  sentences: { text: string; citations: number[] }[]; citations: (Citation & { n: number })[]
  evidence_review_status?: string
}
export interface ResultCard {
  observation_id: string; interpretation_id: string
  test: { test_id: string | null; name_on_report: string | null; catalogue_name: string | null; loinc: string | null }
  confirmed_value: string | null; comparator: string | null; unit: string | null; reported_range: string | null
  printed_flag: { flag: string | null; text: string | null; printed_critical: boolean }
  sample_date: string | null
  deterministic_comparison: { state: string; reason: string | null; range_used: RangeUsed | null; value_used: string | null
    comparator: string | null; unit: string | null; range_unit?: string; range_unit_assumed?: boolean; explanation: string }
  result_state: string; basis: string
  critical_screening: { status: string; message: string }
  education: Education | null; history: TrendPoint[]; limitations: { code: string; text: string }[]
  clinical_review_status: { comparison: string; rules: string; education: string }
  engine_version: string; calculated_at: string
}
export interface LabReport {
  id: string; status: string; original_filename?: string; sample_date?: string | null; lab_name?: string | null
  created_at: string; confirmed_at: string | null; observation_count: number; error_message: string | null
  page_count?: number | null; content_type?: string
  metadata?: { effective: Record<string, string | number | boolean | null>; extracted: unknown; corrections: unknown }
  warnings?: { code: string; message: string; blocking: boolean }[]; blocking_warnings?: string[]
  document?: DocumentAnalysis | null
  unread_lines?: UnreadLinesState
  /** UX-03: set when the same file was uploaded more than once; `counted_report_id` is the copy that counts. */
  same_file?: { copies: number; counted_report_id: string } | null
}
// Audit package 3: lines the reader did not use, with the person's decision about each
export interface UnreadLine {
  id: string; page: number; text: string; bbox: number[] | null
  reason: "not_read" | "more_than_one_number" | "text_result"; decision: "added" | "not_a_result" | null
}
export interface UnreadLinesState {
  checked: boolean; lines: UnreadLine[]; total: number; not_shown: number; open: number
  pictures: { page: number; bbox: number[] }[]
}
// Phase 21: where a result was read from, and what the patient still has to check
export type VerifiableField = "value" | "unit" | "reference_range" | "test" | "row"
export interface Provenance {
  page: number | null; bbox: number[] | null; coordinate_space: string | null; page_size: number[] | null
  cells: Record<string, { text: string | null; bbox: number[] | null }>
  route: string | null; engine: string | null; association: string | null
  identity: { class: string; reason?: string | null } | null
  range_structure: { structure: string; usable_for_comparison: boolean } | null
  method: { text: string | null; source: string } | null; specimen: { text: string | null; source: string } | null
  confidence: { components: Record<string, number>; calibrated: boolean } | null
  uncertain_fields: VerifiableField[]; open_uncertain_fields: VerifiableField[]; verified_fields: VerifiableField[]
  required_fields: VerifiableField[]; open_required_fields: VerifiableField[]
  quarantined: boolean
}
export interface DocumentAnalysis {
  class: string | null; coordinate_space: string | null
  pages: { page: number; route: string | null; size: number[] | null; quality_issues: string[]; quality_messages: string[]
    retake_recommended: boolean; preprocessing: string[] }[]
  page_findings: string[]; quarantined_pages: number[]
  fasting: { text: string | null; source: string } | null; collection_time: { text: string | null; source: string } | null
}

export interface ReviewObservation {
  id: string; status: string; source_page: number; confidence: number
  raw: { printed_name: string; value_text: string | null; unit_text: string | null; reference_range_text: string | null
    flag_text: string | null; source_text: string; source?: string }
  /** By the name of the field, what the person typed; `verified_fields` are the uncertain ones they compared with the page. */
  corrections: Partial<Record<"test_id" | "value" | "unit" | "reference_range" | "printed_name", string | null>>
    & { verified_fields?: string[] }
  effective: { test_id: string | null; test_name: string | null; value: string | null; unit: string | null
    comparator: string | null; printed_flag: string | null; reference_range: { text: string } | null }
  warnings: { code: string; message: string; blocking: boolean }[]; blocking_warnings: string[]
  provenance?: Provenance | null
  /** UX-03: fields still to be compared or corrected; the server refuses to save the report while any is open. */
  unsure_fields?: VerifiableField[]
}
export interface ConfirmedObservation {
  observation_id: string; report_id: string; test_id: string | null; test_name: string; value: string | null
  comparator: string | null; unit: string | null; reference_range_text: string | null; printed_flag: string | null
  printed_flag_text: string | null; sample_date: string | null; canonical_value: string | null
  canonical_unit: string | null
  /** false: the same file was uploaded again and this copy of the result is not counted. */
  counted?: boolean
}
export interface VitalTrend {
  kind: string; label: string; window_days: number | null; source?: string | null; missing: string | null; note: string
  points: { id: string; measured_at: string; method: string | null; source_kind: string; values: Record<string, string> }[]
  series: Record<string, { label: string; unit: string; summary: { count: number; first: { at: string; value: string } | null
    latest: { at: string; value: string } | null; min: string | null; max: string | null; mean: string | null
    difference_latest_minus_first?: string | null; difference_note?: string } | null }>
  sources: Record<string, number>
}
export interface Completeness {
  items: { section: string; item: string; label: string; state: string; last_recorded?: string | null
    days_since_last?: number | null; pending_confirmation?: number }[]
  recorded_count: number; item_count: number; consents: Record<string, boolean>; note: string
}
export interface Readiness { status: string; mode: string | null; demonstration_label?: string | null
  environment?: string; message?: string }
