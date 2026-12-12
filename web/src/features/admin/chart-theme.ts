/**
 * ECharts cannot read oklch() colours, so the chart takes the tokens' sRGB hex values.
 * chart-theme.test.ts checks them against the OKLCH tokens in src/styles/globals.css.
 */
export const CHART_COLORS = {
  light: {
    paper: "#F6F3EC",
    ink: "#1B1B18",
    "ink-2": "#66625A",
    dust: "#8A857A",
    rule: "#DDD7CA",
    ember: "#E4572E",
  },
  dark: {
    paper: "#161613",
    ink: "#F1EEE6",
    "ink-2": "#B4AEA2",
    dust: "#8A857A",
    rule: "#34332D",
    ember: "#EF6B45",
  },
} as const;

export type ChartScheme = keyof typeof CHART_COLORS;
export type ChartColors = (typeof CHART_COLORS)[ChartScheme];
