/**
 * The tokens as sRGB hex, for drawing code that cannot read oklch() or CSS variables: the
 * owner view's chart (ECharts) and the hero's canvas. palette.test.ts checks every value
 * against the OKLCH tokens in src/styles/globals.css.
 */
export const PALETTE = {
  light: {
    paper: "#F6F3EC",
    sheet: "#FBFAF6",
    tint: "#EFEAE0",
    ink: "#1B1B18",
    "ink-2": "#66625A",
    dust: "#8A857A",
    rule: "#DDD7CA",
    ember: "#E4572E",
    moss: "#2E7D5B",
  },
  dark: {
    paper: "#161613",
    sheet: "#1D1D19",
    tint: "#2A2924",
    ink: "#F1EEE6",
    "ink-2": "#B4AEA2",
    dust: "#8A857A",
    rule: "#34332D",
    ember: "#EF6B45",
    moss: "#5DB88C",
  },
} as const;

export type Scheme = keyof typeof PALETTE;
export type Palette = (typeof PALETTE)[Scheme];
