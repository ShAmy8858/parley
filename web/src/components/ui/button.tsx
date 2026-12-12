import { cva, type VariantProps } from "class-variance-authority";
import type { ButtonHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

export const buttonVariants = cva(
  [
    "inline-flex shrink-0 items-center justify-center gap-2 rounded-sm font-medium whitespace-nowrap",
    "transition-[background-color,border-color,color] duration-(--dur-press) ease-out",
    "disabled:cursor-not-allowed disabled:opacity-55",
  ],
  {
    variants: {
      variant: {
        primary: "bg-ink text-paper hover:bg-ink/85 active:bg-ink/75",
        secondary: "border border-dust bg-sheet text-ink hover:bg-tint active:bg-rule",
        quiet: "text-ink-2 underline-offset-4 hover:text-ink hover:underline",
      },
      size: {
        md: "h-11 px-4 text-base",
        sm: "h-9 px-3 text-sm",
        inline: "h-auto p-0 text-sm",
      },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

export type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonVariants>;

export function Button({ className, variant, size, type = "button", ...props }: ButtonProps) {
  return <button type={type} className={cn(buttonVariants({ variant, size }), className)} {...props} />;
}
