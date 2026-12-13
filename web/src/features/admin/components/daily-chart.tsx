"use client";

import type { EChartsType } from "echarts/core";
import { useEffect, useRef } from "react";

import { chartTheme, THEME_NAME } from "@/features/admin/chart-theme";
import type { Day } from "@/features/admin/schema";
import { formatDay } from "@/lib/format";
import { PALETTE, type Scheme } from "@/lib/palette";

/** Zero becomes a gap, so an empty day draws nothing (not a hairline from the outlined series). */
const orGap = (value: number) => (value > 0 ? value : null);

/**
 * The colours and type come from the registered theme. The bars grow in once, about 700 ms,
 * a day at a time; under reduced motion they draw at once.
 */
function buildOption(days: Day[], label: string, scheme: Scheme, animate: boolean) {
  const colors = PALETTE[scheme];
  const unscored = days.map((day) => Math.max(0, day.conversations - day.hot - day.warm - day.cold));
  const bar = (name: string, data: number[], color: string, extra: object = {}) => ({
    name,
    type: "bar" as const,
    stack: "conversations",
    data: data.map(orGap),
    barMaxWidth: 28,
    itemStyle: { color, ...extra },
    emphasis: { disabled: true },
  });
  return {
    aria: { enabled: true, label: { description: label }, decal: { show: true } },
    animation: animate,
    animationDuration: 700,
    animationEasing: "cubicOut" as const,
    animationDelay: (index: number) => index * 35,
    grid: { left: 8, right: 8, top: 40, bottom: 8, containLabel: true },
    legend: { top: 0, left: 0, itemWidth: 10, itemHeight: 10, icon: "rect" },
    tooltip: {
      trigger: "axis" as const,
      axisPointer: { type: "shadow" as const, shadowStyle: { color: colors.rule, opacity: 0.4 } },
    },
    xAxis: {
      type: "category" as const,
      data: days.map((day) => formatDay(day.day)),
      axisLabel: { hideOverlap: true },
    },
    yAxis: { type: "value" as const, minInterval: 1 },
    series: [
      bar(
        "Hot",
        days.map((day) => day.hot),
        colors.ember,
      ),
      bar(
        "Warm",
        days.map((day) => day.warm),
        colors["ink-2"],
      ),
      bar(
        "Cold",
        days.map((day) => day.cold),
        colors.dust,
      ),
      bar("Not scored", unscored, "transparent", { borderColor: colors.dust, borderWidth: 1 }),
    ],
  };
}

/**
 * Conversations per day, stacked by the tier each reached. ECharts is loaded only here, on
 * the owner view, and only the bar chart and the components it uses are registered.
 */
export function DailyChart({ days, label }: { days: Day[]; label: string }) {
  const container = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = container.current;
    if (!element) return;
    let disposed = false;
    let chart: EChartsType | undefined;
    const dark = window.matchMedia("(prefers-color-scheme: dark)");
    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    const observer = new ResizeObserver(() => chart?.resize());
    const scheme = (): Scheme => (dark.matches ? "dark" : "light");

    const render = () => {
      if (!chart) return;
      chart.setTheme(THEME_NAME[scheme()]);
      chart.setOption(buildOption(days, label, scheme(), !still.matches), true);
    };

    void (async () => {
      const [core, charts, components, renderers] = await Promise.all([
        import("echarts/core"),
        import("echarts/charts"),
        import("echarts/components"),
        import("echarts/renderers"),
      ]);
      if (disposed) return;
      core.use([
        charts.BarChart,
        components.GridComponent,
        components.LegendComponent,
        components.TooltipComponent,
        components.AriaComponent,
        renderers.SVGRenderer,
      ]);
      const fontFamily = getComputedStyle(document.body).fontFamily;
      for (const name of ["light", "dark"] as const) {
        core.registerTheme(THEME_NAME[name], chartTheme(PALETTE[name], fontFamily));
      }
      chart = core.init(element, THEME_NAME[scheme()], { renderer: "svg", locale: "EN" });
      chart.setOption(buildOption(days, label, scheme(), !still.matches), true);
      observer.observe(element);
    })();

    dark.addEventListener("change", render);
    return () => {
      disposed = true;
      dark.removeEventListener("change", render);
      observer.disconnect();
      chart?.dispose();
    };
  }, [days, label]);

  return <div ref={container} role="img" aria-label={label} className="h-72 w-full" />;
}
