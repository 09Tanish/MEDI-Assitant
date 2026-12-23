import path from "node:path"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"
import { defineConfig } from "vite"

// The illustration registry keeps provenance fields (download address, checksums) that the interface never shows. They
// stay in the repository file and are left out of the bundle, which makes that chunk about a third smaller.
const DROP = new Set(["download_url", "original_sha256", "modified_sha256", "modification_permitted"])
const slimRegistry = {
  name: "slim-illustration-registry", enforce: "pre" as const,
  transform(code: string, id: string) {
    if (!id.endsWith("/illustrations/registry.json")) return null
    const { assets } = JSON.parse(code) as { assets: Record<string, unknown>[] }
    return { code: JSON.stringify({ assets: assets.map((a) => Object.fromEntries(Object.entries(a).filter(([k]) => !DROP.has(k)))) }), map: null }
  },
}

// Built into ../static/app and served by Flask (same origin, CSP script-src/style-src 'self': no inline code).
export default defineConfig({
  base: "/static/app/",
  plugins: [slimRegistry, react(), tailwindcss()],
  resolve: { alias: { "@": path.resolve(__dirname, "src") } },
  build: {
    outDir: "../static/app",
    emptyOutDir: true,
    manifest: true,
    sourcemap: false,
    assetsInlineLimit: 0, // fonts and images as files (CSP font-src 'self'; no data: fonts)
    rollupOptions: { input: path.resolve(__dirname, "index.html") },
  },
  server: { proxy: { "/api": "http://127.0.0.1:5000", "/static": "http://127.0.0.1:5000" } },
  test: { environment: "jsdom", setupFiles: ["./src/test/setup.ts"], css: false },
})
