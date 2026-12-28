// UX-11: no sentence is fixed in a page. A text that a person reads comes from src/i18n, so that it can be translated and
// reviewed. What counts: text between tags, and the attributes that are read out or shown. Symbols and numbers do not.
import { readdirSync, readFileSync } from "node:fs"
import path from "node:path"
import { parseAst } from "vite"
import { describe, expect, it } from "vitest"

const SRC = path.resolve(__dirname, "..")
const ATTRIBUTES = new Set(["title", "description", "detail", "footnote", "label", "placeholder", "alt", "aria-label", "eyebrow", "what", "emptyText", "note"])
const NAMES = /\b(PreventVital|VITA|Vital Score|Tele-MANAS|WHO|Hz|mg\/dL|mmHg|PDF|JSON|CSV)\b/g
// Files that still hold fixed text, with how many. The number may only go down; a file that is not named must have none.
const LEFT: Record<string, number> = JSON.parse(readFileSync(path.join(__dirname, "fixtures", "fixedText.json"), "utf-8"))

const files = (dir: string): string[] => readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
  e.isDirectory() ? (["test", "i18n"].includes(e.name) ? [] : files(path.join(dir, e.name))) : e.name.endsWith(".tsx") ? [path.join(dir, e.name)] : [])

type Node = { type: string; [k: string]: unknown }
const words = (s: unknown) => typeof s === "string" && /[A-Za-z]{2,}/.test(s.replace(/&\w+;/g, " ").replace(NAMES, " "))
/** The literal texts inside an expression that is shown: "a", cond ? "a" : "b", `a ${b}`. */
function shown(e: Node | null): string[] {
  if (!e) return []
  if (e.type === "Literal") return words(e.value) ? [String(e.value)] : []
  if (e.type === "TemplateLiteral") return (e.quasis as { value: { cooked: string } }[]).map((q) => q.value.cooked).filter(words)
  if (e.type === "ConditionalExpression") return [...shown(e.consequent as Node), ...shown(e.alternate as Node)]
  if (e.type === "LogicalExpression") return shown(e.right as Node)
  return []
}
export function fixedTexts(code: string): string[] {
  const out: string[] = []
  const walk = (n: unknown): void => {
    if (Array.isArray(n)) return n.forEach(walk)
    if (!n || typeof n !== "object") return
    const node = n as Node
    if (node.type === "JSXText" && words(node.value)) out.push(String(node.value).trim().replace(/\s+/g, " "))
    if (node.type === "JSXElement" || node.type === "JSXFragment") for (const c of node.children as Node[])
      if (c.type === "JSXExpressionContainer") out.push(...shown(c.expression as Node))
    if (node.type === "JSXAttribute" && ATTRIBUTES.has(String((node.name as Node).name))) {
      const v = node.value as Node | null
      out.push(...shown(v?.type === "JSXExpressionContainer" ? v.expression as Node : v))
    }
    Object.values(node).forEach(walk)
  }
  walk(parseAst(code, { lang: "tsx" } as never))
  return out
}

describe("texts of the interface", () => {
  it("finds what a person would read, and nothing else", () => {
    expect(fixedTexts(`const a = <p title="Two words" className="flex gap">Hello {x} · {ok ? "Yes please" : t("no")} <b>112</b></p>`).sort())
      .toEqual(["Hello", "Two words", "Yes please"])
  })
  it("no file has more fixed text than before", () => {
    const now = Object.fromEntries(files(SRC).map((f) => [path.relative(SRC, f).replaceAll("\\", "/"), fixedTexts(readFileSync(f, "utf-8"))]))
    if (process.env.FIXED_TEXT) console.log(JSON.stringify(Object.fromEntries(Object.entries(now).filter(([, v]) => v.length).map(([k, v]) => [k, process.env.FIXED_TEXT === "words" ? v : v.length])), null, 1))
    expect(Object.entries(now).filter(([f, v]) => v.length > (LEFT[f] ?? 0)).map(([f, v]) => [f, v.length, LEFT[f] ?? 0, v.slice(0, 5)])).toEqual([])
  })
})
