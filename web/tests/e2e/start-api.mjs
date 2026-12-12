// Starts the API for the end-to-end run: a fresh SQLite file, migrated, then uvicorn.
// Playwright passes the environment (see playwright.config.ts) and stops the process.
import { spawn, spawnSync } from "node:child_process";
import { rmSync } from "node:fs";
import { fileURLToPath } from "node:url";

const apiDir = fileURLToPath(new URL("../../../api/", import.meta.url));
const shell = process.platform === "win32";
const port = process.env.E2E_API_PORT ?? "8010";

for (const suffix of ["", "-wal", "-shm"]) rmSync(`${apiDir}e2e.db${suffix}`, { force: true });

const migrate = spawnSync("uv", ["run", "python", "-m", "alembic", "upgrade", "head"], {
  cwd: apiDir,
  stdio: "inherit",
  shell,
});
if (migrate.status !== 0) process.exit(migrate.status ?? 1);

const server = spawn("uv", ["run", "python", "-m", "uvicorn", "app.asgi:app", "--port", port], {
  cwd: apiDir,
  stdio: "inherit",
  shell,
});
for (const signal of ["SIGINT", "SIGTERM"]) process.on(signal, () => server.kill(signal));
server.on("exit", (code) => process.exit(code ?? 0));
