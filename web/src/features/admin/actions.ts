"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import "@/lib/zod";
import { z } from "zod";

import { adminApi } from "@/features/admin/api";
import { retryNotice } from "@/features/admin/notices";

/**
 * Owner actions. They run on the server behind the owner-view password (src/middleware.ts),
 * and Next.js rejects server-action posts from other origins.
 */

function done(notice: string): never {
  revalidatePath("/admin");
  redirect(`/admin?notice=${encodeURIComponent(notice)}`);
}

const RetryForm = z.object({ id: z.uuid() });

export async function retryWrite(formData: FormData): Promise<void> {
  const parsed = RetryForm.safeParse({ id: formData.get("id") });
  if (!parsed.success) done("That write could not be found.");
  // The API resets the row, tries it once and answers with how that went.
  const result = await adminApi.retry(parsed.data.id);
  if (!result.ok) done(`Retry failed: ${result.message}`);
  done(retryNotice(result.data));
}

export async function drainQueue(): Promise<void> {
  const result = await adminApi.drain();
  if (!result.ok) done(`Drain failed: ${result.message}`);
  const { claimed, done: written, retrying, dead } = result.data;
  done(
    claimed === 0
      ? "Nothing was due."
      : `Processed ${claimed}: ${written} done, ${retrying} will retry, ${dead} failed for good.`,
  );
}

const FaultForm = z.object({ enabled: z.enum(["true", "false"]) });

export async function setCrmFault(formData: FormData): Promise<void> {
  const parsed = FaultForm.safeParse({ enabled: formData.get("enabled") });
  if (!parsed.success) done("Unknown switch position.");
  const result = await adminApi.setCrmFault(parsed.data.enabled === "true");
  if (!result.ok) done(`Switch failed: ${result.message}`);
  done(
    result.data.crm_down
      ? "Simulated CRM outage is on. New CRM writes will fail until you turn it off."
      : "Simulated CRM outage is off.",
  );
}
