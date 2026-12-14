// Surface 01 and the page-level rows of spec 1.2's matrix, in all three browsers.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

const CSP =
  "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; " +
  "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; " +
  "base-uri 'self'; form-action 'self'; frame-ancestors 'none'";

const TEASERS = ["Første jobb", "Konsert lørdag?", "Kredittkort fra 18"];

/**
 * The mirror-selfie scene in the hero (Story 2.6, part 2): one image named by the mockup's
 * alt, no marker, and the three teasers as plain text in a list outside the image, inside
 * the scene's box. From 860px the scene stands right of the text; below, under the buttons.
 */
async function expectSceneWithTeasers(page: Page, width: number) {
  const image = page.getByRole("img", { name: "En ungdom tar speilselfie på rommet sitt." });
  await expect(image).toBeVisible();
  await expect(page.getByTestId("scene-marker")).toHaveCount(0);

  const stickers = page.getByTestId("scene-stickers");
  await expect(stickers.getByRole("listitem")).toHaveText(TEASERS);
  await expect(stickers.getByRole("link")).toHaveCount(0);
  for (const text of TEASERS) await expect(stickers.getByText(text)).toBeVisible();
  expect(
    await image.evaluate((el, list) => el.contains(list), await stickers.elementHandle()),
  ).toBe(false);

  const scene = (await page.getByTestId("scene").boundingBox())!;
  const list = (await stickers.boundingBox())!;
  expect(list.x).toBeGreaterThanOrEqual(scene.x);
  expect(list.y).toBeGreaterThanOrEqual(scene.y);
  expect(list.x + list.width).toBeLessThanOrEqual(scene.x + scene.width);
  expect(list.y + list.height).toBeLessThanOrEqual(scene.y + scene.height);

  const buttons = (await page.getByRole("link", { name: "Logg inn" }).boundingBox())!;
  if (width >= 860) expect(scene.x).toBeGreaterThan(buttons.x + buttons.width);
  else expect(scene.y).toBeGreaterThan(buttons.y + buttons.height);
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
      await expect(page.getByRole("heading", { level: 1 })).toHaveText(
        "Gjør de kostbare feilene her.",
      );
      await expect(
        page.getByText(
          "Lev livet fra du er 15 år til du fyller 20 år, én måned om gangen. Alt koster tid eller penger, og du ser alltid hvorfor.",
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
      await expectSceneWithTeasers(page, width);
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

// Story 2.6's criterion names 768px too, which WIDTHS doesn't hold: the tablet width, still
// one column under the 860px break.
test.describe("first screen at 768px", () => {
  test.use({ viewport: { width: 768, height: 800 } });

  test("shows the scene with no horizontal scroll and no serious axe findings", async ({
    page,
  }) => {
    await page.goto("/");
    await expectSceneWithTeasers(page, 768);
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
  });
});

// The stickers' stuck-on look (DESIGN «Stuck on», «Sticker»): tilted by position and
// straightened on hover with motion on. Reduced motion is checked in the motion test below.
test("the stickers tilt by position and straighten on hover", async ({ page }) => {
  await page.goto("/");
  const stickers = page.getByTestId("scene-stickers");
  const rotations = await stickers
    .getByRole("listitem")
    .evaluateAll((items) => items.map((li) => getComputedStyle(li.firstElementChild!).rotate));
  expect(rotations).toEqual(["-3deg", "2deg", "-2deg"]);

  const sticker = stickers.getByText("Konsert lørdag?");
  await sticker.hover();
  await expect
    .poll(() => sticker.evaluate((el) => getComputedStyle(el).rotate))
    .toMatch(/^0(deg)?$/);
});

// No page passes a long sticker yet, so the test swaps a teaser's text in place: at 320px it
// wraps inside the scene, 10px from its left edge, and never reaches past it.
test.describe("a long sticker at 320px", () => {
  test.use({ viewport: { width: 320, height: 800 } });

  test("wraps inside the scene", async ({ page }) => {
    await page.goto("/");
    const sticker = page.getByTestId("scene-stickers").getByText("Kredittkort fra 18");
    const before = (await sticker.boundingBox())!;
    await sticker.evaluate((el) => {
      el.lastChild!.textContent =
        "Kredittkort fra 18 år, med en rente som er altfor høy for de fleste";
    });
    const scene = (await page.getByTestId("scene").boundingBox())!;
    const after = (await sticker.boundingBox())!;
    expect(after.height).toBeGreaterThan(before.height);
    expect(after.x).toBeGreaterThanOrEqual(scene.x + 8);
    expect(after.x + after.width).toBeLessThanOrEqual(scene.x + scene.width);
  });
});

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

test("«Lag bruker» is reached by keyboard and shows the focus ring", async ({
  page,
  browserName,
}) => {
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
  if (!reached) {
    // Playwright's WebKit on Windows skips links on Tab, as Safari does until the user turns
    // on «Press Tab to highlight each item», and has no Option key to reach them (#204).
    // That is the browser's setting, not the page's: the link is a plain <a href>, and
    // Chromium, Firefox and WebKit on Linux (CI) reach it above, so only WebKit on Windows
    // may land here. A key press puts the page in keyboard mode and the link takes focus, so
    // the ring below is still checked.
    expect(`${browserName} on ${process.platform}`).toBe("webkit on win32");
    await page.keyboard.press("Tab");
    await primary.focus();
  }
  await expect(primary).toBeFocused();
  expect(await primary.evaluate((el) => el.matches(":focus-visible"))).toBe(true);

  const ring = await primary.evaluate((el) => {
    const style = getComputedStyle(el);
    return {
      outlineStyle: style.outlineStyle,
      outlineWidth: style.outlineWidth,
      boxShadow: style.boxShadow,
    };
  });
  expect(ring.outlineStyle).toBe("solid");
  // The ring is 3px. Firefox on a scaled Windows display snaps it to whole device pixels and
  // reports e.g. 2.35px (#204), so Firefox there may round it down, by less than one CSS
  // pixel. Everywhere else, CI included, the ring must be exactly 3px.
  if (browserName === "firefox" && process.platform === "win32") {
    const width = parseFloat(ring.outlineWidth);
    expect(width).toBeGreaterThan(2);
    expect(width).toBeLessThanOrEqual(3);
  } else {
    expect(ring.outlineWidth).toBe("3px");
  }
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

  // A hovered sticker keeps its tilt and doesn't lift: no straightening under reduced motion.
  const sticker = page.getByTestId("scene-stickers").getByText("Første jobb");
  await sticker.hover();
  const hovered = await sticker.evaluate((el) => {
    const style = getComputedStyle(el);
    return { rotate: style.rotate, translate: style.translate };
  });
  expect(hovered.rotate).toBe("-3deg");
  expect(hovered.translate).toBe("none");
});
