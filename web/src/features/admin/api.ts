import "server-only";

import type { z } from "zod";

import { serverEnv } from "@/config/server-env";
import {
  DrainResultSchema,
  FaultStateSchema,
  HandoffRowSchema,
  LeadRowSchema,
  OutboxPageSchema,
  OutboxRowSchema,
  SummarySchema,
} from "@/features/admin/schema";

export type AdminResult<T> = { ok: true; data: T } | { ok: false; status: number | null; message: string };

const TIMEOUT_MS = 20_000;

/** Call an /admin endpoint with the owner token. The token stays on the server. */
async function adminFetch<S extends z.ZodType>(
  path: string,
  schema: S,
  init: { method?: "GET" | "POST"; body?: unknown } = {},
): Promise<AdminResult<z.infer<S>>> {
  if (!serverEnv.adminToken) {
    return { ok: false, status: null, message: "ADMIN_TOKEN is not set for the web app." };
  }
  let response: Response;
  try {
    response = await fetch(`${serverEnv.apiUrl}${path}`, {
      method: init.method ?? "GET",
      headers: {
        Authorization: `Bearer ${serverEnv.adminToken}`,
        ...(init.body === undefined ? {} : { "Content-Type": "application/json" }),
      },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    return { ok: false, status: null, message: "The API did not answer. It may be waking up: reload in a minute." };
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message =
      typeof body === "object" && body !== null && "error" in body
        ? String((body as { error: { message?: unknown } }).error.message ?? "")
        : "";
    return { ok: false, status: response.status, message: message || `The API answered ${response.status}.` };
  }
  const parsed = schema.safeParse(body);
  if (!parsed.success) {
    return { ok: false, status: response.status, message: "The API answered in a shape this page does not know." };
  }
  return { ok: true, data: parsed.data };
}

export const adminApi = {
  summary: (days: number) => adminFetch(`/admin/summary?days=${days}`, SummarySchema),
  outbox: (params: { status?: string; limit?: number; cursor?: string }) => {
    const query = new URLSearchParams();
    if (params.status) query.set("status", params.status);
    query.set("limit", String(params.limit ?? 20));
    if (params.cursor) query.set("cursor", params.cursor);
    return adminFetch(`/admin/outbox?${query}`, OutboxPageSchema);
  },
  handoffs: (limit = 10) => adminFetch(`/admin/handoffs?limit=${limit}`, HandoffRowSchema.array()),
  leads: (limit = 15) => adminFetch(`/admin/leads?limit=${limit}`, LeadRowSchema.array()),
  retry: (id: string) => adminFetch(`/admin/outbox/${encodeURIComponent(id)}/retry`, OutboxRowSchema, { method: "POST" }),
  drain: () => adminFetch("/admin/outbox/drain", DrainResultSchema, { method: "POST" }),
  setCrmFault: (enabled: boolean) =>
    adminFetch("/admin/faults/crm", FaultStateSchema, { method: "POST", body: { enabled } }),
};
