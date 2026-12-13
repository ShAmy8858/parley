import { PALETTE, type Palette, type Scheme } from "@/lib/palette";

export const THEME_NAME: Record<Scheme, string> = { light: "parley-light", dark: "parley-dark" };

/**
 * One ECharts theme per colour scheme, built from the tokens (ECharts cannot read oklch()).
 * Series colours lead with Ember for the tier that matters; the rest are neutral steps.
 */
export function chartTheme(colors: Palette, fontFamily: string): object {
  const axis = {
    axisLine: { show: true, lineStyle: { color: colors.rule } },
    axisTick: { show: false },
    axisLabel: { color: colors["ink-2"] },
    splitLine: { show: true, lineStyle: { color: colors.rule } },
  };
  return {
    color: [colors.ember, colors["ink-2"], colors.dust, colors.rule],
    backgroundColor: "transparent",
    textStyle: { fontFamily, color: colors["ink-2"] },
    legend: { textStyle: { color: colors.ink, fontFamily } },
    tooltip: {
      backgroundColor: colors.paper,
      borderColor: colors.rule,
      textStyle: { color: colors.ink, fontFamily },
    },
    categoryAxis: { ...axis, splitLine: { show: false } },
    valueAxis: { ...axis, axisLine: { show: false } },
  };
}

export { PALETTE as CHART_COLORS };
export type { Palette as ChartColors, Scheme as ChartScheme };
