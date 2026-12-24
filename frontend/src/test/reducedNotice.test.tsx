// PO-02: the page that a visitor sees says that emergency recognition is reduced, also before sign-in.
import { afterEach, expect, it, vi } from "vitest"
import { act, cleanup, screen } from "@testing-library/react"

afterEach(() => { cleanup(); vi.unstubAllGlobals(); vi.resetModules(); document.body.replaceChildren() })

async function open(notice: string, page: string) {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ authenticated: false, user: null }), { status: 200, headers: { "Content-Type": "application/json" } })))
  const r = document.createElement("div"); r.id = "root"; r.dataset.page = page; r.dataset.emergencyNotice = notice; document.body.append(r)
  await act(async () => { await import("@/main") })
}

it.each(["vita", "overview", "create-account"])("shows the server's warning on %s, signed out", async (page) => {
  await open("Emergency recognition is reduced on this server", page)
  expect(screen.getByRole("note").textContent).toContain("Emergency recognition is reduced")
})
it("shows nothing when every layer works", async () => {
  await open("", "vita")
  expect(screen.queryByTestId("emergency-reduced")).toBeNull()
})
