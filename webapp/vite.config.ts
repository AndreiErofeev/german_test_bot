/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// React + Vite Mini App / standalone-site bundle (design §4). Dev proxies
// /api to the FastAPI app (`uvicorn` on 127.0.0.1:8000); production is
// served by Caddy alongside the API (see ../Caddyfile).
//
// VITE_E2E_API_TARGET (issue #11 part B): the Playwright harness
// (playwright.config.ts) points this at its own backend instance on a
// separate port/fake bot token, so `npm run test:e2e` never collides with a
// real dev server already running on :8000. Unset for normal `npm run dev`.
const apiProxyTarget = process.env.VITE_E2E_API_TARGET || "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    // scripts/dev-telegram.sh serves the dev server through a Cloudflare
    // quick tunnel (Telegram only opens HTTPS Mini Apps); Vite rejects
    // unknown Host headers otherwise.
    allowedHosts: [".trycloudflare.com"],
    proxy: {
      "/api": apiProxyTarget,
      "/images": apiProxyTarget,
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/setupTests.ts"],
    globals: true,
    // e2e/ holds Playwright specs (npm run test:e2e), not Vitest ones -
    // exclude them so Vitest's default *.spec.ts glob doesn't try to run
    // them too.
    exclude: ["**/node_modules/**", "e2e/**"],
  },
});
