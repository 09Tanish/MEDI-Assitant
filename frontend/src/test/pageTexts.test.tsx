// UX-11: how the texts of a page are chosen (src/i18n/page.tsx). SYNTHETIC words.
import { render, screen } from "@testing-library/react"
import { expect, it } from "vitest"
import { area, pageText, useTexts } from "@/i18n/page"

const syn = area("syn", { hello: "Hello {name}", more: "Read {link} first." }, { risk: "SYNTHETIC medical sentence" })
const tables = { hi: { syn: { hello: { text: "नमस्ते {name}", state: "draft" as const }, risk: { text: "?", state: "draft" as const } } } }

it("a medical text that nobody approved is never shown in another language", () => {
  expect(pageText(syn, "hello", "hi", tables)).toEqual({ text: "नमस्ते {name}", lang: "hi" })
  expect(pageText(syn, "risk", "hi", tables)).toEqual({ text: "SYNTHETIC medical sentence", lang: "en" })
  expect(pageText(syn, "risk", "hi", { hi: { syn: { risk: { text: "ok", state: "approved" } } } }).lang).toBe("hi")
  expect(pageText(syn, "more", "hi", tables).lang).toBe("en")
})
it("values and links go into the sentence", () => {
  function P() { const { t, rich } = useTexts(syn); return <><h1>{t("hello", { name: "A" })}</h1><p>{rich("more", { link: <a href="/x">this</a> })}</p></> }
  render(<P />)
  expect(screen.getByRole("heading").textContent).toBe("Hello A")
  expect(screen.getByText(/Read/).textContent).toBe("Read this first.")
  expect(screen.getByRole("link").getAttribute("href")).toBe("/x")
})
