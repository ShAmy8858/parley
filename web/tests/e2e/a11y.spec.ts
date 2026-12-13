import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

import { E2E_ADMIN, say, settled } from "./helpers";

const WCAG = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

async function expectNoViolations(page: Page) {
  await settled(page);
  const results = await new AxeBuilder({ page }).withTags(WCAG).analyze();
  expect(results.violations.map((violation) => `${violation.id}: ${violation.help}`)).toEqual([]);
}

for (const colorScheme of ["light", "dark"] as const) {
  test.describe(`${colorScheme} theme`, () => {
    test.use({ colorScheme });

    test("the console, mid-conversation", async ({ page, isMobile }) => {
      await page.goto("/");
      await expectNoViolations(page);
      await say(page, "Rawalpindi mein apna ghar hai, bill 30 hazar");
      await expectNoViolations(page);
      if (isMobile) {
        await page.getByRole("button", { name: /^Lead record/ }).click();
        await expect(page.getByRole("dialog", { name: "Lead record" })).toBeVisible();
        await expectNoViolations(page);
      }
    });

    test("every section of the home page", async ({ page }) => {
      // With reduced motion nothing waits to be revealed, so the check sees every section.
      await page.emulateMedia({ reducedMotion: "reduce" });
      await page.goto("/");
      await expectNoViolations(page);
    });

    test("the privacy page", async ({ page }) => {
      await page.goto("/privacy");
      await expectNoViolations(page);
    });

    test("the not-found page", async ({ page }) => {
      await page.goto("/no-such-page");
      await expectNoViolations(page);
    });

    test.describe("owner view", () => {
      test.use({ httpCredentials: { ...E2E_ADMIN, send: "always" } });

      test("is accessible", async ({ page }) => {
        await page.goto("/admin");
        await expect(page.getByRole("heading", { level: 1, name: "Owner view" })).toBeVisible();
        await expectNoViolations(page);
      });
    });
  });
}

test("the content security policy blocks nothing the site itself uses", async ({ page }) => {
  await page.addInitScript(() => {
    const seen: string[] = [];
    Object.assign(window, { __cspViolations: seen });
    document.addEventListener("securitypolicyviolation", (event) => {
      seen.push(`${event.violatedDirective} ${event.blockedURI} ${event.sourceFile}:${event.lineNumber}`);
    });
  });
  await page.goto("/");
  await say(page, "bijli ka bill 45 hazar ata hai, solar lagwana hai");
  const violations = await page.evaluate(() => (window as unknown as { __cspViolations: string[] }).__cspViolations);
  expect(violations).toEqual([]);
});

test.describe("no page scrolls sideways", () => {
  test.use({ httpCredentials: { ...E2E_ADMIN, send: "always" } });

  for (const path of ["/", "/privacy", "/admin"]) {
    test(path, async ({ page }) => {
      if (path === "/admin") {
        // Fill the owner view's tables first: wide tables are what used to push it out.
        await page.goto("/");
        await say(page, "Rawalpindi mein apna ghar hai, bill 30 hazar");
      }
      await page.goto(path);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      const widths = await page.evaluate(() => [
        document.documentElement.scrollWidth,
        document.documentElement.clientWidth,
      ]);
      expect(widths[0]).toBeLessThanOrEqual(widths[1] ?? 0);
    });
  }
});
