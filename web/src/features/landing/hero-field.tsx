"use client";

import { Pause, Play } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import agent from "@/content/agent.json";
import showcase from "@/content/showcase.json";
import { PALETTE, type Palette } from "@/lib/palette";

/**
 * The hero's drawing: the product's idea, a conversation becoming a record. Real visitor
 * messages (read by the rule-based reader at export time, see app/web_content.py) drift
 * toward the seam between two sheets. When one arrives, the words each field came from are
 * underlined in Ember, a line carries each value across, and it types into the record. After
 * a visitor's record is full it clears and the next visitor starts.
 *
 * It runs on its own clock, which stops while the drawing is off screen, the tab is hidden or
 * the visitor pauses it. Under reduced motion, or on a device that asks to save data, it
 * draws one still frame instead.
 */

type Span = { field: string; quote: string; start: number; end: number; display: string | null };
type Message = { text: string; spans: Span[] };

const VISITORS: Message[][] = showcase.hero;
const FIELDS: string[] = agent.fields.map((field) => field.name);

// Milliseconds on the drawing's own clock.
const SPAWN_GAP = 2100;
const UNDERLINE = 420;
const LINK_AT = 260;
const LINK = 640;
const WRITE_AT = 880;
const TYPE = 260;
const FADE_AT = 1700;
const FADE = 900;
const STAGGER = 140;
const HOLD = 3400;
const CLEAR = 600;
const FLASH = 900;
const SPEED = 62; // px per second
const PUSH_RADIUS = 150;
const PUSH = 14;
// Before the first frame the drawing runs until this many fields are written, so it opens
// mid-conversation however long the lanes are at this size.
const PREWARM_FIELDS = 2;
const PREWARM_MAX = 30_000;

type Families = { sans: string; mono: string; display: string };

type Layout = {
  width: number;
  height: number;
  stacked: boolean;
  sansPx: number;
  monoPx: number;
  lineH: number;
  /** The widest a message line may be before it wraps. */
  maxLine: number;
  /** x of the hairline between the sheets, or y when they are stacked. */
  seam: number;
  /** Baselines of the message lanes. */
  lanes: number[];
  /** Where a message's right edge stops. */
  travelEnd: number;
  rowTop: number;
  rowH: number;
  nameX: number;
  valueX: number;
  titleY: number;
  recordX: number;
  recordRight: number;
};

type Mark = { field: string; display: string; x: number; line: number; w: number; row: number };

type Line = { text: string; start: number };

type Live = {
  message: Message;
  lines: Line[];
  lane: number;
  width: number;
  x: number;
  dy: number;
  bornAt: number;
  arrivedAt: number | null;
  marks: Mark[];
};

type Row = { value: string | null; writtenAt: number; pending: { value: string; at: number } | null };

type Scene = {
  visitor: number;
  next: number;
  lastSpawn: number;
  lastLane: number;
  live: Live[];
  rows: Row[];
  doneAt: number | null;
  clearAt: number | null;
};

const clamp = (value: number, low: number, high: number) => Math.min(high, Math.max(low, value));
const easeOut = (t: number) => 1 - (1 - clamp(t, 0, 1)) ** 3;

function emptyRows(): Row[] {
  return FIELDS.map(() => ({ value: null, writtenAt: -Infinity, pending: null }));
}

function newScene(clock: number): Scene {
  return {
    visitor: 0,
    next: 0,
    lastSpawn: clock - SPAWN_GAP + 500,
    lastLane: -1,
    live: [],
    rows: emptyRows(),
    doneAt: null,
    clearAt: null,
  };
}

function font(weight: number, px: number, family: string): string {
  return `${weight} ${px}px ${family}`;
}

