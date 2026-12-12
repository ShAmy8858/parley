import { expect, test } from "@playwright/test";

import { DEMO_SCRIPT, E2E_ADMIN, inRecord, say } from "./helpers";

test("the owner view needs the password", async ({ request }) => {
  const anonymous = await request.get("/admin", { failOnStatusCode: false });
  expect(anonymous.status()).toBe(401);
  expect(anonymous.headers()["www-authenticate"]).toContain("Basic");

  const wrong = await request.get("/admin", {
    failOnStatusCode: false,
    headers: { Authorization: `Basic ${Buffer.from("owner:not-the-password").toString("base64")}` },
  });
  expect(wrong.status()).toBe(401);
});

test.describe("with the owner's password", () => {
  test.use({ httpCredentials: { ...E2E_ADMIN, send: "always" } });

  test("a CRM outage is retried, shown to the owner, and fixed with a retry", async ({ page, context }) => {
    await page.goto("/admin");
    await expect(page.getByRole("heading", { level: 1, name: "Owner view" })).toBeVisible();
    await page.getByRole("button", { name: "Turn the outage on" }).click();
    await expect(page.getByRole("status")).toContainText("Simulated CRM outage is on");

    const visitor = await context.newPage();
    await visitor.goto("/");
    for (const message of DEMO_SCRIPT) await say(visitor, message);
    await inRecord(visitor, false, async (record) => {
      await expect(record).toContainText(/Retrying, attempt 2 of 5/, { timeout: 30_000 });
    });

    await page.goto("/admin");
    const failing = page.getByRole("row", { name: /Ayesha Khan.*CRM write.*Retrying/ });
    await expect(failing).toBeVisible();
    await expect(failing).toContainText("Simulated CRM outage");
    await expect(page.getByRole("region", { name: "Hand-offs to sales" })).toContainText("Hot lead");

    await page.getByRole("button", { name: "Turn the outage off" }).click();
    await expect(page.getByRole("status")).toContainText("Simulated CRM outage is off");
    await page.getByRole("button", { name: /^Retry the CRM write for P-/ }).click();
    await expect(page.getByRole("status")).toContainText("written");

    await inRecord(visitor, false, async (record) => {
      await expect(record.getByText("Written to CRM")).toBeVisible({ timeout: 30_000 });
    });
  });
});
