import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

import { CHART_COLORS } from "@/features/admin/chart-theme";

/** OKLCH to sRGB hex (Björn Ottosson's matrices), to compare the chart's copies with the tokens. */
function oklchToHex(lightness: number, chroma: number, hue: number): string {
  const a = chroma * Math.cos((hue * Math.PI) / 180);
  const b = chroma * Math.sin((hue * Math.PI) / 180);
  const l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const linear = [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
  return `#${linear
    .map((channel) => {
      const clamped = Math.min(1, Math.max(0, channel));
      const encoded = clamped <= 0.0031308 ? 12.92 * clamped : 1.055 * clamped ** (1 / 2.4) - 0.055;
      return Math.round(encoded * 255)
        .toString(16)
        .padStart(2, "0");
    })
    .join("")
    .toUpperCase()}`;
}

function tokens(block: string): Map<string, string> {
  const found = new Map<string, string>();
  for (const match of block.matchAll(/--([a-z0-9-]+):\s*oklch\(([\d.]+)%\s+([\d.]+)\s+([\d.]+)\)/g)) {
    const [, name, l, c, h] = match;
    found.set(name as string, oklchToHex(Number(l) / 100, Number(c), Number(h)));
  }
  return found;
}

const css = readFileSync(fileURLToPath(new URL("../../styles/globals.css", import.meta.url)), "utf8");
const darkStart = css.indexOf("@media (prefers-color-scheme: dark)");
const light = tokens(css.slice(0, darkStart));
const dark = tokens(css.slice(darkStart, css.indexOf("@theme")));

describe("chart colours", () => {
  it.each([
    ["light", light],
    ["dark", dark],
  ] as const)("match the %s tokens", (scheme, fromCss) => {
    for (const [name, hex] of Object.entries(CHART_COLORS[scheme])) {
      expect(fromCss.get(name), `--${name}`).toBe(hex);
    }
  });
});
