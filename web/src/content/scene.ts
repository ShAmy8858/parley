import showcase from "@/content/showcase.json";

/**
 * The PRD's demo conversation as the "how it works" scene replays it. Messages, quotes and
 * values come from showcase.json (read by the agent's own code); the agent's replies were
 * captured from the API answering with its written templates (no model), 2026-12-13.
 */
const demo = showcase.hero[0] ?? [];

export type SceneMessage = { number: number; text: string; quote: { start: number; end: number } | null };

function message(number: number): SceneMessage {
  const found = demo[number - 1];
  const span = found?.spans[0];
  return { number, text: found?.text ?? "", quote: span ? { start: span.start, end: span.end } : null };
}

export const SCENE_MESSAGES = {
  bill: message(1),
  city: message(4),
  confirm: { number: 8, text: "haan", quote: null } satisfies SceneMessage,
};

export const SCENE_REPLIES = {
  bill: "45,000 rupay mahana, theek hai. Chhat aap ki apni hai ya ghar kiraye par hai?",
  city:
    "Samajh gaya. 7 kW ka system is bill ka zyada hissa cover kar lega. Andazan kharcha 9.8 lakh rupay, " +
    "aur taqreeban 2.3 saal mein paisa wapas. Installation kab chahiye: isi mahine, agle do teen mahine " +
    "mein, ya baad mein?",
  confirm: "Shukriya, Ayesha. Aap ki details sales team ko bhej di hain, aaj hi 0300 1234567 par call aayegi.",
};

/** Each record line, the message it came from, and the scene step at which it is written. */
export const SCENE_ROWS = demo.flatMap((entry, index) =>
  entry.spans.map((span) => ({
    field: span.field,
    display: span.display,
    message: index + 1,
    step: index === 0 ? 1 : index < 4 ? 3 : 4,
  })),
);

export const SCENE_DEMO = showcase.demo;
