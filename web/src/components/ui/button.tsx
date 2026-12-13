import { cva, type VariantProps } from "class-variance-authority";
import type { ButtonHTMLAttributes } from "react";

import { cn } from "@/lib/cn";

/**
 * Primary and secondary use the fill recipe in globals.css (.btn-fill): the colour floods in
 * from two corners on hover and the button darkens on press. Quiet is a text link whose
 * underline draws in.
 */
export const buttonVariants = cva(
  "inline-flex shrink-0 items-center justify-center gap-2 rounded-sm font-medium whitespace-nowrap",
  {
    variants: {
      variant: {
        primary: "btn-fill btn-primary",
        secondary: "btn-fill",
        quiet: "link-draw rounded-none text-ink-2 hover:text-ink",
      },
      size: {
        md: "h-11 px-5 text-base",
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
