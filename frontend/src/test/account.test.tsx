// Audit package 2: account pages. All accounts are SYNTHETIC.
import { afterEach, describe, expect, it, vi } from "vitest"
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react"
import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { App } from "@/App"
import { AccountSecurity } from "@/components/AccountSecurity"
import { ThemeProvider } from "@/lib/theme"
import { TooltipProvider } from "@/components/ui/tooltip"

type Reply = { status?: number; body: unknown }
const sent: { url: string; body: Record<string, unknown> }[] = []
/** `routes`: path after /api/v1 -> reply, or a function of the request body. */
function serve(routes: Record<string, Reply | ((b: Record<string, unknown>) => Reply)>) {
  sent.length = 0
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace("/api/v1", "")
    const body = init?.body ? JSON.parse(String(init.body)) : {}
    if (init?.method !== "GET") sent.push({ url: path, body })
    const r = routes[path] ?? { body: { csrf_token: "t" } }
    const { status = 200, body: out } = typeof r === "function" ? r(body) : r
    return new Response(JSON.stringify(out), { status })
  }))
}
const client = () => new QueryClient({ defaultOptions: { queries: { retry: false } } })
const open = (page: string) => render(<QueryClientProvider client={client()}><ThemeProvider><TooltipProvider><App page={page} /></TooltipProvider></ThemeProvider></QueryClientProvider>)
const nobody = { body: { signed_in: false, user: null, second_factor: null } }
const type = (label: string | RegExp, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } })
const press = (name: string | RegExp) => fireEvent.click(screen.getByRole("button", { name }))

afterEach(() => { cleanup(); vi.unstubAllGlobals(); window.location.hash = "" })

describe("Password recovery and registration", () => {
  it("offers both from the sign-in page and sends only email and password", async () => {
    serve({ "/auth/me": nobody, "/auth/login": { status: 401, body: { error: "Invalid email or password.", code: "invalid_credentials" } } })
    open("overview")
    expect((await screen.findByRole("link", { name: "Forgot password?" })).getAttribute("href")).toBe("/account/forgot-password")
    expect(screen.getByRole("link", { name: "Create an account" }).getAttribute("href")).toBe("/account/create")
    type("Email", "a@example.test"); type("Password", "x"); press("Sign in")
    expect((await screen.findByRole("alert")).textContent).toBe("Invalid email or password.")
  })

  it.each([["forgot-password", "/auth/password/reset-request"], ["create-account", "/auth/register"]])("%s says nothing about the address", async (page, path) => {
    serve({ "/auth/me": nobody, [path]: { status: 202, body: { message: "generic" } } })
    open(page)
    await screen.findByLabelText("Email")
    type("Email", "a@example.test"); press("Send me a link")
    expect(await screen.findByRole("heading", { name: "Check your email" })).toBeTruthy()
    expect(sent.at(-1)).toEqual({ url: path, body: { email: "a@example.test" } })
    expect(document.body.textContent).not.toMatch(/no account|does not exist|already exists/i)
  })

  it("takes the token out of the address bar and uses it", async () => {
    serve({ "/auth/me": nobody, "/auth/password/reset": { body: { reset: true, second_factor_needed: true } } })
    window.location.hash = "#token=SYNTHETIC-TOKEN"
    open("reset-password")
    await screen.findByLabelText("New password")
    expect(window.location.hash).toBe("")
    expect(screen.queryByLabelText("Reset code")).toBeNull()
    type("New password", "a long new password"); press("Change password")
    expect(await screen.findByRole("heading", { name: "Password changed" })).toBeTruthy()
    expect(sent.at(-1)!.body).toEqual({ token: "SYNTHETIC-TOKEN", new_password: "a long new password" })
    expect(document.body.textContent).toContain("You need a code from it as before")
  })

  it("notices a link that is pasted while the page is open", async () => {
    serve({ "/auth/me": nobody })
    open("confirm-account")
    await screen.findByRole("heading", { name: /Open the link|Choose your password/ })
    window.location.hash = "#token=PASTED-TOKEN"
    window.dispatchEvent(new HashChangeEvent("hashchange"))
    expect(await screen.findByRole("heading", { name: "Choose your password" })).toBeTruthy()
    expect(window.location.hash).toBe("")
  })

  it("lets a person see what they type", async () => {
    serve({ "/auth/me": nobody })
    open("overview")
    const field = await screen.findByLabelText("Password") as HTMLInputElement
    expect(field.type).toBe("password")
    press("Show password")
    expect(field.type).toBe("text")
  })
})

