import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

/**
 * tailwind-merge has to be told the theme's own text sizes (globals.css, @theme), or it reads
 * `text-h2` as a colour and drops it when a `text-ink-2` follows.
 */
const twMerge = extendTailwindMerge({
  extend: {
    theme: { text: ["hero", "display", "h2", "h3", "chat", "mono"] },
  },
});

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
