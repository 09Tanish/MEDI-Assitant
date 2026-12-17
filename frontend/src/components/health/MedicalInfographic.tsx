// "How to read a laboratory result" (Phase 12): a generic diagram with NO numbers or thresholds. It explains the
// parts of a printed result line that the report pages then show for the person's own confirmed results.
export function MedicalInfographic() {
  const parts = [
    { k: "Test name", d: "What was measured, as printed by the laboratory." },
    { k: "Your value", d: "The number or word the laboratory reported. You confirm it after upload." },
    { k: "Unit", d: "What the number is measured in. Different units are never mixed." },
    { k: "Printed range", d: "The laboratory's own reference range for comparison. It can differ between laboratories." },
    { k: "Flag", d: "A mark such as H or L printed by the laboratory, shown exactly as printed." },
  ]
  return (
    <figure className="rounded-2xl border bg-brand-lavender p-4" aria-labelledby="infographic-title">
      <h3 id="infographic-title" className="text-base font-semibold">How to read one result line</h3>
      <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl border bg-card p-3 font-mono text-xs sm:grid-cols-5" aria-hidden="true">
        {["Test name", "Value", "Unit", "Range", "Flag"].map((h, i) => (
          <span key={h} className="flex items-center gap-1.5"><span className="flex size-5 items-center justify-center
            rounded-full bg-primary text-[10px] font-bold text-primary-foreground">{i + 1}</span>{h}</span>
        ))}
      </div>
      <ol className="mt-3 grid grid-cols-1 gap-2 text-sm sm:grid-cols-2">
        {parts.map((p, i) => (
          <li key={p.k} className="flex gap-2"><span className="flex size-6 shrink-0 items-center justify-center rounded-full
            bg-primary text-xs font-bold text-primary-foreground" aria-hidden="true">{i + 1}</span>
            <span><strong>{p.k}.</strong> {p.d}</span></li>
        ))}
      </ol>
      <figcaption className="mt-3 text-xs text-muted-foreground">Inside the printed range is not proof of good health, and
        outside it is not a diagnosis. Your doctor interprets results with your history.</figcaption>
    </figure>
  )
}
