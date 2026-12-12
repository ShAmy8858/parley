import "@/lib/zod";
import { z } from "zod";

/** Shapes of the API's /admin endpoints (api/app/admin/router.py). */

export const DaySchema = z.object({
  day: z.string(),
  conversations: z.number().int(),
  hot: z.number().int(),
  warm: z.number().int(),
  cold: z.number().int(),
});

export const SummarySchema = z.object({
  window_days: z.number().int(),
  conversations: z.number().int(),
  leads_with_phone: z.number().int(),
  confirmed: z.number().int(),
  tiers: z.object({ hot: z.number().int(), warm: z.number().int(), cold: z.number().int() }),
  handoffs: z.number().int(),
  outbox: z.record(z.string(), z.number().int()),
  crm_provider: z.string(),
  crm_label: z.string(),
  crm_fault: z.boolean(),
  llm: z.string(),
  alerts: z.string(),
  daily: z.array(DaySchema),
});

export const OutboxStatusSchema = z.enum(["pending", "in_flight", "done", "dead"]);

export const OutboxRowSchema = z.object({
  id: z.string(),
  kind: z.enum(["crm_sync", "handoff_alert"]),
  ref: z.string(),
  lead_name: z.string().nullable(),
  status: OutboxStatusSchema,
  attempts: z.number().int(),
  max_attempts: z.number().int(),
  next_attempt_at: z.string().nullable(),
  last_error: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
  completed_at: z.string().nullable(),
});

export const OutboxPageSchema = z.object({
  items: z.array(OutboxRowSchema),
  next_cursor: z.string().nullable(),
});

export const HandoffRowSchema = z.object({
  id: z.string(),
  ref: z.string(),
  reason: z.string(),
  summary: z.string(),
  name: z.string().nullable(),
  phone: z.string().nullable(),
  created_at: z.string(),
});

export const LeadRowSchema = z.object({
  ref: z.string(),
  name: z.string().nullable(),
  phone: z.string().nullable(),
  city: z.string().nullable(),
  score: z.number().int().nullable(),
  tier: z.enum(["hot", "warm", "cold"]).nullable(),
  status: z.string(),
  channel: z.string(),
  updated_at: z.string(),
});

export const DrainResultSchema = z.object({
  claimed: z.number().int(),
  done: z.number().int(),
  retrying: z.number().int(),
  dead: z.number().int(),
  purged: z.number().int(),
});

export const FaultStateSchema = z.object({ crm_down: z.boolean() });

export type Day = z.infer<typeof DaySchema>;
export type Summary = z.infer<typeof SummarySchema>;
export type OutboxRow = z.infer<typeof OutboxRowSchema>;
export type OutboxStatus = z.infer<typeof OutboxStatusSchema>;
export type HandoffRow = z.infer<typeof HandoffRowSchema>;
export type LeadRow = z.infer<typeof LeadRowSchema>;
export type DrainResult = z.infer<typeof DrainResultSchema>;
