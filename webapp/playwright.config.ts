import { defineConfig, devices } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

// Playwright smoke test (issue #11, part B) - the practice + exam flows
// against the REAL backend + a real (already-running, see package.json's
// test:e2e script and README) Postgres, no API mocking. See
// e2e/global-setup.ts (DB migrate/seed + initData minting) and
// e2e/fixtures.ts (Telegram WebApp shim injection).
//
// The backend here is started with a FIXED FAKE bot token (never the real
// BOT_TOKEN from .env) and ENV=prod, which is the existing switch (see
// backend/api/main.py's lifespan) that yields "API up, no Telegram polling":
// polling only ever starts when ENV=="dev".
const WEBAPP_ROOT = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(WEBAPP_ROOT, "..");
const PYTHON = path.join(REPO_ROOT, ".venv", "bin", "python");

// Same fixed fake token tests/miniapp_init_data.py signs initData with -
// duplicated here (rather than imported, this is a .ts file) so it's
// visible right next to where it's used; e2e/seed_e2e.py imports the real
// constant for the actual signing.
const FAKE_BOT_TOKEN = "111111:FAKE-TEST-TOKEN-NOT-A-REAL-BOT-TOKEN";

// Deliberately NOT the default dev port (8000) - avoids colliding with a
// real backend a developer might already have running locally. vite.config.ts's
// VITE_E2E_API_TARGET (set on the frontend webServer below) points the dev
// proxy here instead of its normal :8000 default.
const BACKEND_PORT = 8010;
const FRONTEND_PORT = 5173;

export default defineConfig({
  testDir: "./e2e",
  globalSetup: "./e2e/global-setup.ts",
  timeout: 60_000,
  workers: 1,
  fullyParallel: false, // both specs share the same e2e user/DB rows
  retries: 0,
  reporter: [["list"]],
  use: {
    // "localhost", not "127.0.0.1": Vite's dev server only binds the IPv6
    // loopback (::1) by default, which "localhost" resolves to but the
    // literal IPv4 address does not.
    baseURL: `http://localhost:${FRONTEND_PORT}`,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `${PYTHON} -m uvicorn backend.api.main:app --host 127.0.0.1 --port ${BACKEND_PORT}`,
      cwd: REPO_ROOT,
      url: `http://127.0.0.1:${BACKEND_PORT}/healthz`,
      reuseExistingServer: false,
      timeout: 30_000,
      env: {
        BOT_TOKEN: FAKE_BOT_TOKEN,
        ENV: "prod", // no Telegram polling (see comment above)
        WEBAPP_URL: "", // skip the chat-menu-button Bot API call at startup
        WEBHOOK_SECRET: "e2e-webhook-secret", // prod refuses the shipped default
        WEBHOOK_URL: "", // register no webhook
      },
    },
    {
      command: "npm run dev",
      cwd: WEBAPP_ROOT,
      url: `http://localhost:${FRONTEND_PORT}`,
      reuseExistingServer: false,
      timeout: 30_000,
      env: { VITE_E2E_API_TARGET: `http://127.0.0.1:${BACKEND_PORT}` },
    },
  ],
});