function measureLayout(ctx: CanvasRenderingContext2D, width: number, height: number, families: Families): Layout {
  const stacked = width < 560;
  const roomy = !stacked && width >= 680 && height >= 640;
  const sansPx = stacked ? 14 : roomy ? 16 : 15;
  let monoPx = stacked ? 11.5 : roomy ? 14 : 13;
  const lineH = Math.round(sansPx * 1.4);
  const pad = stacked ? 16 : 28;

  if (stacked) {
    const lanes = [34, 80, 126];
    const seam = 160;
    const titleY = seam + 30;
    const rowTop = titleY + 10;
    const rowH = clamp(Math.floor((height - rowTop - 12) / FIELDS.length), 22, 30);
    ctx.font = font(400, monoPx, families.mono);
    const nameW = ctx.measureText("monthly_bill_pkr").width;
    return {
      width,
      height,
      stacked,
      sansPx,
      monoPx,
      lineH,
      maxLine: width - pad * 2,
      seam,
      lanes,
      travelEnd: width - pad,
      rowTop,
      rowH,
      nameX: pad,
      valueX: pad + nameW + 14,
      titleY,
      recordX: pad,
      recordRight: width - pad,
    };
  }

  const seam = Math.round(Math.min(width * 0.5, width - 300));
  const rowH = clamp(Math.floor((height - 220) / FIELDS.length), 32, 56);
  const block = rowH * FIELDS.length;
  const rowTop = Math.round((height - block) / 2) + 16;
  const titleY = rowTop - 24;
  const recordX = seam + pad;
  ctx.font = font(400, monoPx, families.mono);
  let nameW = ctx.measureText("monthly_bill_pkr").width;
  if (recordX + nameW + 20 + ctx.measureText("within 1 month").width > width - pad) {
    monoPx = 11.5;
    ctx.font = font(400, monoPx, families.mono);
    nameW = ctx.measureText("monthly_bill_pkr").width;
  }
  const laneCount = clamp(Math.floor(block / 72), 3, 5);
  const lanes = Array.from({ length: laneCount }, (_, index) =>
    Math.round(rowTop + 20 + (index * (block - 60)) / (laneCount - 1)),
  );
  return {
    width,
    height,
    stacked,
    sansPx,
    monoPx,
    lineH,
    maxLine: seam - pad * 2,
    seam,
    lanes,
    travelEnd: seam - pad,
    rowTop,
    rowH,
    nameX: recordX,
    valueX: recordX + nameW + 20,
    titleY,
    recordX,
    recordRight: width - pad,
  };
}

/** Break a message into lines no wider than `max`, at spaces, never inside a quoted span. */
function wrap(ctx: CanvasRenderingContext2D, message: Message, max: number): Line[] {
  const { text, spans } = message;
  const lines: Line[] = [];
  let start = 0;
  while (start < text.length) {
    if (ctx.measureText(text.slice(start)).width <= max) {
      lines.push({ text: text.slice(start), start });
      break;
    }
    let cut = -1;
    for (let index = start + 1; index < text.length; index += 1) {
      if (text[index] !== " ") continue;
      if (ctx.measureText(text.slice(start, index)).width > max) break;
      cut = index;
    }
    const inside = spans.find((span) => span.start < cut && span.end > cut);
    if (inside && inside.start - 1 > start && text[inside.start - 1] === " ") cut = inside.start - 1;
    if (cut <= start) {
      lines.push({ text: text.slice(start), start });
      break;
    }
    lines.push({ text: text.slice(start, cut), start });
    start = cut + 1;
  }
  return lines;
}

function makeLive(
  ctx: CanvasRenderingContext2D,
  layout: Layout,
  families: Families,
  message: Message,
  lane: number,
  clock: number,
): Live {
  ctx.font = font(400, layout.sansPx, families.sans);
  const lines = wrap(ctx, message, layout.maxLine);
  const width = Math.max(...lines.map((line) => ctx.measureText(line.text).width));
  const marks = message.spans.map((span) => {
    let index = 0;
    lines.forEach((line, at) => {
      if (line.start <= span.start) index = at;
    });
    const line = lines[index] ?? { text: message.text, start: 0 };
    return {
      field: span.field,
      display: span.display ?? "",
      x: ctx.measureText(line.text.slice(0, span.start - line.start)).width,
      line: index,
      w: ctx.measureText(message.text.slice(span.start, span.end)).width,
      row: FIELDS.indexOf(span.field),
    };
  });
  return { message, lines, lane, width, x: -width - 12, dy: 0, bornAt: clock, arrivedAt: null, marks };
}

