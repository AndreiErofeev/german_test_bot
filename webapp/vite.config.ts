/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// React + Vite Mini App / standalone-site bundle (design §4). Dev proxies
// /api to the FastAPI app (`uvicorn` on 127.0.0.1:8000); production is
// served by Caddy alongside the API (see ../Caddyfile).
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/images": "http://127.0.0.1:8000",
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/setupTests.ts"],
    globals: true,
  },
});
