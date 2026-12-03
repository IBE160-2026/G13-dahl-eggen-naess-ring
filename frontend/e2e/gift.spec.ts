// Surface 07 «Pengegave» and surface 13, the first result (spec 2.3), in all three
// browsers against the compose stack: sign up, pick a goal, see the gift, reload (same
// amount), choose, see the result, «Fortsett» to the hub. Each gate is checked at every
// width with axe, for horizontal scroll and for the one live region. The marker's fit is
// checked at 320 px with a long nickname.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

const LONG_NICKNAME = "Abcdefghijklmnop";

function uniqueEmail(): string {
  return `e2e.gift.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

async function startLife(page: Page, nickname: string) {
  const signUp = await page.request.post("/api/account", {
    data: {
      email: uniqueEmail(),
      password: "riktig hest batteri",
      nickname,
      stay_logged_in: false,
    },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  const heading = page.getByRole("heading", { level: 1, name: /^Du har fått / });
  await expect(heading).toBeFocused();
  return heading;
}

test("a new player gets the pengegave, chooses, and sees the result", async ({ page, baseURL }) => {
  const requests = watchRequests(page, baseURL!);
  const heading = await startLife(page, "Mak");
  await expect(page).toHaveTitle("Pengegave · LifeMode");
  const amount = await heading.textContent();

  // Four options, all buttons with the engine's kroner; one image named with the nickname.
  const options = page.getByRole("button");
  await expect(options).toHaveCount(4);
  await expect(page.getByRole("button", { name: /Sett alt på sparekontoen/ })).toBeVisible();
  await expect(page.getByRole("img")).toHaveCount(1);
  await expect(page.getByRole("img")).toHaveAccessibleName(/Mak/);
  // The timeline is inert: nothing in it is focusable, and «Meny» is the only link.
  await expect(page.getByTestId("timeline")).toHaveAttribute("inert", "");
  await expect(page.getByRole("link")).toHaveCount(1);
  await expect(page.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
  await checkEveryWidth(page);

  // A reload shows the same amount: it was drawn once and stored.
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toHaveText(amount!);

  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  const result = page.getByRole("heading", { level: 1, name: "Du sparte hele pengegaven." });
  await expect(result).toBeFocused();
  await expect(page).toHaveTitle("Du sparte hele pengegaven. · LifeMode");
  await expect(page.getByRole("list", { name: "Hva endret seg" })).toBeVisible();
  await expect(page.getByText("Rommet er som før.")).toBeVisible();
  await expect(page.getByRole("img")).toHaveAccessibleName("Speilbildet smiler: Spart.");
  await checkEveryWidth(page);

  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem" })).toBeFocused();
  await expect(page).toHaveTitle("Hjem · LifeMode");

  // After a reload no result gate shows.
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem" })).toBeVisible();
  expect(requests.offOrigin).toEqual([]);
});

test("a long nickname fits the mirror at 320 px", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 800 });
  await startLife(page, LONG_NICKNAME);
  const marker = page.getByTestId("scene-marker");
  await expect(marker).toHaveText(LONG_NICKNAME);
  await expect(page.getByRole("img")).toHaveAccessibleName(new RegExp(LONG_NICKNAME));
  // Let the font load and the fit rule settle.
  await page.evaluate(() => document.fonts.ready);

  const fit = await marker.evaluate((element) => {
    const box = element.getBoundingClientRect();
    const art = element.parentElement!.getBoundingClientRect();
    const scene = element.closest("[role=img]")!.parentElement!.getBoundingClientRect();
    const lineHeight = parseFloat(getComputedStyle(element).lineHeight);
    return {
      inScene:
        box.left >= scene.left &&
        box.right <= scene.right &&
        box.top >= scene.top &&
        box.bottom <= scene.bottom,
      // Right of the window in the mirror: the art's left 46 % is the window side.
      rightOfWindow: box.left >= art.left + art.width * 0.45,
      widthShare: box.width / art.width,
      clippedX: element.scrollWidth > element.clientWidth,
      clippedY: element.scrollHeight > element.clientHeight,
      lines: box.height / lineHeight,
    };
  });
  expect(fit.inScene).toBe(true);
  expect(fit.rightOfWindow).toBe(true);
  expect(fit.widthShare).toBeLessThanOrEqual(0.27 + 0.005);
  expect(fit.clippedX).toBe(false);
  expect(fit.clippedY).toBe(false);
  expect(fit.lines).toBeLessThanOrEqual(2.01);
});
