import { expect, test } from "@playwright/test";

test("the moving parts of the home page can be paused", async ({ page }) => {
  await page.goto("/");
  const band = page.getByRole("region", { name: "Test-set messages and the fields they filled" });
  await expect(band).toHaveAttribute("data-paused", "false");
  await page.getByRole("button", { name: "Pause the moving messages" }).click();
  await expect(band).toHaveAttribute("data-paused", "true");
  await expect(page.getByRole("button", { name: "Play the moving messages" })).toBeVisible();

  await page.getByRole("button", { name: "Pause the drawing" }).click();
  await expect(page.getByRole("button", { name: "Play the drawing" })).toBeVisible();
});

test.describe("under reduced motion", () => {
  test.use({ reducedMotion: "reduce" });

  test("nothing waits to be revealed and nothing loops", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("html")).not.toHaveAttribute("data-motion", "on");
    const hidden = await page.evaluate(() =>
      Array.from(document.querySelectorAll("[data-reveal], [data-split] .split-word > span"))
        .filter((element) => {
          const style = getComputedStyle(element);
          return style.opacity !== "1" || style.transform !== "none";
        })
        .map((element) => element.textContent?.slice(0, 40)),
    );
    expect(hidden).toEqual([]);
    await expect(page.getByRole("button", { name: "Pause the drawing" })).toHaveCount(0);
    const looping = await page.locator(".marquee-track").evaluate((track) => getComputedStyle(track).animationName);
    expect(looping).toBe("none");
  });
});

test("on a wide screen the pinned record follows the step in view", async ({ page, isMobile }) => {
  test.skip(isMobile, "phones show the finished record once, above the steps");
  await page.goto("/");
  const step = (index: number) => page.locator(`#how-it-works li[data-step="${index}"]`);
  const centre = async (index: number) => {
    await step(index).evaluate((element) => {
      const rect = element.getBoundingClientRect();
      window.scrollTo(0, window.scrollY + rect.top + rect.height / 2 - window.innerHeight / 2);
    });
    await expect(step(index)).toHaveAttribute("aria-current", "step");
  };

  await centre(2);
  await expect(page.locator("#how-it-works").getByText("asking now")).toBeVisible();
  await centre(5);
  await expect(page.locator("#how-it-works").getByText("Written to CRM")).toBeVisible();
});
