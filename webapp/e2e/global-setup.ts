// Playwright global setup (issue #11, part B): runs once, before the
// webServer processes and tests start. Prepares the real Postgres DB
// (already running in Docker, see the prerequisites in package.json's
// test:e2e script) and mints a valid Telegram initData string for the
// smoke test's fixed fake user, signed with the same FAKE_BOT_TOKEN the
// e2e backend process is started with (playwright.config.ts's webServer).
//
// The initData is written to a JSON file rather than kept in memory:
// global setup runs in a separate process from the test workers, so specs
// read it back via e2e/auth.ts.
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const E2E_DIR = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(E2E_DIR, "../..");
export const AUTH_STATE_PATH = path.join(E2E_DIR, ".auth-state.json");

export default function globalSetup(): void {
  const python = path.join(REPO_ROOT, ".venv", "bin", "python");
  const initData = execFileSync(python, [path.join(E2E_DIR, "seed_e2e.py")], {
    cwd: REPO_ROOT,
    encoding: "utf-8",
  }).trim();

  if (!initData) {
    throw new Error("seed_e2e.py produced no initData on stdout");
  }

  mkdirSync(E2E_DIR, { recursive: true });
  writeFileSync(AUTH_STATE_PATH, JSON.stringify({ initData }), "utf-8");
}
