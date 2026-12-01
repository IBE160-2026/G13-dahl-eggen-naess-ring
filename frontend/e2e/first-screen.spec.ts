// Surface 01 and the page-level rows of spec 1.2's matrix, in all three browsers.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

const WIDTHS = [320, 390, 900, 1280];
const AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];
const CSP =
  "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; " +
  "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; " +
  "base-uri 'self'; form-action 'self'; frame-ancestors 'none'";

/** Records every request to another origin (NFR-3) and every font request. */
function watchRequests(page: Page, baseURL: string) {
  const origin = new URL(baseURL).origin;
  const offOrigin: string[] = [];
  const fonts: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.protocol === "data:" || url.protocol === "blob:") return;
    if (url.origin !== origin) offOrigin.push(request.url());
    else if (url.pathname.endsWith(".woff2")) fonts.push(url.pathname);
  });
  return { offOrigin, fonts };
}

async function expectNoHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
}

async function expectNoSeriousAxeFindings(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze();
  const serious = results.violations.filter(
    (v) => v.impact === "serious" || v.impact === "critical",
  );
  expect(serious.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
}

/** The one polite live region (AD-19): no other element of ours announces. Next.js mounts its
 *  own route announcer (`#__next-route-announcer__`, assertive, in a shadow root) that the app
 *  can't configure; it is the only exception allowed here. */
async function expectOneLiveRegion(page: Page) {
  const ours = page.locator(
    ':is([aria-live], [role="status"], [role="alert"]):not(#__next-route-announcer__)',
  );
  await expect(ours).toHaveCount(1);
  await expect(ours).toHaveAttribute("aria-live", "polite");
  const all = page.locator('[aria-live], [role="status"], [role="alert"]');
  expect(await all.count()).toBeLessThanOrEqual(2);
}

for (const width of WIDTHS) {
  test.describe(`first screen at ${width}px`, () => {
    test.use({ viewport: { width, height: 800 } });

    test("shows surface 01 from one origin", async ({ page, baseURL }) => {
      const requests = watchRequests(page, baseURL!);
      const response = await page.goto("/");
      expect(response?.status()).toBe(200);

      await expect(page).toHaveTitle("Velkommen · LifeMode");
      await expect(page.locator("html")).toHaveAttribute("lang", "nb");
      await expect(page.getByText("LifeMode", { exact: true })).toBeVisible();
      await expect(page.getByRole("heading", { level: 1 })).toHaveText("Gjør de dyre feilene her.");
      await expect(
        page.getByText(
          "Lev fra 15 til 20, én måned om gangen. Alt koster tid eller penger, og du ser alltid hvorfor.",
        ),
      ).toBeVisible();
      await expect(page.getByRole("link", { name: "Lag bruker" })).toHaveAttribute(
        "href",
        "/ny-bruker",
      );
      await expect(page.getByRole("link", { name: "Logg inn" })).toHaveAttribute(
        "href",
        "/logg-inn",
      );
      // No tabs or rail on 01.
      await expect(page.getByRole("navigation")).toHaveCount(0);
      await expectNoHorizontalScroll(page);
      await expectOneLiveRegion(page);

      // The heading is set in the self-hosted Bricolage, loaded from this origin.
      const headingFontLoaded = await page.evaluate(async () => {
        await document.fonts.ready;
        const h1 = document.querySelector("h1")!;
        const family = getComputedStyle(h1).fontFamily.split(",")[0].trim().replace(/['"]/g, "");
        return [...document.fonts].some(
          (face) => face.family.replace(/['"]/g, "") === family && face.status === "loaded",
        );
      });
      expect(headingFontLoaded).toBe(true);

      // Kalam, the marker face, loads from this origin too.
      const kalamFaces = await page.evaluate(async () => {
        // Only the first family: next/font adds «kalam Fallback» (src: local(Arial)), which
        // fails to load where Arial isn't installed (the Linux CI runner) and rejects load().
        const family = getComputedStyle(document.documentElement)
          .getPropertyValue("--font-kalam")
          .split(",")[0]
          .trim();
        const faces = await document.fonts.load(`700 16px ${family}`);
        return faces.length;
      });
      expect(kalamFaces).toBeGreaterThanOrEqual(1);
      await page.waitForLoadState("load");
      expect(requests.fonts.length).toBeGreaterThanOrEqual(2);
      expect(requests.offOrigin).toEqual([]);
    });

    test("has no serious or critical axe findings", async ({ page }) => {
      await page.goto("/");
      await expectNoSeriousAxeFindings(page);
    });

    test("shows the Norwegian not-found page", async ({ page, baseURL }) => {
      const requests = watchRequests(page, baseURL!);
      const response = await page.goto("/finnes-ikke");
      expect(response?.status()).toBe(404);
      await expect(page).toHaveTitle("Fant ikke siden · LifeMode");
      await expect(page.getByRole("heading", { level: 1 })).toHaveText("Denne siden finnes ikke.");
      await expect(page.getByRole("link", { name: "Til forsiden" })).toHaveAttribute("href", "/");
      await expectNoHorizontalScroll(page);
      await expectOneLiveRegion(page);
      await expectNoSeriousAxeFindings(page);
      expect(requests.offOrigin).toEqual([]);
    });
  });
}

// The /api half checks Caddy's routing (/api never reaches Next); next.config.test.ts checks
// the CSP's `source` itself.
test("every page carries the CSP, and /api does not", async ({ request }) => {
  for (const path of ["/", "/finnes-ikke"]) {
    const response = await request.get(path);
    expect(response.headers()["content-security-policy"]).toBe(CSP);
  }
  const api = await request.get("/api/health");
  expect(api.headers()["content-security-policy"]).toBeUndefined();
});

test("«Lag bruker» is reached by keyboard and shows the focus ring", async ({ page }) => {
  await page.goto("/");
  const primary = page.getByRole("link", { name: "Lag bruker" });

  // Tab from the top of the page. WebKit on macOS skips links on plain Tab (as Safari does),
  // so fall back to Alt+Tab there.
  async function reachByKeyboard(key: string) {
    await page.locator("body").focus();
    for (let i = 0; i < 10; i++) {
      await page.keyboard.press(key);
      if (await primary.evaluate((el) => el === document.activeElement)) return true;
    }
    return false;
  }
  const reached = (await reachByKeyboard("Tab")) || (await reachByKeyboard("Alt+Tab"));
  expect(reached).toBe(true);
  await expect(primary).toBeFocused();

  const ring = await primary.evaluate((el) => {
    const style = getComputedStyle(el);
    return {
      outlineStyle: style.outlineStyle,
      outlineWidth: style.outlineWidth,
      boxShadow: style.boxShadow,
    };
  });
  expect(ring.outlineStyle).toBe("solid");
  expect(ring.outlineWidth).toBe("3px");
  expect(ring.boxShadow).not.toBe("none");

  const box = await primary.boundingBox();
  expect(box!.height).toBeGreaterThanOrEqual(44);
});

test("motion is off under prefers-reduced-motion", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  const durations = await page.getByRole("link", { name: "Lag bruker" }).evaluate((el) => {
    const style = getComputedStyle(el);
    return [style.transitionDuration, style.animationName];
  });
  expect(durations[0].split(",").every((d) => parseFloat(d) === 0)).toBe(true);
  expect(durations[1]).toBe("none");
});
