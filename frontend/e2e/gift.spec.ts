// Surface 07 «Pengegave» and surface 13, the first result (spec 2.3), in all three
// browsers against the compose stack: sign up, pick a goal and a look (spec 2.4; its own
// flow is in avatar.spec.ts), see the gift, reload (same
// amount), choose, see the result, «Fortsett» to the hub. Each gate is checked at every
// width with axe, for horizontal scroll and for the one live region. The marker's fit is
// checked at 320 px with a long nickname and with one just wider than the box. The
// result's «Hvorfor?» (Story 9.1) opens in place by key, keeps focus, names the choice and
// both accounts with the engine's amounts, and passes the same checks open; 320 px is the
// CSS width of a 640 px window at 200 % zoom.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

const LONG_NICKNAME = "Abcdefghijklmnop";
const MINUS = "\u2212";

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
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  const heading = page.getByRole("heading", { level: 1, name: /^Du har fått / });
  await expect(heading).toBeFocused();
  return heading;
}

test("a new player gets the pengegave, chooses, and sees the result", async ({
  page,
  baseURL,
  browserName,
}) => {
  // The goal and look steps, two gates at four widths with axe, and two reloads: close to 30 s
  // in WebKit alone and past it beside other tests, and 24 s in Firefox (past 30 s on a
  // laptop on battery), so both get the slow-test budget.
  test.slow(browserName !== "chromium");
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
  await expect(page.getByRole("img")).toHaveAccessibleName(
    // The scene's own alt, then the room's (Story 8.1).
    "Speilbildet smiler: Spart. Det står ingen moped utenfor vinduet. Ingen lapp henger på speilet. Mobilen er hel.",
  );
  // A new life's room draws no belonging: every layer group is hidden by its variable.
  for (const name of ["moped", "hjelm", "lapp", "sprekk"]) {
    // toBeHidden() also passes on no match, so the group must be there first.
    await expect(page.locator(`[data-group$="-lag-${name}"]`)).toHaveCount(1);
    await expect(page.locator(`[data-group$="-lag-${name}"]`)).toBeHidden();
  }
  // The menu stays reachable over the result gate (AD-17).
  // The tabs show over the result gate (Story 3.1); «Meny» and the timeline's «Året ›»
  // (Story 4.2) are the only other links.
  await expect(page.getByRole("main").getByRole("link")).toHaveText(["Meny", /^Året/]);
  await expect(
    page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true").getByRole("link"),
  ).toHaveText(["Hjem", "Plan", "Mobil", "Jobb", "Penger"]);
  await expect(page.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
  await checkEveryWidth(page);

  // «Hvorfor?» (Story 9.1): by key, so WebKit, which doesn't focus a clicked button, also
  // keeps focus on it.
  await page.setViewportSize({ width: 390, height: 800 });
  const why = page.getByRole("button", { name: "Hvorfor?" });
  await expect(why).toHaveAttribute("aria-expanded", "false");
  await why.press("Enter");
  await expect(why).toHaveAttribute("aria-expanded", "true");
  await expect(why).toBeFocused();
  const panel = page.locator(`[id="${await why.getAttribute("aria-controls")}"]`);
  // The whole gift moved from the current account to savings.
  const gift = amount!.replace(/^Du har fått /, "");
  await expect(panel.getByRole("listitem")).toHaveText([
    "I januar valgte du «Sett alt på sparekontoen».",
    `Brukskontoen, ${MINUS}${gift}`,
    `Sparekontoen, +${gift}`,
    "Trivselen endret seg fordi du valgte dette.",
  ]);
  await checkEveryWidth(page);
  await page.setViewportSize({ width: 390, height: 800 });
  await why.press("Enter");
  await expect(why).toHaveAttribute("aria-expanded", "false");
  await expect(why).toBeFocused();
  await expect(panel).toBeHidden();

  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  await expect(page).toHaveTitle("Hjem · LifeMode");

  // After a reload no result gate shows.
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeVisible();
  expect(requests.offOrigin).toEqual([]);
});

test("a long nickname fits the mirror at 320 px", async ({ page }) => {
  // Loaded wide and then narrowed, so the fit rule must run again on the resize.
  await page.setViewportSize({ width: 1280, height: 800 });
  await startLife(page, LONG_NICKNAME);
  const marker = page.getByTestId("scene-marker");
  await expect(marker).toHaveText(LONG_NICKNAME);
  await expect(page.getByRole("img")).toHaveAccessibleName(new RegExp(LONG_NICKNAME));
  await page.setViewportSize({ width: 320, height: 800 });
  // Let the font load and the fit rule settle after the resize.
  await page.evaluate(async () => {
    await document.fonts.ready;
    await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done)));
  });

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

test("a nickname wider than the mirror's box drops a size and stays whole", async ({ page }) => {
  // «Maksimilian» is wider than the 27 % box at the marker size, where it would break
  // inside the word. At marker-small it fits on one line.
  await page.setViewportSize({ width: 320, height: 800 });
  await startLife(page, "Maksimilian");
  const marker = page.getByTestId("scene-marker");
  await page.evaluate(() => document.fonts.ready);
  await expect
    .poll(() =>
      marker.evaluate((element) => {
        const range = document.createRange();
        range.selectNodeContents(element);
        return range.getClientRects().length;
      }),
    )
    .toBe(1);
  // A short name keeps the marker size.
  const small = await marker.evaluate((element) => parseFloat(getComputedStyle(element).fontSize));
  await startLife(page, "Mak");
  await page.evaluate(() => document.fonts.ready);
  const normal = await page
    .getByTestId("scene-marker")
    .evaluate((element) => parseFloat(getComputedStyle(element).fontSize));
  expect(small).toBeLessThan(normal);
});
