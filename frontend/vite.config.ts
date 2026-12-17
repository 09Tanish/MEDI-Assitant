import path from "node:path"
import react from "@vitejs/plugin-react"
import tailwindcss from "@tailwindcss/vite"
import { defineConfig } from "vite"

// Built into ../static/app and served by Flask (same origin, CSP script-src/style-src 'self': no inline code).
export default defineConfig({
  base: "/static/app/",
  plugins: [react(), tailwindcss()],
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
