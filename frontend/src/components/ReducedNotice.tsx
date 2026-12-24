/** PO-02: above every page, the sign-in page too. The server gives the text when the emergency model is missing or cannot run. */
export function ReducedNotice() {
  const text = document.getElementById("root")?.dataset.emergencyNotice
  return text ? <p role="note" data-testid="emergency-reduced" className="border-b border-caution-foreground/30 bg-caution px-3 py-2
    text-center text-xs font-medium text-caution-foreground">{text}</p> : null
}
