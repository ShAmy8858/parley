import showcase from "@/content/showcase.json";
import { MarqueeBand } from "@/features/landing/marquee-band";
import { segmentMessage } from "@/features/console/segments";

/**
 * Messages from the Roman Urdu test set, each with the words the reader quoted underlined and
 * the field it filled. Read by the agent's own rule-based reader when the content is exported.
 */
export function Phrasings() {
  return (
    <section aria-labelledby="phrasings-title" className="border-b border-rule py-5">
      <MarqueeBand
        label="Test-set messages and the fields they filled"
        heading={
          <h2 id="phrasings-title" className="font-sans text-sm font-normal text-ink-2">
            From the test set: what visitors type, the words Parley quotes, and the field each fills
          </h2>
        }
      >
        {showcase.marquee.map((message) => (
          <li
            key={message.text}
            className="flex shrink-0 items-baseline gap-5 border-r border-rule px-6 py-3 whitespace-nowrap md:px-8"
          >
            <span className="text-chat text-ink">
              {segmentMessage(
                message.text,
                message.spans.map(({ field, start, end, quote }) => ({ field, start, end, quote })),
              ).map((segment, index) =>
                segment.fields.length > 0 ? (
                  <mark key={index} className="source-mark">
                    {segment.text}
                  </mark>
                ) : (
                  <span key={index}>{segment.text}</span>
                ),
              )}
            </span>
            <span className="flex gap-4 font-mono text-mono">
              {message.spans.map((span) => (
                <span key={span.field}>
                  <span className="text-ink-2">{span.field}</span> <span className="text-ink">{span.display}</span>
                </span>
              ))}
            </span>
          </li>
        ))}
      </MarqueeBand>
    </section>
  );
}
