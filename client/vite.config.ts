import { defineConfig } from "vite";

// Dev: `npm run dev` proxies the API to the host (`uv run irsp serve`). Build: served by the host itself.
export default defineConfig({
  server: { port: 5173, proxy: { "/api": "http://127.0.0.1:8765" } },
  build: { outDir: "dist", assetsDir: "assets", chunkSizeWarningLimit: 1200 },
});
