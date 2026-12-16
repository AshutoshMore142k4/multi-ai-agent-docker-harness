import { createAuthClient } from "@neon/auth";

const API = import.meta.env.VITE_API_URL as string;
const AUTH_URL = import.meta.env.VITE_NEON_AUTH_URL as string;
export const LIVE_URL = import.meta.env.VITE_LIVE_URL as string;
export const REALTIME_URL = import.meta.env.VITE_NEON_REALTIME_URL as string;

// No auth URL = local dev mode (backend runs with FORGE_DEV_NO_AUTH=1)
export const authClient = AUTH_URL ? createAuthClient(AUTH_URL) : null;

export type Step = { id: string | number; n: number; agent: string; tool: string; args: string; result: string };
export type Status = "queued" | "running" | "done" | "needs_review" | "failed" | "cancelled" | "budget_exceeded";
export type Project = {
  id: string;
  prompt: string;
  status: Status;
  answer?: string | null;
  steps?: Step[];
  tokens?: number;
  revisions?: number;
};

export const isActive = (status: Status) => status === "queued" || status === "running";

export async function getToken(): Promise<string | null> {
  if (!authClient) return null;
  const { data } = await authClient.token();
  return data?.token ?? null;
}

async function call<T>(base: string, path: string, init: RequestInit = {}): Promise<T> {
  const token = await getToken();
  const res = await fetch(base + path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  if (!res.ok) {
    const body = await res.text();
    let message = body;
    try {
      const { detail } = JSON.parse(body) as { detail?: string | { msg: string }[] };
      if (detail) message = typeof detail === "string" ? detail : detail.map((d) => d.msg).join("; ");
    } catch {
      // not JSON: show it as it is
    }
    throw new Error(message || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  create: (prompt: string) =>
    call<{ id: string }>(API, "/projects", { method: "POST", body: JSON.stringify({ prompt }) }),
  list: () => call<Project[]>(API, "/projects"),
  get: (id: string) => call<Project>(API, `/projects/${id}`),
  cancel: (id: string) => call<{ cancelling: boolean }>(API, `/projects/${id}/cancel`, { method: "POST" }),
  download: (id: string) => call<{ url: string }>(API, `/projects/${id}/download`),
  // Ask the Neon Function for a sealed realtime query of this project's steps
  sealSteps: (projectId: string) =>
    call<unknown>(LIVE_URL, "/steps", { method: "POST", body: JSON.stringify({ projectId }) }),
};
