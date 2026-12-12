// The fixed tab bar and the hub's fixed CTA below 768 px (#324, #286; EXPERIENCE «Focus not
// obscured (2.4.11)», DESIGN «Focus ring»), against the compose stack. At 320 × 640, and at
// 320 × 640 with 200 % zoom (a 160 × 320 viewport, which is how the browser lays it out),
// tabbing from the top of /hjem (February, with the interest chip) and of /penger: no
// focused control or its ring is under the tab bar or the CTA, and once focus reaches the
// tab bar each tab's ring is inside the tab, so the screen's edge doesn't cut it and it
// doesn't spill over the page. The CTA sits 12 px (`--space-3`) above the tab bar.
//
// WebKit is left out: like Safari it skips links on plain Tab, so focus never reaches the
// tab bar, and Playwright's WebKit on Windows reaches no link at all (#204).
import { expect, test, type Page } from "@playwright/test";

const SIZES = [
  { width: 320, height: 640, label: "320 × 640" },
  { width: 160, height: 320, label: "320 × 640 at 200 %" },
];

/** Signs up, saves the whole gift and plays January, so the hub shows the interest chip. */
async function intoFebruary(page: Page) {
  const email = `e2e.fanelinje.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  await page.getByRole("button", { name: /Fortsett til februar/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Hjem, februar/ })).toBeFocused();
  await expect(page.getByRole("button", { name: /kr rente/ })).toBeVisible();
}

type Stop =
  | { where: "page"; name: string; covered: string[]; clearance: number; needed: number | null }
  | {
      where: "tabs";
      name: string;
      ring: { top: number; right: number; bottom: number; left: number };
      barTop: number;
      vw: number;
      vh: number;
    };

/** Where focus is now: a control on the page and the fixed bars over it or its ring, or a
 *  tab and the outer edge of its ring. */
async function focusStop(page: Page): Promise<Stop | null> {
  return page.evaluate(() => {
    const focused = document.activeElement as HTMLElement | null;
    if (!focused || focused === document.body || focused.tagName === "MAIN") return null;
    const name = (focused.getAttribute("aria-label") ?? focused.textContent ?? "").trim();
    const rect = focused.getBoundingClientRect();
    const style = getComputedStyle(focused);
    // How far the ring reaches outside the element: the outline, and a halo drawn outside.
    const outline = parseFloat(style.outlineOffset) + parseFloat(style.outlineWidth);
    const halo = style.boxShadow.includes("inset") ? 0 : 6;
    const reach = Math.max(outline, halo, 0);
    const bar = focused.closest<HTMLElement>('nav[aria-label="Hovedmeny"]');
    if (bar) {
      return {
        where: "tabs" as const,
        name,
        ring: {
          top: rect.top - reach,
          right: rect.right + reach,
          bottom: rect.bottom + reach,
          left: rect.left - reach,
        },
        barTop: bar.getBoundingClientRect().top,
        vw: document.documentElement.clientWidth,
        vh: window.innerHeight,
      };
    }
    const covered: string[] = [];
    for (const element of Array.from(document.querySelectorAll<HTMLElement>("body *"))) {
      if (getComputedStyle(element).position !== "fixed" || element.contains(focused)) continue;
      const fixed = element.getBoundingClientRect();
      if (fixed.height === 0) continue;
      const down =
        Math.min(rect.bottom + reach, fixed.bottom) - Math.max(rect.top - reach, fixed.top);
      const across =
        Math.min(rect.right + reach, fixed.right) - Math.max(rect.left - reach, fixed.left);
      if (down > 0.5 && across > 0.5) covered.push(element.tagName.toLowerCase());
    }
    // On the hub, the room a focused control scrolls clear of must cover the fixed CTA and
    // the ring under it (the hub's own `--focus-clear-bottom`, #286).
    const cta = Array.from(document.querySelectorAll<HTMLElement>("button")).find(
      (button) =>
        button.textContent?.trim().startsWith("Fortsett til ") &&
        getComputedStyle(button.parentElement ?? button).position === "fixed",
    );
    const needed = cta ? window.innerHeight - cta.getBoundingClientRect().top + 24 : null;
    const clearance = parseFloat(style.scrollMarginBottom);
    return { where: "page" as const, name, covered, clearance, needed };
  });
}

test.describe("the fixed tab bar below 768 px", () => {
  test.skip(({ browserName }) => browserName === "webkit", "WebKit skips links on Tab");

  test("no focused control is under the tab bar or the CTA, and each tab's ring stays inside it", async ({
    page,
  }) => {
    test.slow();
    await intoFebruary(page);
    for (const size of SIZES) {
      await page.setViewportSize({ width: size.width, height: size.height });
      for (const path of ["/hjem", "/penger"]) {
        await page.goto(path);
        await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
        const where = `${path} at ${size.label}`;

        // The page's controls, top to bottom, until focus reaches the tab bar.
        let stop: Stop | null = null;
        let stops = 0;
        for (let presses = 0; presses < 120; presses++) {
          await page.keyboard.press("Tab");
          stop = await focusStop(page);
          if (!stop) continue;
          if (stop.where === "tabs") break;
          stops += 1;
          expect(stop.covered, `«${stop.name}» on ${where}`).toEqual([]);
          if (path === "/hjem") {
            expect(stop.needed, `the fixed CTA on ${where}`).not.toBeNull();
            expect(
              stop.clearance,
              `the clearance of «${stop.name}» on ${where}`,
            ).toBeGreaterThanOrEqual(stop.needed! - 1);
          }
        }
        expect(stops, `controls on ${where}`).toBeGreaterThan(2);

        // The five tabs: each ring inside the screen and below the bar's top edge.
        for (let tab = 0; tab < 5; tab++) {
          expect(stop?.where, `tab ${tab + 1} on ${where}`).toBe("tabs");
          if (stop?.where !== "tabs") break;
          const { ring, barTop, vw, vh } = stop;
          const label = `the ring of «${stop.name}» on ${where}`;
          // Within a pixel: the five columns share the width in fractions of a pixel.
          expect(ring.top, label).toBeGreaterThanOrEqual(barTop - 1);
          expect(ring.left, label).toBeGreaterThanOrEqual(-1);
          expect(ring.right, label).toBeLessThanOrEqual(vw + 1);
          expect(ring.bottom, label).toBeLessThanOrEqual(vh + 1);
          if (tab < 4) {
            await page.keyboard.press("Tab");
            stop = await focusStop(page);
          }
        }

        // The hub's CTA is `--space-3` above the tab bar (#286).
        if (path === "/hjem") {
          const cta = await page.getByRole("button", { name: /^Fortsett til / }).boundingBox();
          const bar = await page
            .getByRole("navigation", { name: "Hovedmeny" })
            .locator("visible=true")
            .boundingBox();
          const gap = bar!.y - (cta!.y + cta!.height);
          expect(Math.round(gap), `the gap under the CTA at ${size.label}`).toBe(12);
        }
      }
    }
  });
});
