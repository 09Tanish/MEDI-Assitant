// Plain-language definitions of the words this interface uses (Phase 12, §13 MedicalGlossaryTooltip).
// They define interface terms only; none states a clinical threshold or interpretation.
export const GLOSSARY: Record<string, { term: string; text: string }> = {
  printed_range: { term: "Printed range", text: "The reference range the laboratory printed next to your result. " +
    "Laboratories set their own ranges, so they can differ between laboratories and over time. Inside the range is not " +
    "proof of good health, and outside it is not a diagnosis." },
  lab_flag: { term: "Laboratory flag", text: "A mark such as H, L or CRIT that the laboratory printed next to a result. " +
    "PreventVital shows it exactly as printed." },
  confirmed: { term: "Confirmed", text: "You checked the values read from the report, corrected any mistakes and " +
    "confirmed them. Only confirmed values are used anywhere in PreventVital. The original extracted value is kept." },
  censored: { term: "Reported as a limit", text: "A result printed as “<0.5” or “>90” means the laboratory measured " +
    "only that it is below or above that number. It is never treated as an exact value or plotted as a point." },
  compatible: { term: "Compatible result", text: "An earlier confirmed result of the same test that can be compared " +
    "directly: the same unit (or a documented unit conversion), a recorded date, and an exact value." },
  numerical_change: { term: "Numerical change", text: "The later value minus the earlier value. It is arithmetic only " +
    "and does not say whether a change is good or bad." },
  unit: { term: "Unit", text: "What the number is measured in, such as mg/dL or mmol/L. Values in different units are " +
    "never compared unless a documented conversion exists." },
  comparison_unavailable: { term: "Comparison unavailable", text: "The software could not compare this result with a " +
    "printed range: for example no range was printed, the range depends on age or sex, or it uses a different unit. " +
    "Missing information is never treated as a good or a bad result." },
  provenance: { term: "Source", text: "Where a value came from: an uploaded report you confirmed, or a reading you entered." },
}
