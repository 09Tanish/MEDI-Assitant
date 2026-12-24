const LINE = "border-b border-caution-foreground/30 bg-caution px-3 py-2 text-center text-xs font-medium text-caution-foreground"

/** Above every page, the sign-in page too. The server gives the texts: PO-02 when the emergency model is missing or cannot
 *  run, and in the research demonstration (tools/demo.py) that all data is invented. */
export function ReducedNotice() {
  const { emergencyNotice, demoNotice } = document.getElementById("root")?.dataset ?? {}
  return <>
    {emergencyNotice ? <p role="note" data-testid="emergency-reduced" className={LINE}>{emergencyNotice}</p> : null}
    {demoNotice ? <p role="note" data-testid="demo-notice" className={LINE}>{demoNotice}</p> : null}
  </>
}
