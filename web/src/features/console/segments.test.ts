import { describe, expect, it } from "vitest";

import { segmentMessage } from "@/features/console/segments";

const DEMO = "bijli ka bill 45 hazar ata hai, solar lagwana hai";

describe("segmentMessage", () => {
  it("marks the words a field came from", () => {
    const segments = segmentMessage(DEMO, [{ field: "monthly_bill_pkr", start: 14, end: 22, quote: "45 hazar" }]);
    expect(segments).toEqual([
      { text: "bijli ka bill ", fields: [] },
      { text: "45 hazar", fields: ["monthly_bill_pkr"] },
      { text: " ata hai, solar lagwana hai", fields: [] },
    ]);
  });

  it("keeps the whole text when there are no spans", () => {
    expect(segmentMessage("hello", [])).toEqual([{ text: "hello", fields: [] }]);
  });

  it("splits overlapping spans so each piece lists every field it belongs to", () => {
    const text = "apna ghar Islamabad";
    const segments = segmentMessage(text, [
      { field: "roof_ownership", start: 0, end: 9, quote: "apna ghar" },
      { field: "property_type", start: 5, end: 9, quote: "ghar" },
    ]);
    expect(segments).toEqual([
      { text: "apna ", fields: ["roof_ownership"] },
      { text: "ghar", fields: ["roof_ownership", "property_type"] },
      { text: " Islamabad", fields: [] },
    ]);
  });

  it("counts offsets in code points, as the API does, so an emoji does not shift the mark", () => {
    const text = "☀️🙂 bill 30k";
    // Python: len("☀️🙂 ") == 4 code points; JavaScript: 5 UTF-16 units.
    const segments = segmentMessage(text, [{ field: "monthly_bill_pkr", start: 9, end: 12, quote: "30k" }]);
    expect(segments.find((segment) => segment.fields.length)?.text).toBe("30k");
  });

  it("re-finds a span by its quote when the offsets are off, and drops it if the quote is missing", () => {
    expect(
      segmentMessage("bill is 45k", [{ field: "monthly_bill_pkr", start: 0, end: 3, quote: "45k" }]).find(
        (segment) => segment.fields.length,
      )?.text,
    ).toBe("45k");
    expect(segmentMessage("bill is 45k", [{ field: "city", start: 0, end: 4, quote: "Lahore" }])).toEqual([
      { text: "bill is 45k", fields: [] },
    ]);
  });
});
