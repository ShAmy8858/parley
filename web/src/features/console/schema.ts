import "@/lib/zod";
import { z } from "zod";

/** Shapes the API sends (api/app/dialogue/views.py and api/app/channels/web.py). */

export const SourceSchema = z.object({
  message_id: z.string(),
  quote: z.string(),
  start: z.number().int(),
  end: z.number().int(),
});

export const FieldSchema = z.object({
  name: z.string(),
  label: z.string(),
  value: z.union([z.string(), z.number()]).nullable(),
  display: z.string().nullable(),
  source: SourceSchema.nullable(),
});

export const EstimateSchema = z.object({
  system_kw: z.number(),
  monthly_units: z.number(),
  monthly_generation_kwh: z.number(),
  cost_pkr: z.number(),
  monthly_saving_pkr: z.number(),
  payback_years: z.number(),
  tariff_pkr_per_kwh: z.number(),
  assumptions: z.string(),
});

export const TierSchema = z.enum(["hot", "warm", "cold"]);

export const ScoreSchema = z.object({
  score: z.number().int(),
  tier: TierSchema,
  lines: z.array(z.object({ rule: z.string(), points: z.number(), max_points: z.number() })),
  caps: z.array(z.string()),
});

export const CrmStatusSchema = z.enum(["not_queued", "pending", "writing", "retrying", "written", "failed"]);

export const CrmSchema = z.object({
  provider: z.string(),
  label: z.string(),
  status: CrmStatusSchema,
  attempts: z.number().int(),
  max_attempts: z.number().int(),
  next_attempt_at: z.string().nullable(),
  written_at: z.string().nullable(),
  contact_id: z.string().nullable(),
  deal_id: z.string().nullable(),
});

export const PhaseSchema = z.enum(["GREET", "COLLECT", "ESTIMATE", "CONFIRM", "HANDOFF", "DONE"]);

export const LeadSchema = z.object({
  conversation_id: z.string(),
  ref: z.string(),
  phase: PhaseSchema,
  status: z.enum(["collecting", "confirmed", "handed_off"]),
  fields: z.array(FieldSchema),
  captured: z.number().int(),
  total: z.number().int(),
  service_area: z.object({ city: z.string(), in_area: z.boolean().nullable() }).nullable(),
  estimate: EstimateSchema.nullable(),
  score: ScoreSchema.nullable(),
  crm: CrmSchema,
  handoff: z
    .object({ reason: z.enum(["requested", "not_understood", "hot_lead"]), created_at: z.string() })
    .nullable(),
  version: z.number().int(),
});

export const MessageSchema = z.object({
  id: z.string(),
  role: z.enum(["visitor", "agent"]),
  body: z.string(),
  created_at: z.string(),
});

export const ConversationSchema = z.object({
  conversation_id: z.string(),
  messages: z.array(MessageSchema),
  lead: LeadSchema,
});

export const HealthSchema = z.object({
  status: z.string(),
  llm: z.string(),
  crm: z.string(),
  crm_label: z.string(),
  greeting: z.string(),
});

export const ErrorBodySchema = z.object({
  error: z.object({ code: z.string(), message: z.string(), requestId: z.string().optional() }),
});

export const ChatEventSchema = z.discriminatedUnion("type", [
  z.object({
    type: z.literal("meta"),
    conversation_id: z.string(),
    token: z.string(),
    visitor_message_id: z.string(),
    created: z.boolean(),
  }),
  z.object({ type: z.literal("lead"), lead: LeadSchema, new_fields: z.array(z.string()) }),
  z.object({ type: z.literal("token"), text: z.string() }),
  z.object({ type: z.literal("replace"), text: z.string() }),
  z.object({ type: z.literal("notice"), code: z.string(), message: z.string() }),
  z.object({
    type: z.literal("done"),
    agent_message_id: z.string(),
    reply: z.string(),
    lead: LeadSchema,
  }),
  z.object({ type: z.literal("error"), code: z.string(), message: z.string() }),
]);

export type Field = z.infer<typeof FieldSchema>;
export type Estimate = z.infer<typeof EstimateSchema>;
export type Score = z.infer<typeof ScoreSchema>;
export type Tier = z.infer<typeof TierSchema>;
export type Crm = z.infer<typeof CrmSchema>;
export type CrmStatus = z.infer<typeof CrmStatusSchema>;
export type Lead = z.infer<typeof LeadSchema>;
export type Message = z.infer<typeof MessageSchema>;
export type Conversation = z.infer<typeof ConversationSchema>;
export type Health = z.infer<typeof HealthSchema>;
export type ChatEvent = z.infer<typeof ChatEventSchema>;