describe("Second step for staff", () => {
  it("is shown on every private page until the code is given", async () => {
    let done = false
    serve({ "/auth/me": () => ({ body: done ? nobody.body : { signed_in: false, user: null, second_factor: "verify" } }),
      "/auth/second-factor/verify": (b) => { if (b.code !== "123456") return { status: 400, body: { error: "This code is not right." } }; done = true; return { body: {} } } })
    open("workspace")
    await screen.findByRole("heading", { name: "Second sign-in step" })
    type(/Code from your authenticator app/, "000000"); press("Continue")
    expect((await screen.findByRole("alert")).textContent).toBe("This code is not right.")
    type(/Code from your authenticator app/, "123456"); press("Continue")
    await waitFor(() => expect(screen.queryByRole("heading", { name: "Second sign-in step" })).toBeNull())
  })

  it("accepts a recovery code in its own field", async () => {
    serve({ "/auth/me": { body: { signed_in: false, user: null, second_factor: "verify" } } })
    open("overview")
    fireEvent.click(await screen.findByRole("button", { name: "Use a recovery code" }))
    type("Recovery code", "AAAA-BBBB"); press("Continue")
    await waitFor(() => expect(sent.at(-1)!.body).toEqual({ recovery_code: "AAAA-BBBB" }))
  })

  it("keeps the recovery codes on the screen until they are saved", async () => {
    let signedIn = false
    serve({ "/auth/me": () => ({ body: signedIn ? nobody.body : { signed_in: false, user: null, second_factor: "setup" } }),
      "/auth/second-factor/setup": { body: { secret: "ABCDEFGH", uri: "otpauth://x", qr_png: "data:image/png;base64,AA" } },
      "/auth/second-factor/setup/confirm": () => { signedIn = true; return { body: { recovery_codes: ["CODE-ONE", "CODE-TWO"] } } } })
    open("overview")
    await screen.findByLabelText("Setup code")
    type("Setup code", "SETUP-CODE"); press("Continue")
    expect(await screen.findByText("ABCD EFGH")).toBeTruthy()
    expect(screen.getByRole("img", { name: /QR code/ })).toBeTruthy()
    type("First code from the app", "123456"); press("Finish")
    expect(await screen.findByText("CODE-ONE")).toBeTruthy()
    expect(sent.at(-1)!.body).toEqual({ setup_code: "SETUP-CODE", code: "123456" })
    press("I have saved these codes")
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy()
  })
})

describe("Settings", () => {
  const show = (roles: string[], say = vi.fn()) => { render(<QueryClientProvider client={client()}>
    <AccountSecurity user={{ id: "1", email: "a@example.test", roles }} say={say} /></QueryClientProvider>); return say }

  it("changes the password and signs other devices out", async () => {
    serve({ "/auth/sessions/revoke-others": { body: { ended: 1 } } })
    const say = show(["patient"])
    type("Current password", "old"); type("New password", "a long new password"); press("Change password")
    await waitFor(() => expect(say).toHaveBeenCalledWith("Password changed. Other devices were signed out."))
    press("Sign out other devices")
    await waitFor(() => expect(say).toHaveBeenCalledWith("Signed out on 1 other device."))
    expect(screen.queryByText("Second sign-in step")).toBeNull()
  })

  it("asks staff for a new code before the recovery codes change", async () => {
    let fresh = false
    serve({ "/auth/second-factor": () => ({ body: { confirmed_recently: fresh, recovery_codes_left: 2 } }),
      "/auth/second-factor/verify": () => { fresh = true; return { body: {} } },
      "/auth/second-factor/recovery-codes": { body: { recovery_codes: ["NEW-CODE"] } } })
    show(["admin"])
    fireEvent.click(await screen.findByRole("button", { name: "New recovery codes" }))
    await screen.findByText("Confirm this with a new code first.")
    type(/Code from your authenticator app/, "123456"); press("Confirm")
    fireEvent.click(await screen.findByRole("button", { name: "Make new codes" }))
    expect(await screen.findByText("NEW-CODE")).toBeTruthy()
  })
})
