// WCAG 2.2 contrast check for the PreventVital design tokens (Phase 10). Fails (exit 1) if any pair used for text or
// essential UI is below its required ratio. Pairs and tokens mirror src/styles/tokens.css.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const css = readFileSync(fileURLToPath(new URL("../src/styles/tokens.css", import.meta.url)), "utf8");
function block(sel) {
  const m = css.match(new RegExp(sel.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*\\{([^}]*)\\}"));
  const out = {};
  for (const [, k, v] of m[1].matchAll(/--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)) out[k] = v;
  return out;
}
const lum = (hex) => {
  const c = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
export const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };

// [foreground, background, minimum, use]
const PAIRS = [
  ["foreground", "background", 4.5, "body text"], ["foreground", "card", 4.5, "text on cards"],
  ["muted-foreground", "background", 4.5, "secondary text"], ["muted-foreground", "card", 4.5, "secondary text on cards"],
  ["primary-foreground", "primary", 4.5, "primary button label"], ["primary", "card", 4.5, "links / primary text"],
  ["primary", "background", 4.5, "links on page"], ["accent-foreground", "accent", 4.5, "selected nav item"],
  ["secondary-foreground", "secondary", 4.5, "secondary button"], ["ring", "background", 3, "focus ring (non-text)"],
  ["border-strong", "card", 3, "input borders (non-text)"],
  ["emergency-foreground", "emergency", 4.5, "emergency panel text"], ["primary-foreground-light", "destructive", 4.5, "destructive button label (white)"], ["emergency-strong", "card", 4.5, "emergency text on card"], ["emergency-strong", "emergency-soft", 4.5, "emergency heading on panel"], ["foreground", "emergency-soft", 4.5, "body text on emergency panel"],
  ["caution-foreground", "caution", 4.5, "caution panel text"], ["info-foreground", "info", 4.5, "information panel text"],
  ["brand-blue", "card", 4.5, "royal blue text"],
  ["status-within", "status-within-soft", 4.5, "within-range badge text"], ["status-within", "card", 4.5, "within text on card"],
  ["status-outside", "status-outside-soft", 4.5, "outside-range badge text"], ["status-outside", "card", 4.5, "outside text on card"],
  ["status-critical", "status-critical-soft", 4.5, "critical badge text"], ["status-critical", "card", 4.5, "critical text on card"],
  ["status-info", "status-info-soft", 4.5, "educational badge text"], ["status-info", "card", 4.5, "info text on card"],
  ["status-missing", "status-missing-soft", 4.5, "missing badge text"], ["status-missing", "card", 4.5, "missing text on card"],
  ["status-within-fill", "card", 3, "chart mark: within (non-text)"], ["status-outside-fill", "card", 3, "chart mark: outside (non-text)"],
  ["status-missing-fill", "card", 3, "chart mark: unavailable (non-text)"], ["status-info-fill", "card", 3, "chart mark: info (non-text)"],
  ["chart-1", "card", 3, "chart series 1 (non-text)"], ["chart-2", "card", 3, "chart series 2 (non-text)"],
  ["foreground", "brand-lavender", 4.5, "text on lavender panel"], ["foreground", "brand-pale-blue", 4.5, "text on pale-blue panel"],
  ["muted-foreground", "brand-lavender", 4.5, "secondary text on lavender"], ["muted-foreground", "brand-pale-blue", 4.5, "secondary text on pale blue"], ["brand-magenta-text", "card", 4.5, "magenta used as text"],
];
let failed = 0;
for (const theme of [":root", ".dark"]) {
  const t = { ...block(":root"), ...(theme === ".dark" ? block(".dark") : {}), "primary-foreground-light": "#FFFFFF" };
  for (const [fg, bg, min, use] of PAIRS) {
    if (!t[fg] || !t[bg]) { console.log(`${theme} MISSING ${fg}/${bg}`); failed++; continue; }
    const r = ratio(t[fg], t[bg]);
    const ok = r >= min;
    if (!ok) failed++;
    console.log(`${ok ? "pass" : "FAIL"} ${theme.padEnd(6)} ${fg} ${t[fg]} on ${bg} ${t[bg]}  ${r.toFixed(2)}:1 (min ${min}) ${use}`);
  }
}
// Brand colours as text on white, reported for the guidelines (not all are used as text).
for (const [n, h] of Object.entries({ purple: "#7025B5", blue: "#075BD5", magenta: "#EC289C", cyan: "#00BDE8" }))
  console.log(`info   ${n} ${h} on #FFFFFF ${ratio(h, "#FFFFFF").toFixed(2)}:1, on #101828 ${ratio(h, "#101828").toFixed(2)}:1`);
process.exit(failed ? 1 : 0);
