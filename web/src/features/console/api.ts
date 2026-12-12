import {
  ChatEventSchema,
  ConversationSchema,
  ErrorBodySchema,
  HealthSchema,
  LeadSchema,
  type ChatEvent,
  type Conversation,
  type Health,
  type Lead,
} from "@/features/console/schema";
import { SseParser } from "@/features/console/sse";

export type ConversationKey = { id: string; token: string };

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const FALLBACK_MESSAGES: Record<number, string> = {
  403: "This conversation can no longer be opened from here. Start a new one.",
  404: "That conversation has ended or expired. Start a new one.",
  429: "That was a lot of messages at once. Wait a few seconds, then send again.",
};

async function toApiError(response: Response): Promise<ApiError> {
  const body: unknown = await response.json().catch(() => null);
  const parsed = ErrorBodySchema.safeParse(body);
  if (parsed.success) {
    return new ApiError(response.status, parsed.data.error.code, parsed.data.error.message);
  }
  const message = FALLBACK_MESSAGES[response.status] ?? `The server answered ${response.status}. Try again.`;
  return new ApiError(response.status, "http_error", message);
}

function conversationHeaders(key: ConversationKey | null): HeadersInit {
  return key ? { "X-Conversation-Token": key.token } : {};
}

export function parseChatEvent(event: string, data: string): ChatEvent | null {
  let payload: unknown;
  try {
    payload = JSON.parse(data);
  } catch {
    return null;
  }
  const parsed = ChatEventSchema.safeParse({ type: event, ...(payload as object) });
  return parsed.success ? parsed.data : null;
}

/** POST /chat and yield its events as they arrive. */
export async function* streamChat(options: {
  apiUrl: string;
  conversation: ConversationKey | null;
  message: string;
  signal?: AbortSignal;
}): AsyncGenerator<ChatEvent> {
  const response = await fetch(`${options.apiUrl}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...conversationHeaders(options.conversation) },
    body: JSON.stringify({ conversation_id: options.conversation?.id ?? null, message: options.message }),
    signal: options.signal,
  });
  if (!response.ok || !response.body) throw await toApiError(response);

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  const parser = new SseParser();
  for (;;) {
    const { value, done } = await reader.read();
    const frames = done ? parser.flush() : parser.push(value);
    for (const frame of frames) {
      const event = parseChatEvent(frame.event, frame.data);
      if (event) yield event;
    }
    if (done) return;
  }
}

async function getJson<T>(url: string, parse: (body: unknown) => T, init?: RequestInit): Promise<T> {
  const response = await fetch(url, { cache: "no-store", ...init });
  if (!response.ok) throw await toApiError(response);
  return parse(await response.json());
}

export function fetchConversation(apiUrl: string, key: ConversationKey): Promise<Conversation> {
  return getJson(`${apiUrl}/conversations/${key.id}`, (body) => ConversationSchema.parse(body), {
    headers: conversationHeaders(key),
  });
}

export function fetchLead(apiUrl: string, key: ConversationKey): Promise<Lead> {
  return getJson(`${apiUrl}/conversations/${key.id}/lead`, (body) => LeadSchema.parse(body), {
    headers: conversationHeaders(key),
  });
}

export function fetchHealth(apiUrl: string, signal?: AbortSignal): Promise<Health> {
  return getJson(`${apiUrl}/healthz`, (body) => HealthSchema.parse(body), { signal });
}
