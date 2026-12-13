"use client";

import Lenis from "lenis";
import { useEffect } from "react";

const TARGETS = "[data-reveal], [data-split]";

function onScreen(element: Element): boolean {
  const rect = element.getBoundingClientRect();
  return rect.top < window.innerHeight && rect.bottom > 0;
}

/**
 * Switches on the motion of a marketing page: blocks marked data-reveal fade and rise, and
 * headings marked data-split reveal word by word, once each as they enter the view. With
 * `smooth`, wheel scrolling is smoothed by Lenis (nested scrollers marked data-lenis-prevent
 * keep their native scroll). Under reduced motion it does nothing, so the page stays as the
 * server rendered it, with everything visible.
 */
export function MotionRoot({ smooth = false }: { smooth?: boolean }) {
  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
    const root = document.documentElement;
    let observer: IntersectionObserver | null = null;
    let lenis: Lenis | null = null;

    const stop = () => {
      observer?.disconnect();
      observer = null;
      lenis?.destroy();
      lenis = null;
      delete root.dataset.motion;
    };

    const start = () => {
      const targets = Array.from(document.querySelectorAll(TARGETS));
      // What is on screen already stays as it is; only what is below the fold waits for its turn.
      for (const element of targets) if (onScreen(element)) element.setAttribute("data-in", "");
      observer = new IntersectionObserver(
        (entries) => {
          for (const entry of entries) {
            if (!entry.isIntersecting) continue;
            entry.target.setAttribute("data-in", "");
            observer?.unobserve(entry.target);
          }
        },
        { rootMargin: "0px 0px -12% 0px" },
      );
      for (const element of targets) if (!element.hasAttribute("data-in")) observer.observe(element);
      root.dataset.motion = "on";
      if (smooth) {
        lenis = new Lenis({ autoRaf: true, anchors: true, allowNestedScroll: true, stopInertiaOnNavigate: true });
      }
    };

    const sync = () => {
      stop();
      if (!reduce.matches) start();
    };
    sync();
    reduce.addEventListener("change", sync);
    return () => {
      reduce.removeEventListener("change", sync);
      stop();
    };
  }, [smooth]);

  return null;
}
