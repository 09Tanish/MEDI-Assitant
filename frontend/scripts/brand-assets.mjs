// Installs the supplied PreventVital logo files UNCHANGED (no redrawing, recolouring or re-proportioning).
//
//   node scripts/brand-assets.mjs <dir>                      (output of tools/derive_brand_assets.py: recommended)
//   node scripts/brand-assets.mjs <full-logo.svg|png|webp> [<symbol file>]
//
// <dir> holds preventvital-logo.png (stacked logo), preventvital-symbol.png (heart-and-DNA mark),
// preventvital-wordmark.png, preventvital-favicon.png, preventvital-logo-original.* and derivation.json.
// Files are copied to public/brand/ (served as /static/app/brand/ after build) and, for the Flask pages and the
// favicon, to ../static/brand/. src/brand/manifest.json records which files exist.
import { copyFileSync, existsSync, mkdirSync, readdirSync, statSync, writeFileSync } from "node:fs"
import { basename, extname, resolve } from "node:path"

const args = process.argv.slice(2)
const usage = () => {
  console.error("usage: node scripts/brand-assets.mjs <derived dir> | <full-logo file> [<symbol file>]")
  process.exit(2)
}
if (!args[0] || !existsSync(args[0])) usage()

const here = new URL("..", import.meta.url).pathname
const pub = resolve(here, "public/brand")
const flask = resolve(here, "../static/brand")
mkdirSync(pub, { recursive: true })
mkdirSync(flask, { recursive: true })
const install = (from, name, toFlask = true) => {
  copyFileSync(from, resolve(pub, name))
  if (toFlask) copyFileSync(from, resolve(flask, name))
  return "brand/" + name
}

const manifest = { logo_supplied: true, note: "", full: null, symbol: null, wordmark: null, original: null }
if (statSync(args[0]).isDirectory()) {
  const dir = args[0]
  const has = (n) => existsSync(resolve(dir, n))
  for (const n of ["preventvital-logo.png", "preventvital-symbol.png"]) if (!has(n)) usage()
  manifest.full = install(resolve(dir, "preventvital-logo.png"), "preventvital-logo.png")
  manifest.symbol = install(resolve(dir, "preventvital-symbol.png"), "preventvital-symbol.png")
  if (has("preventvital-wordmark.png"))
    manifest.wordmark = install(resolve(dir, "preventvital-wordmark.png"), "preventvital-wordmark.png", false)
  if (has("preventvital-favicon.png")) install(resolve(dir, "preventvital-favicon.png"), "preventvital-favicon.png")
  const original = readdirSync(dir).find((n) => n.startsWith("preventvital-logo-original."))
  if (original) manifest.original = install(resolve(dir, original), original, false)
  if (has("derivation.json")) install(resolve(dir, "derivation.json"), "derivation.json", false)
  manifest.note = "Supplied stacked logo, split at the blank band between symbol and wordmark, white background " +
    "unmixed to transparency and scaled uniformly by tools/derive_brand_assets.py. Not redrawn or recoloured. " +
    "See brand/derivation.json."
} else {
  const [full, symbol] = args
  const ok = (f) => [".svg", ".png", ".webp"].includes(extname(f).toLowerCase())
  if (!ok(full) || (symbol && !ok(symbol))) {
    console.error("Logo files must be SVG, PNG or WebP.")
    process.exit(2)
  }
  manifest.full = install(full, "preventvital-logo" + extname(full).toLowerCase())
  if (symbol) manifest.symbol = install(symbol, "preventvital-symbol" + extname(symbol).toLowerCase())
  manifest.note = `Installed from ${basename(full)}${symbol ? " and " + basename(symbol) : ""} without modification.`
}
writeFileSync(resolve(here, "src/brand/manifest.json"), JSON.stringify(manifest, null, 2) + "\n")
console.log("Installed. Rebuild with `npm run build`.")