/** Advance the scene to `now` on the drawing's clock. */
function step(
  scene: Scene,
  layout: Layout,
  ctx: CanvasRenderingContext2D,
  families: Families,
  now: number,
  dt: number,
  pointer: { x: number; y: number } | null,
) {
  const messages = VISITORS[scene.visitor] ?? [];

  if (scene.clearAt !== null && now - scene.clearAt >= CLEAR) {
    scene.rows = emptyRows();
    scene.visitor = (scene.visitor + 1) % VISITORS.length;
    scene.next = 0;
    scene.clearAt = null;
    scene.doneAt = null;
    scene.lastSpawn = now - SPAWN_GAP + 700;
  } else if (scene.clearAt === null && scene.doneAt !== null && now - scene.doneAt >= HOLD) {
    scene.clearAt = now;
  }

  if (scene.clearAt === null && scene.next < messages.length && now - scene.lastSpawn >= SPAWN_GAP) {
    // A lane stays taken until its message has faded: one that has arrived is still on screen,
    // and a newcomer in the same lane would slide over it.
    const busy = new Set(scene.live.map((live) => live.lane));
    let free = layout.lanes.map((_, index) => index).filter((index) => !busy.has(index));
    if (free.length > 1) free = free.filter((index) => index !== scene.lastLane);
    const lane = free[Math.floor(Math.random() * free.length)];
    const message = messages[scene.next];
    if (lane !== undefined && message) {
      scene.live.push(makeLive(ctx, layout, families, message, lane, now));
      scene.next += 1;
      scene.lastSpawn = now;
      scene.lastLane = lane;
    }
  }

  for (const live of scene.live) {
    if (live.arrivedAt === null) {
      const stop = layout.travelEnd - live.width;
      const speed = SPEED * clamp((stop - live.x) / 90, 0.14, 1);
      live.x = Math.min(stop, live.x + (speed * dt) / 1000);
      if (stop - live.x < 0.5) {
        live.x = stop;
        live.arrivedAt = now;
        live.marks.forEach((mark, index) => {
          const row = scene.rows[mark.row];
          if (row) row.pending = { value: mark.display, at: now + WRITE_AT + index * STAGGER };
        });
      }
    }
    // Messages lean away from the pointer, a little.
    let target = 0;
    if (pointer) {
      const laneY = (layout.lanes[live.lane] ?? 0) + ((live.lines.length - 1) * layout.lineH) / 2;
      const distance = Math.hypot(pointer.x - (live.x + live.width / 2), pointer.y - laneY);
      if (distance < PUSH_RADIUS) target = (pointer.y > laneY ? -1 : 1) * (1 - distance / PUSH_RADIUS) * PUSH;
    }
    live.dy += (target - live.dy) * Math.min(1, dt / 120);
  }

  for (const row of scene.rows) {
    if (row.pending && now >= row.pending.at) {
      row.value = row.pending.value;
      row.writtenAt = row.pending.at;
      row.pending = null;
    }
  }

  scene.live = scene.live.filter((live) => live.arrivedAt === null || now - live.arrivedAt < FADE_AT + FADE);

  if (
    scene.doneAt === null &&
    scene.next >= messages.length &&
    scene.live.length === 0 &&
    scene.rows.every((row) => row.pending === null)
  ) {
    scene.doneAt = now;
  }
}

