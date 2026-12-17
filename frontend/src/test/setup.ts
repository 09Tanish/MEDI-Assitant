import "@testing-library/jest-dom/vitest"

// jsdom lacks ResizeObserver, which Radix primitives (Switch) use for sizing.
class ResizeObserverStub { observe() {} unobserve() {} disconnect() {} }
globalThis.ResizeObserver ??= ResizeObserverStub as unknown as typeof ResizeObserver
