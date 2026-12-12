import { fieldLabel } from "@/features/console/content";
import { segmentMessage, type SourceSpan } from "@/features/console/segments";

type VisitorTextProps = {
  text: string;
  spans: SourceSpan[];
  activeField: string | null;
  onActivate: (field: string | null) => void;
};

/** A visitor message with the words each field came from underlined in Ember. */
export function VisitorText({ text, spans, activeField, onActivate }: VisitorTextProps) {
  return (
    <>
      {segmentMessage(text, spans).map((segment, index) => {
        if (segment.fields.length === 0) return <span key={index}>{segment.text}</span>;
        const labels = segment.fields.map(fieldLabel).join(" and ");
        return (
          <mark
            key={index}
            className="source-mark"
            data-active={activeField !== null && segment.fields.includes(activeField)}
            title={`Captured as ${labels}`}
            onMouseEnter={() => onActivate(segment.fields[0] ?? null)}
            onMouseLeave={() => onActivate(null)}
          >
            {segment.text}
          </mark>
        );
      })}
    </>
  );
}
