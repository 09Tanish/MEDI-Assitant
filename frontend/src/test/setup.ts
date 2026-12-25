import "@testing-library/jest-dom/vitest"
import { cleanup } from "@testing-library/react"
import { afterAll } from "vitest"

// jsdom lacks ResizeObserver, which Radix primitives (Switch) use for sizing.
class ResizeObserverStub { observe() {} unobserve() {} disconnect() {} }
globalThis.ResizeObserver ??= ResizeObserverStub as unknown as typeof ResizeObserver

// React may still have work queued when the last test of a file ends; without this it can run after jsdom is gone and fail the run.
afterAll(async () => { cleanup(); await new Promise((r) => setTimeout(r, 20)) })
