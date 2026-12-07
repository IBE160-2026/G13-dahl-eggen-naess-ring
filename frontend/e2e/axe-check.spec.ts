// The shared axe check itself (#256), on a static page with no stack: in Playwright's
// Firefox a role query followed by axe on a section named by `aria-labelledby` crashed
// the tab. The check must survive that order, and still read names from the id attribute.
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { expectNoSeriousAxeFindings } from "./helpers";

const PAGE = `<!doctype html><html lang="nb"><title>Sjekk</title><main>
  <section aria-labelledby="month"><h2 id="month">Denne måneden</h2><p>En rolig måned.</p></section>
  <button aria-labelledby="go"></button><span id="go">Fortsett</span>
</main></html>`;

test("a role query, then the axe check, then a role query again", async ({ page }) => {
  await page.setContent(PAGE);
  await expect(page.getByRole("region", { name: "Denne måneden" })).toBeVisible();
  await expectNoSeriousAxeFindings(page);
  await expect(page.getByRole("region", { name: "Denne måneden" })).toBeVisible();
});

test("after the axe check, a broken id reference is still found", async ({ page }) => {
  await page.setContent(PAGE);
  await expectNoSeriousAxeFindings(page);
  await page.evaluate(() => document.getElementById("go")!.removeAttribute("id"));
  const results = await new AxeBuilder({ page }).withRules(["button-name"]).analyze();
  expect(results.violations.map((v) => v.id)).toEqual(["button-name"]);
});
