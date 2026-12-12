// Surface 26's «Kallenavn» row and sheet (spec 1.6), in all three browsers against the compose
// stack. Every request comes from one network, so each browser signs up once (60 an hour, FR-1)
// and logs in again as often as it needs.
import { expect, test, type Browser, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  waitForAnimations,
  watchRequests,
  WIDTHS,
} from "./helpers";

const PASSWORD = "riktig hest batteri";

test.describe.configure({ mode: "serial" });

let email = "";

test.beforeAll(async ({ request }) => {
  email = `e2e.kallenavn.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
  const response = await request.post("/api/account", {
    data: { email, password: PASSWORD, nickname: "Mak", stay_logged_in: false },
  });
  expect(response.status()).toBe(204);
});

/** Logs a page's browser context in through the API; the context keeps the cookie. */
async function logInByApi(page: Page) {
  const response = await page.request.post("/api/session", {
    data: { email, password: PASSWORD, stay_logged_in: false },
  });
  expect(response.status()).toBe(204);
}

async function newLoggedInPage(browser: Browser): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  await logInByApi(page);
  return page;
}

const row = (page: Page) => page.getByRole("button", { name: /^Kallenavn/ });
const sheet = (page: Page) => page.getByRole("dialog", { name: "Kallenavn" });
/** The field by its name, not its label (the Firefox axe crash noted in sign-up.spec). */
const field = (page: Page) => page.locator('input[name="nickname"]');

async function openMenu(page: Page) {
  await page.goto("/meny");
  await expect(page).toHaveTitle("Meny · LifeMode");
  // The row opens once the load-time GET /api/game has answered.
  await expect(row(page)).not.toHaveAttribute("aria-disabled", "true");
}

async function waitForSheet(page: Page) {
  await expect(sheet(page)).toBeVisible();
  // Measure once the sheet has slid in, not halfway through its fade.
  await waitForAnimations(page);
}

test("a new nickname shows in the row, after a reload and on another device", async ({
  page,
  browser,
}) => {
  await logInByApi(page);
  await openMenu(page);
  await expect(row(page)).toHaveAccessibleName("Kallenavn Mak");

  await row(page).click();
  await waitForSheet(page);
  await expect(field(page)).toHaveValue("Mak");
  await field(page).fill(" Kari ");
  await sheet(page).getByRole("button", { name: "Lagre" }).click();

  await expect(sheet(page)).toBeHidden();
  await expect(row(page)).toHaveAccessibleName("Kallenavn Kari");
  await expect(page.locator('[aria-live="polite"]')).toContainText("Kallenavnet er endret.");

  await page.reload();
  await expect(row(page)).toHaveAccessibleName("Kallenavn Kari");

  const other = await newLoggedInPage(browser);
  await openMenu(other);
  await expect(row(other)).toHaveAccessibleName("Kallenavn Kari");
  await other.context().close();
});

test("an invalid nickname shows its message in the sheet and changes nothing", async ({ page }) => {
  await logInByApi(page);
  await openMenu(page);
  const before = await row(page).textContent();

  // By keyboard on purpose: the real-browser check that a keyboard opener gets focus back
  // when the sheet closes (the click path is in continue.spec.ts and penger.spec.ts).
  await row(page).focus();
  await page.keyboard.press("Enter");
  await waitForSheet(page);
  await field(page).fill("M");
  await sheet(page).getByRole("button", { name: "Lagre" }).click();

  await expect(sheet(page).getByText("Kallenavnet må ha minst 2 tegn.")).toBeVisible();
  await expect(field(page)).toHaveAttribute("aria-invalid", "true");
  await expect(field(page)).toBeFocused();
  await expect(sheet(page)).toBeVisible();

  await field(page).fill("Mak!");
  await sheet(page).getByRole("button", { name: "Lagre" }).click();
  await expect(
    sheet(page).getByText("Bruk bare bokstaver, tall, mellomrom og bindestrek."),
  ).toBeVisible();
  await expectNoSeriousAxeFindings(page);

  await page.keyboard.press("Escape");
  await expect(sheet(page)).toBeHidden();
  await expect(row(page)).toBeFocused();
  await page.reload();
  await expect(row(page)).toHaveText(before!);
});

/** Whether focus is on the sheet or inside it. */
const focusInSheet = (page: Page) =>
  sheet(page).evaluate((dialog) => dialog.contains(document.activeElement));

test("the sheet takes focus, and the scrim and × close it with focus back on the row", async ({
  page,
}) => {
  // AD-20, #171. By keyboard on purpose, as above: it covers the keyboard opener. Esc is
  // covered by the test above.
  await logInByApi(page);
  await openMenu(page);
  await row(page).focus();
  await page.keyboard.press("Enter");
  await waitForSheet(page);
  await expect.poll(() => focusInSheet(page)).toBe(true);

  // The scrim: outside the panel, which sits at the bottom, centred and at most 560 px wide.
  await page.mouse.click(5, 5);
  await expect(sheet(page)).toBeHidden();
  await expect(row(page)).toBeFocused();

  await page.keyboard.press("Enter");
  await waitForSheet(page);
  await expect.poll(() => focusInSheet(page)).toBe(true);
  await sheet(page).getByRole("button", { name: "Lukk" }).click();
  await expect(sheet(page)).toBeHidden();
  await expect(row(page)).toBeFocused();
});

test("Esc and Enter right after open the sheet again (#343)", async ({ page }) => {
  await logInByApi(page);
  await openMenu(page);
  await row(page).focus();
  await page.keyboard.press("Enter");
  await waitForSheet(page);
  await expect.poll(() => focusInSheet(page)).toBe(true);

  // The browser fires `close` in a later task, and two key presses from here are separate
  // round trips, so the race can't be hit by timing. Hold the first `close` event back
  // instead (as the vitest test does), so Enter surely lands before it.
  await page.evaluate(() => {
    const hold = (event: Event) => {
      event.stopImmediatePropagation();
      (window as unknown as { heldClose?: EventTarget | null }).heldClose = event.target;
      window.removeEventListener("close", hold, true);
    };
    window.addEventListener("close", hold, true);
  });
  await page.keyboard.press("Escape");
  await expect(sheet(page)).toBeHidden();
  await expect(row(page)).toBeFocused();
  // Against the old code, Esc left the close work to the held event: the sheet still counted
  // as open, Enter did nothing, and the held event would then have shut it for good.
  await page.keyboard.press("Enter");
  await waitForSheet(page);

  // The held event comes late: it belongs to the close before the reopen and changes nothing.
  await page.evaluate(() => {
    const held = window as unknown as { heldClose?: EventTarget | null };
    held.heldClose?.dispatchEvent(new Event("close"));
    held.heldClose = null;
  });
  await expect(sheet(page)).toBeVisible();
  await expect.poll(() => focusInSheet(page)).toBe(true);
});

test("/meny with the nickname sheet open fits and passes axe at every width", async ({
  page,
  baseURL,
}) => {
  const requests = watchRequests(page, baseURL!);
  await logInByApi(page);
  // The longest nickname with no space to break at: the row must still fit at 320 px.
  const longest = "ø".repeat(16);
  const changed = await page.request.patch("/api/account", { data: { nickname: longest } });
  expect(changed.status()).toBe(204);
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await openMenu(page);
    await expect(row(page)).toHaveAccessibleName(`Kallenavn ${longest}`);
    await page.waitForLoadState("load");
    await expectNoHorizontalScroll(page);
    await expectOneLiveRegion(page);

    await row(page).click();
    await waitForSheet(page);
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await page.keyboard.press("Escape");
    await expect(sheet(page)).toBeHidden();
  }
  expect(requests.offOrigin).toEqual([]);
});
