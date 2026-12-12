"use client";

import type { EChartsType } from "echarts/core";
import { useEffect, useRef } from "react";

import { CHART_COLORS, type ChartColors } from "@/features/admin/chart-theme";
import type { Day } from "@/features/admin/schema";
import { formatDay } from "@/lib/format";

/** Zero becomes a gap, so an empty day draws nothing (not a hairline from the outlined series). */
const orGap = (value: number) => (value > 0 ? value : null);

// The PRD allows two movements on the whole site (field type-in and the stamp), so the chart
// draws without animation.
function buildOption(days: Day[], label: string, colors: ChartColors, fontFamily: string) {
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
    textStyle: { fontFamily, color: colors["ink-2"] },
    animation: false,
    grid: { left: 8, right: 8, top: 40, bottom: 8, containLabel: true },
    legend: {
      top: 0,
      left: 0,
      itemWidth: 10,
      itemHeight: 10,
      icon: "rect",
      textStyle: { color: colors.ink, fontFamily },
    },
    tooltip: {
      trigger: "axis" as const,
      axisPointer: { type: "shadow" as const, shadowStyle: { color: colors.rule, opacity: 0.4 } },
      backgroundColor: colors.paper,
      borderColor: colors.rule,
      textStyle: { color: colors.ink, fontFamily },
    },
    xAxis: {
      type: "category" as const,
      data: days.map((day) => formatDay(day.day)),
      axisLine: { lineStyle: { color: colors.rule } },
      axisTick: { show: false },
      axisLabel: { color: colors["ink-2"], hideOverlap: true },
    },
    yAxis: {
      type: "value" as const,
      minInterval: 1,
      axisLabel: { color: colors["ink-2"] },
      splitLine: { lineStyle: { color: colors.rule } },
    },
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
    const observer = new ResizeObserver(() => chart?.resize());

    const render = () => {
      const colors = CHART_COLORS[dark.matches ? "dark" : "light"];
      const fontFamily = getComputedStyle(document.body).fontFamily;
      chart?.setOption(buildOption(days, label, colors, fontFamily), true);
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
      chart = core.init(element, undefined, { renderer: "svg", locale: "EN" });
      render();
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
