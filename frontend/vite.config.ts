import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig, loadEnv } from "vite";

const root = fileURLToPath(new URL("..", import.meta.url)); // project root, where neon writes .env.local

export default defineConfig(({ mode }) => {
  const env = { ...process.env, ...loadEnv(mode, root, "") };
  // Only public URLs reach the browser. Secrets (tokens, NEON_REALTIME_SECRET) never do.
  const liveUrl =
    env.VITE_LIVE_URL ||
    (env.NEON_BRANCH_ID && env.NEON_FUNCTION_HOST_SUFFIX
      ? `https://${env.NEON_BRANCH_ID}-live${env.NEON_FUNCTION_HOST_SUFFIX}`
      : "");
  const pub = {
    VITE_API_URL: env.VITE_API_URL || "http://localhost:8000",
    VITE_NEON_AUTH_URL: env.VITE_NEON_AUTH_URL || env.NEON_AUTH_BASE_URL || "",
    VITE_NEON_REALTIME_URL: env.VITE_NEON_REALTIME_URL || env.NEON_REALTIME_URL || "",
    VITE_LIVE_URL: liveUrl,
  };
  return {
    root: fileURLToPath(new URL(".", import.meta.url)),
    plugins: [react()],
    define: Object.fromEntries(
      Object.entries(pub).map(([k, v]) => [`import.meta.env.${k}`, JSON.stringify(v)]),
    ),
    build: { outDir: "../dist", emptyOutDir: true },
  };
});
