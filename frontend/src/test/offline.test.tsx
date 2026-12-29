// UX-09: without a connection the open page stays, with 112 and 14416, and says why.
import { act, fireEvent, render, screen } from "@testing-library/react"
import { afterEach, expect, it, vi } from "vitest"
import { OfflineNotice } from "@/components/OfflineNotice"

const set = (on: boolean) => { vi.spyOn(navigator, "onLine", "get").mockReturnValue(on); act(() => { window.dispatchEvent(new Event(on ? "online" : "offline")) }) }
afterEach(() => vi.restoreAllMocks())

it("a link to another page waits for the connection; a call does not", () => {
  render(<><OfflineNotice /><a href="/labs">Reports</a><a href="tel:112">Call</a><a href="#x">Part</a></>)
  expect(screen.queryByRole("alert")).toBeNull()
  set(false)
  const box = screen.getByRole("alert")
  expect([...box.querySelectorAll("a")].map((a) => a.getAttribute("href"))).toEqual(["tel:112", "tel:14416"])
  expect(fireEvent.click(screen.getByText("Reports"))).toBe(false)          // prevented
  expect(document.activeElement).toBe(box)
  expect(fireEvent.click(screen.getByText("Call"))).toBe(true)
  expect(fireEvent.click(screen.getByText("Part"))).toBe(true)
  set(true)
  expect(screen.queryByRole("alert")).toBeNull()
  expect(fireEvent.click(screen.getByText("Reports"))).toBe(true)
})
