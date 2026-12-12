import type { ConversationKey } from "@/features/console/api";
import type { Lead, Message } from "@/features/console/schema";

export type Line = {
  /** Stable React key; the server id may arrive later. */
  key: string;
  id: string | null;
  role: "agent" | "visitor";
  body: string;
};

export type Request =
  | { kind: "idle" }
  | { kind: "sending" }
  | { kind: "streaming" }
  | { kind: "failed"; message: string; draft: string };

export type ConsoleState = {
  lines: Line[];
  lead: Lead | null;
  /** Fields that arrived in the latest turn; their values type in. */
  freshFields: string[];
  conversation: ConversationKey | null;
  request: Request;
  notice: string | null;
  /** True once the CRM write is seen to finish in this visit, so the stamp lands. */
  stampLanded: boolean;
  /** Set once the visitor's message is stored, so a failure after it keeps the line. */
  stored: boolean;
};

export type ConsoleAction =
  | { type: "restore"; conversation: ConversationKey; messages: Message[]; lead: Lead }
  | { type: "send"; text: string; key: string }
  | { type: "meta"; conversation: ConversationKey; visitorMessageId: string }
  | { type: "lead"; lead: Lead; newFields: string[] }
  | { type: "token"; text: string }
  | { type: "replace"; text: string }
  | { type: "notice"; message: string }
  | { type: "done"; agentMessageId: string; reply: string; lead: Lead }
  | { type: "fail"; message: string; draft: string }
  | { type: "dismiss" }
  | { type: "poll"; lead: Lead }
  | { type: "reset"; greeting: string };

export function initialState(greeting: string): ConsoleState {
  return {
    lines: [{ key: "greeting", id: null, role: "agent", body: greeting }],
    lead: null,
    freshFields: [],
    conversation: null,
    request: { kind: "idle" },
    notice: null,
    stampLanded: false,
    stored: false,
  };
}

const PENDING_AGENT = "pending-agent";

function withLead(state: ConsoleState, lead: Lead): Pick<ConsoleState, "lead" | "stampLanded"> {
  const wasWritten = state.lead?.crm.status === "written";
  const isWritten = lead.crm.status === "written";
  return { lead, stampLanded: state.stampLanded || (isWritten && !wasWritten && state.lead !== null) };
}

function updateAgent(lines: Line[], update: (body: string) => string): Line[] {
  return lines.map((line) => (line.key === PENDING_AGENT ? { ...line, body: update(line.body) } : line));
}

export function consoleReducer(state: ConsoleState, action: ConsoleAction): ConsoleState {
  switch (action.type) {
    case "restore":
      return {
        ...state,
        conversation: action.conversation,
        lines: action.messages.map((message) => ({
          key: message.id,
          id: message.id,
          role: message.role,
          body: message.body,
        })),
        lead: action.lead,
        freshFields: [],
        stampLanded: false,
        request: { kind: "idle" },
      };
    case "send":
      return {
        ...state,
        lines: [
          ...state.lines,
          { key: action.key, id: null, role: "visitor", body: action.text },
          { key: PENDING_AGENT, id: null, role: "agent", body: "" },
        ],
        freshFields: [],
        notice: null,
        stored: false,
        request: { kind: "sending" },
      };
    case "meta": {
      const lines = [...state.lines];
      const visitorIndex = lines.findLastIndex((line) => line.role === "visitor");
      const visitor = lines[visitorIndex];
      if (visitor) lines[visitorIndex] = { ...visitor, id: action.visitorMessageId };
      return { ...state, conversation: action.conversation, lines, stored: true };
    }
    case "lead":
      return { ...state, ...withLead(state, action.lead), freshFields: action.newFields };
    case "token":
      return {
        ...state,
        lines: updateAgent(state.lines, (body) => body + action.text),
        request: { kind: "streaming" },
      };
    case "replace":
      return { ...state, lines: updateAgent(state.lines, () => action.text) };
    case "notice":
      return { ...state, notice: action.message };
    case "done":
      return {
        ...state,
        ...withLead(state, action.lead),
        lines: state.lines.map((line) =>
          line.key === PENDING_AGENT
            ? { key: action.agentMessageId, id: action.agentMessageId, role: "agent", body: action.reply }
            : line,
        ),
        request: { kind: "idle" },
      };
    case "fail": {
      // The visitor's line stays only if the server stored it.
      const drop = new Set([PENDING_AGENT]);
      const lastVisitor = state.lines.findLast((line) => line.role === "visitor");
      if (!state.stored && lastVisitor) drop.add(lastVisitor.key);
      return {
        ...state,
        lines: state.lines.filter((line) => !drop.has(line.key)),
        request: { kind: "failed", message: action.message, draft: action.draft },
      };
    }
    case "dismiss":
      return state.request.kind === "failed" ? { ...state, request: { kind: "idle" } } : state;
    case "poll":
      if (state.lead && action.lead.version < state.lead.version) return state;
      return { ...state, ...withLead(state, action.lead) };
    case "reset":
      return initialState(action.greeting);
    default: {
      const unreachable: never = action;
      return unreachable;
    }
  }
}

export function isBusy(request: Request): boolean {
  return request.kind === "sending" || request.kind === "streaming";
}

/** The 1-based number of each stored visitor message, by server id. */
export function visitorNumbers(lines: Line[]): Map<string, number> {
  const numbers = new Map<string, number>();
  let count = 0;
  for (const line of lines) {
    if (line.role !== "visitor") continue;
    count += 1;
    if (line.id) numbers.set(line.id, count);
  }
  return numbers;
}
