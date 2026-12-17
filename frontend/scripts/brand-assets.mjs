// Installs the supplied PreventVital logo files UNCHANGED (no redrawing, recolouring or re-proportioning).
//   node scripts/brand-assets.mjs <full-logo.svg|png> [<symbol.svg|png>]
// Copies them to public/brand/ (served as /static/app/brand/ after build), sets src/brand/manifest.json, and
// copies the symbol (or the full logo) to ../static/brand/ for the Flask pages and the favicon link.
// Browsers scale SVG for every size (sidebar, auth, mobile, loading). For a raster logo, supply a large PNG; the
// interface constrains it with CSS by height only, so its proportions are preserved.
import { copyFileSync, mkdirSync, writeFileSync, existsSync } from "node:fs"
import { basename, extname, resolve } from "node:path"

const [full, symbol] = process.argv.slice(2)
if (!full || !existsSync(full)) {
  console.error("usage: node scripts/brand-assets.mjs <full-logo file> [<symbol file>]")
  process.exit(2)
}
const ok = (f) => [".svg", ".png", ".webp"].includes(extname(f).toLowerCase())
if (!ok(full) || (symbol && !ok(symbol))) {
  console.error("Logo files must be SVG, PNG or WebP.")
  process.exit(2)
}
const here = new URL("..", import.meta.url).pathname
const pub = resolve(here, "public/brand")
const flask = resolve(here, "../static/brand")
mkdirSync(pub, { recursive: true })
mkdirSync(flask, { recursive: true })
const fullName = "preventvital-logo" + extname(full).toLowerCase()
copyFileSync(full, resolve(pub, fullName))
copyFileSync(full, resolve(flask, fullName))
let symName = null
if (symbol) {
  symName = "preventvital-symbol" + extname(symbol).toLowerCase()
  copyFileSync(symbol, resolve(pub, symName))
  copyFileSync(symbol, resolve(flask, symName))
}
writeFileSync(resolve(here, "src/brand/manifest.json"), JSON.stringify({
  logo_supplied: true,
  note: `Installed from ${basename(full)}${symbol ? " and " + basename(symbol) : ""} without modification.`,
  full: "brand/" + fullName,
  symbol: symName ? "brand/" + symName : null,
}, null, 2) + "\n")
console.log("Installed. Rebuild with `npm run build`.")
