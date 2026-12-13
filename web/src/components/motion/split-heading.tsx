import { Fragment, type CSSProperties } from "react";

import { cn } from "@/lib/cn";

type SplitHeadingProps = {
  as?: "h1" | "h2" | "h3";
  text: string;
  id?: string;
  className?: string;
  /** The hero's heading enters on load; every other one reveals as it scrolls into view. */
  hero?: boolean;
};

/**
 * A heading whose words rise through a mask, one after another. Screen readers get the
 * sentence whole; the split copy is hidden from them.
 */
export function SplitHeading({ as: Tag = "h2", text, id, className, hero = false }: SplitHeadingProps) {
  const words = text.split(" ");
  return (
    <Tag id={id} className={cn(hero && "split-hero", className)} data-split={hero ? undefined : ""}>
      <span className="sr-only">{text}</span>
      <span aria-hidden="true">
        {words.map((word, index) => (
          <Fragment key={index}>
            <span className="split-word">
              <span style={{ "--w": index } as CSSProperties}>{word}</span>
            </span>
            {index < words.length - 1 && " "}
          </Fragment>
        ))}
      </span>
    </Tag>
  );
}
