"use client";

import { useCallback, useEffect, useId, useMemo, useReducer, useRef, useState } from "react";

import { Composer } from "@/features/console/components/composer";
import { Stamp } from "@/features/console/components/crm-block";
import { MobileRecord } from "@/features/console/components/mobile-record";
import { RecordBody, recordStatus } from "@/features/console/components/record-panel";
import { Transcript } from "@/features/console/components/transcript";
import { ApiError, fetchConversation, fetchLead, streamChat } from "@/features/console/api";
import { fieldLabel, GREETING } from "@/features/console/content";
import { MAX_POLLS, nextPollDelay, WAITING_STATUSES } from "@/features/console/polling";
import { consoleReducer, initialState, isBusy, visitorNumbers } from "@/features/console/reducer";
import type { Field, Lead } from "@/features/console/schema";
import { clearConversation, loadConversation, saveConversation } from "@/features/console/storage";
import { useHealth } from "@/features/console/use-health";

const STOPPED_PART_WAY = "The reply stopped part way. Send your message again.";
const OFFLINE = "Could not reach Parley's server. Check your connection, then send again.";

function failureMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return OFFLINE;
}

function isGone(error: unknown): boolean {
  return error instanceof ApiError && (error.status === 403 || error.status === 404);
}

/** What a screen reader hears after each reply: the reply, then what the record gained. */
function announcementFor(reply: string, lead: Lead, newFields: string[]): string {
  const captured = lead.fields
    .filter((field) => newFields.includes(field.name) && field.display)
    .map((field) => `${fieldLabel(field.name)} ${field.display}`);
  return captured.length ? `${reply} Record updated: ${captured.join(", ")}.` : reply;
}

/**
 * Show a visitor message the record points to: centred in the transcript, with the whole
 * console on screen (the page scrolls only as far as it must), and focus on the message.
 */
function revealMessage(id: string) {
  const target = document.getElementById(id);
  if (!target) return;
  target.scrollIntoView({ block: "center" });
  target.closest("section")?.scrollIntoView({ block: "nearest" });
  target.focus({ preventScroll: true });
}

