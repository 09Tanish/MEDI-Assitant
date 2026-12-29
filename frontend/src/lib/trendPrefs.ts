// Which test My Trends opens with (UX-04). Kept on this device only and holding test ids only: never a value, a date or a
// name of a person.
const LAST = "pv-trend-test", PINS = "pv-trend-pins"
const ID = /^[a-z0-9_]{1,64}$/
const read = (k: string) => { try { return localStorage.getItem(k) } catch { return null } }
const write = (k: string, v: string) => { try { localStorage.setItem(k, v) } catch { /* storage unavailable */ } }

export const lastTest = () => { const v = read(LAST); return v && ID.test(v) ? v : null }
export const rememberTest = (id: string) => write(LAST, id)
export const pinnedTests = () => (read(PINS) ?? "").split(",").filter((x) => ID.test(x))
export const savePinned = (ids: string[]) => write(PINS, ids.join(","))

/** The test last chosen, if it still has results; otherwise the one with the most comparable values. */
export function openingTest(tests: { test_id: string; comparable: number }[], last: string | null): string | null {
  if (tests.some((t) => t.test_id === last)) return last
  return tests.reduce<{ test_id: string; comparable: number } | null>((best, t) =>
    !best || t.comparable > best.comparable ? t : best, null)?.test_id ?? null
}

/** A test name can tell something about a person: the next person on this device must not see it. */
export function forgetTests() {
  for (const k of [LAST, PINS]) { try { localStorage.removeItem(k) } catch { /* storage unavailable */ } }
}
