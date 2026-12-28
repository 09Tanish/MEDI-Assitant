// Shared health parts of PreventVital 2.0 (UX-01). THE ONE LIST of their public API; all states are shown with invented
// data on the developers' catalogue page /dev/catalogue (not in production). Page headings: PageHeader in components/page.
//   <ReviewState state="reviewed|draft|not_reviewed" />
//   <Locked name reason action? as? />                          a switched-off function
//   <StatePanel state title? action? as?>text?</StatePanel>     loading, empty, not_known, not_measured, not_comparable,
//                                                               locked, not_reviewed, error, offline
//   <RangeLine label value comparator? unit? range reportedRange? comparison? />   range of THIS report only
//   <ValueCard name value unit range reportedRange comparison date source confirmed comparator? labCritical?>details</ValueCard>
//   <Disclosure label? name? defaultOpen?>details</Disclosure>
// Rules: comparison comes from the server; no judging words; no green for health; cautions and sources at least text-sm.
export { Disclosure } from "./Disclosure"
export { Locked } from "./Locked"
export { RangeLine, type RangeLineProps } from "./RangeLine"
export { ReviewState, type Review } from "./ReviewState"
export { StatePanel, type PanelState } from "./StatePanel"
export { ValueCard, type ValueCardProps } from "./ValueCard"
