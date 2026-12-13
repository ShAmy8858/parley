import { expect, test } from "@playwright/test";

import { DEMO_SCRIPT, inRecord, say } from "./helpers";

test("the demo script fills the record, scores it hot and writes it to the CRM", async ({ page, isMobile }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: /^Solar enquiries/ })).toBeVisible();
  await page.getByRole("link", { name: "Talk to Roshni Solar" }).click();
  await expect(page.getByRole("heading", { level: 2, name: "Talk to Roshni Solar" })).toBeInViewport();
  await expect(page.getByText("What is your monthly electricity bill, roughly?")).toBeVisible();

  const [first, ...rest] = DEMO_SCRIPT;
  const reply = page.waitForResponse((response) => response.url().endsWith("/chat"));
  await page.getByRole("button", { name: first }).click();
  await (await reply).finished();

  // The words the bill came from are underlined, and the record says which message.
  await expect(page.locator("#try mark.source-mark", { hasText: "45 hazar" })).toBeVisible();
  await inRecord(page, isMobile, async (record) => {
    await expect(record).toContainText("PKR 45,000");
    await expect(record.getByRole("button", { name: "msg 1: show where Monthly bill came from" })).toBeVisible();
  });

  for (const message of rest.slice(0, 3)) await say(page, message);
  await inRecord(page, isMobile, async (record) => {
    await expect(record).toContainText("7 kW");
    await expect(record).toContainText("PKR 0.98 million");
    await expect(record).toContainText("2.3 years");
  });

  for (const message of rest.slice(3, 6)) await say(page, message);
  await inRecord(page, isMobile, async (record) => {
    await expect(record).toContainText("0300 1234567");
    await expect(record).toContainText("Waiting for the visitor to confirm");
  });

  await say(page, rest[6] as string);
  await inRecord(page, isMobile, async (record) => {
    await expect(record.getByText("100", { exact: true })).toBeVisible();
    await expect(record.getByText("Hot", { exact: true })).toBeVisible();
    await expect(record.getByText("Written to CRM")).toBeVisible({ timeout: 30_000 });
    await expect(record).toContainText("Sales was alerted");
  });
  if (isMobile) {
    await expect(page.getByRole("button", { name: /^Lead record/ })).toContainText("7 of 7 fields, Hot, in the CRM");
  }
});

test("a reload keeps the conversation, and start over clears it", async ({ page }) => {
  await page.goto("/");
  await say(page, "my bill is about 30k");
  await page.reload();
  await expect(page.getByText("my bill is about 30k")).toBeVisible();
  await expect(page.locator("#try mark.source-mark", { hasText: "30k" })).toBeVisible();

  await page.getByRole("button", { name: "Start over" }).click();
  await expect(page.getByText("my bill is about 30k")).toHaveCount(0);
  await expect(page.getByRole("button", { name: DEMO_SCRIPT[0] })).toBeVisible();
  await page.reload();
  await expect(page.getByText("my bill is about 30k")).toHaveCount(0);
});

test("focusing a record field highlights the words it came from", async ({ page, isMobile }) => {
  test.skip(isMobile, "the sheet covers the transcript on phones; the next test covers them");
  await page.goto("/");
  await say(page, "Rawalpindi mein apna ghar hai, bill 30 hazar");
  const source = page.getByRole("button", { name: "msg 1: show where City came from" });
  await source.focus();
  await expect(page.locator("#try mark.source-mark", { hasText: "Rawalpindi" })).toHaveAttribute("data-active", "true");
});

test("on a phone, tapping msg 1 closes the sheet and shows the words", async ({ page, isMobile }) => {
  test.skip(!isMobile, "phones only: on a desktop the record and transcript sit side by side");
  await page.goto("/");
  await say(page, "Rawalpindi mein apna ghar hai, bill 30 hazar");
  await page.getByRole("button", { name: /^Lead record/ }).click();
  const sheet = page.getByRole("dialog", { name: "Lead record" });
  await sheet.getByRole("button", { name: "msg 1: show where City came from" }).click();
  await expect(sheet).toBeHidden();
  const mark = page.locator("#try mark.source-mark", { hasText: "Rawalpindi" });
  await expect(mark).toHaveAttribute("data-active", "true");
  await expect(mark).toBeInViewport();
  // Focus goes to the message, not back to the button that opened the sheet, and the
  // composer stays on screen.
  const message = page.locator("#try li", { has: page.locator("mark.source-mark", { hasText: "Rawalpindi" }) });
  await expect(message).toBeFocused();
  await expect(page.getByLabel("Your message")).toBeInViewport();
});

test("an empty message cannot be sent", async ({ page }) => {
  await page.goto("/");
  const send = page.getByRole("button", { name: "Send", exact: true });
  await expect(send).toBeDisabled();
  await page.getByLabel("Your message").fill("   ");
  await expect(send).toBeDisabled();
});
