import { serve } from "@hono/node-server";
import app from "../functions/live/src/index.ts";
serve({ fetch: app.fetch, port: 5003 });
console.log("function on 5003");
