// Neon services for Forge. `neon deploy --env .env.local` provisions them and pulls their env vars.
import { defineConfig } from "@neon/config/v1";

export default defineConfig({
  auth: true, // Managed Better Auth: login for the UI, JWTs the backend verifies
  aiGateway: true, // the LLM: one credential, OpenAI-compatible
  buckets: {
    workspaces: {}, // private bucket for each project's zip
  },
  functions: {
    // DLC: seals the realtime query for the live step log (sealing needs the JS SDK)
    live: {
      name: "Forge live step log",
      source: "functions/live/src/index.ts",
      env: {
        // NEON_ prefix is reserved for Function env, so the secret is passed under another name.
        // Empty on the very first deploy; deploy a second time after env pull has written it.
        REALTIME_SECRET: { value: process.env.NEON_REALTIME_SECRET, required: false },
        APP_ORIGIN: process.env.APP_ORIGIN ?? "http://localhost:5173",
      },
    },
  },
  preview: {
    realtime: { allowedOrigins: [process.env.APP_ORIGIN ?? "http://localhost:5173"] },
  },
});
