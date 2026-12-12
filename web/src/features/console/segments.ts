export type SourceSpan = { field: string; start: number; end: number; quote: string };
export type Segment = { text: string; fields: string[] };

/**
 * Split a visitor message into runs of text, each tagged with the fields whose source
 * words it belongs to. Offsets from the API count Unicode code points (Python string
 * indexes), so the text is sliced as code points, not UTF-16 units. A span whose offsets do
 * not match its quote is re-found by its quote, and dropped if the quote is not there.
 */
export function segmentMessage(text: string, spans: SourceSpan[]): Segment[] {
  const chars = Array.from(text);
  const valid = spans.flatMap((span) => {
    const fixed = alignSpan(chars, span);
    return fixed ? [fixed] : [];
  });
  if (valid.length === 0) return [{ text, fields: [] }];

  const cuts = new Set<number>([0, chars.length]);
  for (const span of valid) {
    cuts.add(span.start);
    cuts.add(span.end);
  }
  const points = [...cuts].sort((a, b) => a - b);

  const segments: Segment[] = [];
  for (let index = 0; index < points.length - 1; index += 1) {
    const from = points[index] as number;
    const to = points[index + 1] as number;
    const fields = valid.filter((span) => span.start <= from && span.end >= to).map((span) => span.field);
    const piece = chars.slice(from, to).join("");
    const last = segments.at(-1);
    if (last && sameFields(last.fields, fields)) last.text += piece;
    else segments.push({ text: piece, fields });
  }
  return segments;
}

function alignSpan(chars: string[], span: SourceSpan): SourceSpan | null {
  const inRange = span.start >= 0 && span.end <= chars.length && span.start < span.end;
  if (inRange && chars.slice(span.start, span.end).join("") === span.quote) return span;
  if (!span.quote) return null;
  const text = chars.join("");
  const at = text.toLowerCase().indexOf(span.quote.toLowerCase());
  if (at === -1) return null;
  const start = Array.from(text.slice(0, at)).length;
  return { ...span, start, end: start + Array.from(span.quote).length };
}

function sameFields(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((field, index) => field === b[index]);
}
