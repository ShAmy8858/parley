import { expect, type Locator, type Page } from "@playwright/test";

export const E2E_ADMIN = { username: "owner", password: "e2e-owner-password" };

/** The PRD's 60-second demo, one visitor message per step. */
export const DEMO_SCRIPT = [
  "bijli ka bill 45 hazar ata hai, solar lagwana hai",
  "apni chhat hai",
  "ghar ke liye",
  "Islamabad",
  "is mahine",
  "mera naam Ayesha Khan hai",
  "0300 1234567",
  "haan",
] as const;

/**
 * Wait until no finite CSS animation or transition is running, so a check sees the page at
 * rest rather than a reveal half-faded in. The marquee loops forever and is left out.
 */
export async function settled(page: Page): Promise<void> {
  // Scroll-driven reveals start a frame after the scroll that triggers them.
  await page.waitForTimeout(150);
  await page.waitForFunction(() =>
    document
      .getAnimations()
      .every(
        (animation) => animation.playState !== "running" || animation.effect?.getComputedTiming().endTime === Infinity,
      ),
  );
}

/** Send a message and wait until its reply has streamed to the end. */
export async function say(page: Page, text: string): Promise<void> {
  const reply = page.waitForResponse(
    (response) => response.url().endsWith("/chat") && response.request().method() === "POST",
  );
  const input = page.getByLabel("Your message");
  await input.fill(text);
  await input.press("Enter");
  await (await reply).finished();
  await expect(page.getByText("Reading your message")).toHaveCount(0);
}

/**
 * Run checks against the lead record: the side panel on desktop, the sheet on a phone
 * (opened for the checks and closed after).
 */
export async function inRecord(page: Page, isMobile: boolean, check: (record: Locator) => Promise<void>) {
  if (!isMobile) {
    await check(page.getByRole("complementary", { name: "Lead record" }));
    return;
  }
  await page.getByRole("button", { name: /^Lead record/ }).click();
  const sheet = page.getByRole("dialog", { name: "Lead record" });
  await expect(sheet).toBeVisible();
  await check(sheet);
  await page.keyboard.press("Escape");
  await expect(sheet).toBeHidden();
}
