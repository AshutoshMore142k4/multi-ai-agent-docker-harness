// Neon Function "live": hands the browser a sealed realtime query for one project's steps.
// The browser then subscribes to Neon Realtime and sees each agent step the moment it's saved.
import { createRealtime, rawSql } from "@neon/realtime/server";
import { Hono } from "hono";
import { cors } from "hono/cors";
import { createRemoteJWKSet, jwtVerify } from "jose";

type Step = { id: string; n: number; agent: string; tool: string; args: string; result: string };

const authBase = process.env.NEON_AUTH_BASE_URL!.replace(/\/+$/, "");
const jwks = createRemoteJWKSet(new URL(process.env.NEON_AUTH_JWKS_URL ?? `${authBase}/.well-known/jwks.json`));
const issuer = new URL(authBase).origin;
const realtime = createRealtime({
  secret: process.env.REALTIME_SECRET!,
  db: new URL(process.env.DATABASE_URL!).pathname.slice(1), // database name from the URL
});

const app = new Hono();
app.use("*", cors({ origin: process.env.APP_ORIGIN ?? "*", allowHeaders: ["Authorization", "Content-Type"] }));

app.post("/steps", async (c) => {
  const auth = c.req.header("authorization") ?? "";
  if (!auth.toLowerCase().startsWith("bearer ")) return c.text("Unauthorized", 401);
  let userId: string;
  try {
    const { payload } = await jwtVerify(auth.slice(7), jwks, { issuer });
    if (!payload.sub) return c.text("Unauthorized", 401);
    userId = payload.sub;
  } catch {
    return c.text("Unauthorized", 401);
  }

  const { projectId } = await c.req.json<{ projectId?: string }>();
  if (!projectId || !/^[0-9a-f-]{36}$/.test(projectId)) return c.text("Bad projectId", 400);

  // Authorization lives in the query: the join only returns steps of this user's project
  const query = rawSql<Step>(
    "SELECT steps.id, steps.n, steps.agent, steps.tool, steps.args, steps.result FROM steps " +
      "INNER JOIN projects ON projects.id = steps.project_id " +
      "WHERE projects.user_id = $1 AND steps.project_id = $2::uuid ORDER BY steps.n",
    [userId, projectId],
  );
  return c.json(await realtime.seal({ query }));
});

export default app;