export function Console({ apiUrl }: { apiUrl: string }) {
  const [state, dispatch] = useReducer(consoleReducer, GREETING, initialState);
  const [draft, setDraft] = useState("");
  const [activeField, setActiveField] = useState<string | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [announcement, setAnnouncement] = useState("");
  const health = useHealth(apiUrl);
  const titleId = useId();
  const recordTitleId = useId();

  const stateRef = useRef(state);
  useEffect(() => {
    stateRef.current = state;
  });
  const streamAbort = useRef<AbortController | null>(null);
  useEffect(() => () => streamAbort.current?.abort(), []);

  // After a reload, reopen the conversation this tab was having.
  const ready = health.kind === "ready";
  const restored = useRef(false);
  useEffect(() => {
    if (!ready || restored.current) return;
    restored.current = true;
    const saved = loadConversation();
    if (!saved || stateRef.current.conversation) return;
    fetchConversation(apiUrl, saved)
      .then((conversation) => {
        if (stateRef.current.conversation || isBusy(stateRef.current.request)) return;
        dispatch({ type: "restore", conversation: saved, messages: conversation.messages, lead: conversation.lead });
      })
      .catch((error: unknown) => {
        if (isGone(error)) clearConversation();
      });
  }, [apiUrl, ready]);

  const send = useCallback(
    async (raw: string) => {
      const text = raw.trim();
      if (!text || isBusy(stateRef.current.request)) return;
      const conversation = stateRef.current.conversation;
      setDraft("");
      setActiveField(null);
      dispatch({ type: "send", text, key: `visitor-${Date.now()}` });

      const controller = new AbortController();
      streamAbort.current = controller;
      let newFields: string[] = [];
      let finished = false;
      try {
        for await (const event of streamChat({ apiUrl, conversation, message: text, signal: controller.signal })) {
          switch (event.type) {
            case "meta": {
              const key = { id: event.conversation_id, token: event.token };
              saveConversation(key);
              dispatch({ type: "meta", conversation: key, visitorMessageId: event.visitor_message_id });
              break;
            }
            case "lead":
              newFields = event.new_fields;
              dispatch({ type: "lead", lead: event.lead, newFields: event.new_fields });
              break;
            case "token":
              dispatch({ type: "token", text: event.text });
              break;
            case "replace":
              dispatch({ type: "replace", text: event.text });
              break;
            case "notice":
              dispatch({ type: "notice", message: event.message });
              break;
            case "done":
              finished = true;
              dispatch({ type: "done", agentMessageId: event.agent_message_id, reply: event.reply, lead: event.lead });
              setAnnouncement(announcementFor(event.reply, event.lead, newFields));
              break;
            case "error":
              finished = true;
              dispatch({ type: "fail", message: event.message, draft: text });
              setDraft(text);
              break;
            default: {
              const unreachable: never = event;
              return unreachable;
            }
          }
        }
        if (!finished) {
          dispatch({ type: "fail", message: STOPPED_PART_WAY, draft: text });
          setDraft(text);
        }
      } catch (error) {
        if (controller.signal.aborted) return;
        if (isGone(error)) {
          clearConversation();
          dispatch({ type: "reset", greeting: GREETING });
        }
        dispatch({ type: "fail", message: failureMessage(error), draft: text });
        setDraft(text);
      }
    },
    [apiUrl],
  );

  const startOver = useCallback(() => {
    streamAbort.current?.abort();
    clearConversation();
    setDraft("");
    setActiveField(null);
    dispatch({ type: "reset", greeting: GREETING });
    setAnnouncement("Started a new conversation.");
  }, []);

  // While the CRM write is on its way, keep the record current.
  const polls = useRef(0);
  const [pollFailures, setPollFailures] = useState(0);
  const { lead, conversation, request } = state;
  const waiting = Boolean(lead && conversation && WAITING_STATUSES.has(lead.crm.status) && !isBusy(request));
  useEffect(() => {
    if (!waiting || !lead || !conversation || polls.current >= MAX_POLLS) return;
    const delay = nextPollDelay(lead.crm, Date.now(), polls.current) * 2 ** Math.min(pollFailures, 4);
    const timer = setTimeout(() => {
      polls.current += 1;
      fetchLead(apiUrl, conversation)
        .then((fresh) => {
          setPollFailures(0);
          dispatch({ type: "poll", lead: fresh });
        })
        // A failed check is retried with a longer wait; the record keeps its last state.
        .catch(() => setPollFailures((count) => count + 1));
    }, delay);
    return () => clearTimeout(timer);
  }, [apiUrl, waiting, lead, conversation, pollFailures]);

  const messageNumbers = useMemo(() => visitorNumbers(state.lines), [state.lines]);
  const crmLabel = health.kind === "ready" ? health.health.crm_label : null;

  // On a phone the source link sits in the sheet: the message is shown once the sheet has
  // closed, instead of focus going back to the button that opened it.
  const pendingSource = useRef<string | null>(null);
  const showSource = useCallback(
    (field: Field) => {
      if (!field.source) return;
      setActiveField(field.name);
      const id = `msg-${field.source.message_id}`;
      if (sheetOpen) {
        pendingSource.current = id;
        setSheetOpen(false);
      } else {
        revealMessage(id);
      }
    },
    [sheetOpen],
  );
  const onSheetCloseFocus = useCallback((event: Event) => {
    const id = pendingSource.current;
    if (!id) return;
    pendingSource.current = null;
    event.preventDefault();
    revealMessage(id);
  }, []);

  const recordBody = (
    <RecordBody
      lead={lead}
      crmLabel={crmLabel}
      freshFields={state.freshFields}
      messageNumbers={messageNumbers}
      activeField={activeField}
      onActivate={setActiveField}
      onShowSource={showSource}
    />
  );

  const busy = isBusy(request);
  const failed = request.kind === "failed" ? request : null;

  return (
    <section
      id="try"
      aria-labelledby={titleId}
      className="grid h-dvh min-h-[34rem] scroll-mt-0 grid-rows-[auto_minmax(0,1fr)] border-b border-rule md:grid-cols-2"
    >
      <div className="row-span-2 grid min-h-0 grid-rows-subgrid">
        <header className="border-b border-rule px-5 pt-4 pb-3 md:px-8 md:pt-6 md:pb-4">
          <h2 id={titleId} className="text-h2">
            Talk to Roshni Solar
          </h2>
          <p className="mt-1 max-w-prose text-sm text-ink-2 sm:text-base md:mt-1.5">
            Parley is the agent answering. It asks what a salesperson needs, estimates a system, scores the
            lead and writes it to the CRM. Roshni Solar is a made-up installer in Islamabad.
          </p>
        </header>
        <div className="flex min-h-0 flex-col">
          <Transcript
            lines={state.lines}
            lead={lead}
            messageNumbers={messageNumbers}
            waitingForReply={request.kind === "sending"}
            health={health}
            notice={state.notice}
            showStarters={!conversation && state.lines.length === 1 && !busy}
            onStarter={(text) => void send(text)}
            activeField={activeField}
            onActivate={setActiveField}
          />
          {failed && (
            <p role="alert" className="border-t border-rule bg-paper px-5 pt-3 text-sm text-ember-text md:px-8">
              {failed.message}
            </p>
          )}
          <Composer
            value={draft}
            onChange={(value) => {
              setDraft(value);
              if (failed) dispatch({ type: "dismiss" });
            }}
            onSend={(text) => void send(text)}
            busy={busy}
            canStartOver={conversation !== null}
            onStartOver={startOver}
          />
          <MobileRecord
            lead={lead}
            open={sheetOpen}
            onOpenChange={setSheetOpen}
            onCloseAutoFocus={onSheetCloseFocus}
            stamp={<Stamp lead={lead} landed={state.stampLanded} className="mt-3 self-start" />}
          >
            {recordBody}
          </MobileRecord>
        </div>
      </div>

      <aside
        aria-labelledby={recordTitleId}
        className="row-span-2 hidden min-h-0 grid-rows-subgrid border-l border-rule bg-sheet md:grid"
      >
        <header className="flex items-start justify-between gap-4 border-b border-rule px-5 pt-5 pb-4 md:px-8 md:pt-6">
          <div>
            <h2 id={recordTitleId} className="text-h2">
              Lead record
            </h2>
            <p className="mt-1.5 text-ink-2">{recordStatus(lead)}</p>
          </div>
          {lead && (
            <div className="flex flex-col items-end gap-3">
              <span className="mt-2 font-mono text-mono text-ink-2">{lead.ref}</span>
              <Stamp lead={lead} landed={state.stampLanded} />
            </div>
          )}
        </header>
        {recordBody}
      </aside>

      <p aria-live="polite" className="sr-only">
        {announcement}
      </p>
    </section>
  );
}
