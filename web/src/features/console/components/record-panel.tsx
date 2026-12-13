import { CrmBlock } from "@/features/console/components/crm-block";
import { EstimateBlock } from "@/features/console/components/estimate-block";
import { FieldRow } from "@/features/console/components/field-row";
import { ScoreBlock } from "@/features/console/components/score-block";
import { FIELD_LABELS, listInWords, SERVICE_AREA } from "@/features/console/content";
import type { Field, Lead } from "@/features/console/schema";

const TOTAL_FIELDS = FIELD_LABELS.size;

export function recordStatus(lead: Lead | null): string {
  if (!lead || lead.captured === 0) return "Nothing captured yet";
  switch (lead.phase) {
    case "CONFIRM":
      return "Waiting for the visitor to confirm";
    case "HANDOFF":
      return "Handed to sales";
    case "DONE":
      return "Confirmed";
    default:
      return `Collecting, ${lead.captured} of ${lead.total} fields`;
  }
}

/** Placeholder rows in collection order, shown before the first message. */
const EMPTY_FIELDS: Field[] = [...FIELD_LABELS].map(([name, label]) => ({
  name,
  label,
  value: null,
  display: null,
  source: null,
}));

type RecordBodyProps = {
  lead: Lead | null;
  crmLabel: string | null;
  freshFields: string[];
  messageNumbers: Map<string, number>;
  activeField: string | null;
  onActivate: (field: string | null) => void;
  onShowSource: (field: Field) => void;
};

export function RecordBody({
  lead,
  crmLabel,
  freshFields,
  messageNumbers,
  activeField,
  onActivate,
  onShowSource,
}: RecordBodyProps) {
  const fields = lead?.fields ?? EMPTY_FIELDS;
  const outside = lead?.service_area && lead.service_area.in_area !== true ? lead.service_area : null;
  return (
    <div data-lenis-prevent className="min-h-0 overflow-y-auto px-5 pt-4 pb-8 md:px-8">
      {(!lead || lead.captured === 0) && (
        <p className="mb-3 max-w-prose text-sm text-ink-2">
          Fields appear here as the visitor mentions them, each with the message it came from.
        </p>
      )}
      <dl aria-label={`Fields, ${lead?.captured ?? 0} of ${TOTAL_FIELDS} captured`}>
        {fields.map((field) => (
          <FieldRow
            key={field.name}
            field={field}
            messageNumber={field.source ? (messageNumbers.get(field.source.message_id) ?? null) : null}
            fresh={freshFields.includes(field.name)}
            active={activeField === field.name}
            onActivate={onActivate}
            onShowSource={onShowSource}
          />
        ))}
      </dl>
      {outside && (
        <p className="mt-3 max-w-prose text-sm text-ink-2">
          {outside.in_area === false
            ? `${outside.city} is outside the service area. Roshni Solar installs in ${listInWords(SERVICE_AREA)}.`
            : `${outside.city} is not a city Parley knows, so sales will check whether Roshni Solar installs there.`}
        </p>
      )}
      <EstimateBlock estimate={lead?.estimate ?? null} />
      <ScoreBlock score={lead?.score ?? null} />
      <CrmBlock lead={lead} crmLabel={crmLabel} />
    </div>
  );
}
