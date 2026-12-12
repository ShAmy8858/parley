import agent from "@/content/agent.json";

/** Copy and facts owned by the API, exported to src/content by `app.cli export-content`. */
export const GREETING: string = agent.greeting;

export const FIELD_LABELS: ReadonlyMap<string, string> = new Map(
  agent.fields.map((field) => [field.name, field.label]),
);

export const SERVICE_AREA: readonly string[] = agent.service_area;

export function fieldLabel(name: string): string {
  return FIELD_LABELS.get(name) ?? name;
}

/** "Islamabad, Rawalpindi and Murree". */
export function listInWords(items: readonly string[]): string {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
}