/** A cubic from the underline to the left of the record row, drawn up to `progress`. */
function drawLink(
  ctx: CanvasRenderingContext2D,
  layout: Layout,
  from: { x: number; y: number },
  to: { x: number; y: number },
  progress: number,
  color: string,
) {
  const p1 = layout.stacked
    ? { x: from.x, y: from.y + (to.y - from.y) * 0.55 }
    : { x: from.x + (to.x - from.x) * 0.55, y: from.y };
  const p2 = layout.stacked
    ? { x: to.x, y: to.y - (to.y - from.y) * 0.45 }
    : { x: to.x - (to.x - from.x) * 0.45, y: to.y };
  const steps = 40;
  const last = Math.max(1, Math.round(steps * progress));
  ctx.beginPath();
  for (let index = 0; index <= last; index += 1) {
    const t = index / steps;
    const u = 1 - t;
    const x = u ** 3 * from.x + 3 * u ** 2 * t * p1.x + 3 * u * t ** 2 * p2.x + t ** 3 * to.x;
    const y = u ** 3 * from.y + 3 * u ** 2 * t * p1.y + 3 * u * t ** 2 * p2.y + t ** 3 * to.y;
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  }
  ctx.strokeStyle = color;
  ctx.lineWidth = 1.5;
  ctx.stroke();
  if (progress >= 1) {
    ctx.beginPath();
    ctx.arc(to.x, to.y, 2.5, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
  }
}

function draw(
  ctx: CanvasRenderingContext2D,
  layout: Layout,
  scene: Scene,
  colors: Palette,
  families: Families,
  now: number,
) {
  const { width, height, stacked, seam } = layout;
  ctx.clearRect(0, 0, width, height);

  // The record sheet, and the hairline between the two sheets.
  ctx.fillStyle = colors.sheet;
  if (stacked) ctx.fillRect(0, seam, width, height - seam);
  else ctx.fillRect(seam, 0, width - seam, height);
  ctx.fillStyle = colors.rule;
  if (stacked) ctx.fillRect(0, seam, width, 1);
  else ctx.fillRect(seam, 0, 1, height);

  const clearing = scene.clearAt === null ? 1 : 1 - clamp((now - scene.clearAt) / CLEAR, 0, 1);
  const filled = scene.rows.filter((row) => row.value !== null).length;

  ctx.textBaseline = "alphabetic";
  ctx.font = font(600, stacked ? 14 : 16, families.display);
  ctx.fillStyle = colors.ink;
  ctx.textAlign = "left";
  ctx.fillText("Lead record", layout.recordX, layout.titleY);
  if (!stacked) {
    ctx.fillStyle = colors["ink-2"];
    ctx.fillText("Messages", 28, layout.titleY);
  }
  ctx.font = font(400, layout.monoPx, families.mono);
  ctx.fillStyle = filled === FIELDS.length ? colors.moss : colors["ink-2"];
  ctx.textAlign = "right";
  ctx.fillText(`${filled} of ${FIELDS.length} fields`, layout.recordRight, layout.titleY);
  ctx.textAlign = "left";

  FIELDS.forEach((field, index) => {
    const row = scene.rows[index];
    const top = layout.rowTop + index * layout.rowH;
    const baseline = top + layout.rowH / 2 + layout.monoPx * 0.36;
    if (row && now - row.writtenAt < FLASH) {
      ctx.globalAlpha = 1 - (now - row.writtenAt) / FLASH;
      ctx.fillStyle = colors.tint;
      ctx.fillRect(layout.recordX - 8, top + 2, layout.recordRight - layout.recordX + 16, layout.rowH - 4);
      ctx.globalAlpha = 1;
    }
    ctx.fillStyle = colors.rule;
    ctx.fillRect(layout.recordX, top + layout.rowH, layout.recordRight - layout.recordX, 1);
    ctx.font = font(400, layout.monoPx, families.mono);
    ctx.fillStyle = colors["ink-2"];
    ctx.fillText(field, layout.nameX, baseline);
    if (row?.value) {
      const shown = Math.ceil(clamp((now - row.writtenAt) / TYPE, 0, 1) * row.value.length);
      ctx.globalAlpha = clearing;
      ctx.fillStyle = colors.ink;
      ctx.fillText(row.value.slice(0, shown), layout.valueX, baseline);
      ctx.globalAlpha = 1;
    } else {
      ctx.fillStyle = colors.dust;
      ctx.fillText("-", layout.valueX, baseline);
    }
  });

  for (const live of scene.live) {
    const laneY = (layout.lanes[live.lane] ?? 0) + live.dy;
    const fadeIn = clamp((now - live.bornAt) / 500, 0, 1);
    const fadeOut = live.arrivedAt === null ? 1 : 1 - clamp((now - live.arrivedAt - FADE_AT) / FADE, 0, 1);
    const alpha = fadeIn * fadeOut;

    ctx.globalAlpha = alpha;
    ctx.font = font(400, layout.sansPx, families.sans);
    ctx.fillStyle = colors.ink;
    live.lines.forEach((line, index) => ctx.fillText(line.text, live.x, laneY + index * layout.lineH));

    if (live.arrivedAt !== null) {
      const since = now - live.arrivedAt;
      live.marks.forEach((mark, index) => {
        const underline = easeOut((since - index * STAGGER) / UNDERLINE);
        if (underline <= 0) return;
        const lineY = laneY + mark.line * layout.lineH;
        ctx.fillStyle = colors.ember;
        ctx.fillRect(live.x + mark.x, lineY + 5, mark.w * underline, 2);
        const link = easeOut((since - LINK_AT - index * STAGGER) / LINK);
        if (link <= 0 || mark.row < 0) return;
        const from = { x: live.x + mark.x + mark.w / 2, y: lineY + 8 };
        const rowMid = layout.rowTop + mark.row * layout.rowH + layout.rowH / 2;
        const to = stacked ? { x: layout.recordX - 8, y: rowMid } : { x: layout.recordX - 12, y: rowMid };
        drawLink(ctx, layout, from, to, link, colors.ember);
      });
    }
    ctx.globalAlpha = 1;
  }
}

/** One frame that shows everything at once: a visitor's messages arrived, linked and written. */
function stillScene(ctx: CanvasRenderingContext2D, layout: Layout, families: Families, clock: number): Scene {
  const scene = newScene(clock);
  scene.visitor = 1;
  const messages = VISITORS[1] ?? [];
  const lanes = layout.lanes.length;
  messages.slice(0, lanes).forEach((message, index) => {
    const live = makeLive(ctx, layout, families, message, index, clock - 2000);
    live.x = layout.travelEnd - live.width;
    live.arrivedAt = clock - (LINK_AT + LINK + STAGGER * live.marks.length + 100);
    scene.live.push(live);
  });
  for (const message of messages) {
    for (const span of message.spans) {
      const row = scene.rows[FIELDS.indexOf(span.field)];
      if (row) {
        row.value = span.display;
        row.writtenAt = -Infinity;
      }
    }
  }
  return scene;
}

function cssFamily(variable: string, fallback: string): string {
  const value = getComputedStyle(document.documentElement).getPropertyValue(variable).trim();
  return value ? `${value}, ${fallback}` : fallback;
}

export function HeroField() {
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [paused, setPaused] = useState(false);
  const [animated, setAnimated] = useState(false);
  const control = useRef<{ setPaused: (paused: boolean) => void } | null>(null);

  useEffect(() => {
    const container = box.current;
    const element = canvas.current;
    const ctx = element?.getContext("2d");
    if (!container || !element || !ctx) return;

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
    const dark = window.matchMedia("(prefers-color-scheme: dark)");
    const saveData = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection?.saveData === true;
    const families: Families = {
      sans: cssFamily("--font-instrument", "sans-serif"),
      mono: cssFamily("--font-spline", "monospace"),
      display: cssFamily("--font-bricolage", "sans-serif"),
    };

    let layout: Layout | null = null;
    let scene: Scene | null = null;
    let clock = 0;
    let last = 0;
    let frame = 0;
    let onScreen = true;
    let userPaused = false;
    let disposed = false;
    let pointer: { x: number; y: number } | null = null;

    const moving = () => !reduce.matches && !saveData;
    const colors = () => PALETTE[dark.matches ? "dark" : "light"];

    const render = () => {
      if (layout && scene) draw(ctx, layout, scene, colors(), families, clock);
    };

    const tick = (time: number) => {
      frame = 0;
      const dt = last ? Math.min(time - last, 50) : 16;
      last = time;
      clock += dt;
      if (layout && scene) step(scene, layout, ctx, families, clock, dt, pointer);
      render();
      schedule();
    };

    function schedule() {
      if (!frame && onScreen && !document.hidden && !userPaused && moving() && !disposed) {
        frame = requestAnimationFrame(tick);
      }
    }

    const halt = () => {
      cancelAnimationFrame(frame);
      frame = 0;
      last = 0;
    };

    const resize = () => {
      const rect = container.getBoundingClientRect();
      if (rect.width === 0 || rect.height === 0) return;
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      element.width = Math.round(rect.width * ratio);
      element.height = Math.round(rect.height * ratio);
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
      layout = measureLayout(ctx, rect.width, rect.height, families);
      if (moving()) {
        const warm = newScene(clock);
        const written = () => warm.rows.filter((row) => row.value !== null).length;
        for (let elapsed = 0; elapsed < PREWARM_MAX && written() < PREWARM_FIELDS; elapsed += 32) {
          clock += 32;
          step(warm, layout, ctx, families, clock, 32, null);
        }
        scene = warm;
      } else {
        scene = stillScene(ctx, layout, families, clock);
      }
      render();
    };

    const restart = () => {
      halt();
      setAnimated(moving());
      resize();
      schedule();
    };

    const resizeObserver = new ResizeObserver(() => resize());
    const viewObserver = new IntersectionObserver(([entry]) => {
      onScreen = Boolean(entry?.isIntersecting);
      if (onScreen) schedule();
      else halt();
    });
    const onVisibility = () => (document.hidden ? halt() : schedule());
    const onPointer = (event: PointerEvent) => {
      const rect = element.getBoundingClientRect();
      pointer = { x: event.clientX - rect.left, y: event.clientY - rect.top };
    };
    const onLeave = () => {
      pointer = null;
    };

    control.current = {
      setPaused: (value) => {
        userPaused = value;
        if (value) halt();
        else schedule();
      },
    };

    void document.fonts.ready.then(() => {
      if (disposed) return;
      restart();
      resizeObserver.observe(container);
      viewObserver.observe(container);
    });
    document.addEventListener("visibilitychange", onVisibility);
    element.addEventListener("pointermove", onPointer);
    element.addEventListener("pointerleave", onLeave);
    reduce.addEventListener("change", restart);
    dark.addEventListener("change", render);

    return () => {
      disposed = true;
      halt();
      resizeObserver.disconnect();
      viewObserver.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      element.removeEventListener("pointermove", onPointer);
      element.removeEventListener("pointerleave", onLeave);
      reduce.removeEventListener("change", restart);
      dark.removeEventListener("change", render);
      control.current = null;
    };
  }, []);

  return (
    <>
      {/* On a phone the drawing leaves a strip at the bottom for its button; wider, the corner is empty. */}
      <div ref={box} className="absolute inset-x-0 top-0 bottom-11 lg:bottom-0">
        <canvas ref={canvas} aria-hidden="true" className="block size-full" />
      </div>
      {animated && (
        <button
          type="button"
          onClick={() => {
            const next = !paused;
            setPaused(next);
            control.current?.setPaused(next);
          }}
          className="absolute right-2 bottom-0 inline-flex min-h-11 items-center gap-1.5 rounded-sm px-3 text-sm text-ink-2 transition-colors duration-(--dur-hover) hover:bg-tint hover:text-ink lg:right-3 lg:bottom-3"
        >
          {paused ? (
            <Play aria-hidden="true" className="size-4" strokeWidth={1.75} />
          ) : (
            <Pause aria-hidden="true" className="size-4" strokeWidth={1.75} />
          )}
          {paused ? "Play the drawing" : "Pause the drawing"}
        </button>
      )}
    </>
  );
}
