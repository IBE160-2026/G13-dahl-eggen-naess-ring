// Surface 26's «Endre passord» row and sheet (spec 1.10), in all three browsers against the
// compose stack. Every request comes from one network, so each browser signs up only a few
// times (60 an hour, FR-1).
import { expect, test, type Browser, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

const PASSWORD = "riktig hest batteri";
const NEW_PASSWORD = "nytt sterkt passord 7";

test.describe.configure({ mode: "serial" });

function newEmail(): string {
  return `e2e.passord.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

/** Signs a page's browser context up through the API; the context keeps the cookie. */
async function signUpByApi(page: Page, email: string) {
  const response = await page.request.post("/api/account", {
    data: { email, password: PASSWORD, nickname: "Mak", stay_logged_in: false },
  });
  expect(response.status()).toBe(204);
}

async function otherDevice(browser: Browser, email: string): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  const response = await page.request.post("/api/session", {
    data: { email, password: PASSWORD, stay_logged_in: false },
  });
  expect(response.status()).toBe(204);
  return page;
}

/** The row, not the sheet's submit of the same name. */
const row = (page: Page) =>
  page.locator('button[aria-haspopup="dialog"]', { hasText: "Endre passord" });
const sheet = (page: Page) => page.getByRole("dialog", { name: "Endre passord" });
/** The fields by their names, not their labels (the Firefox axe crash noted in sign-up.spec). */
const current = (page: Page) => page.locator('input[name="current_password"]');
const next = (page: Page) => page.locator('input[name="new_password"]');
const submit = (page: Page) => sheet(page).getByRole("button", { name: "Endre passord" });

async function openMenu(page: Page) {
  await page.goto("/meny");
  await expect(page).toHaveTitle("Meny · LifeMode");
  // The menu is ready once the load-time GET /api/game has answered.
  await expect(page.getByRole("button", { name: /^Kallenavn/ })).not.toHaveAttribute(
    "aria-disabled",
    "true",
  );
}

async function openSheet(page: Page) {
  await row(page).click();
  await expect(sheet(page)).toBeVisible();
  // Measure once the sheet has slid in, not halfway through its fade.
  await page.waitForFunction(() =>
    document.getAnimations().every((animation) => animation.playState !== "running"),
  );
}

/** A login from a fresh browser context: its status. */
async function logInStatus(browser: Browser, email: string, password: string): Promise<number> {
  const context = await browser.newContext();
  try {
    const response = await context.request.post("/api/session", {
      data: { email, password, stay_logged_in: false },
    });
    return response.status();
  } finally {
    await context.close();
  }
}

test("a wrong current password is refused; the right one logs the other device out", async ({
  page,
  browser,
  browserName,
}) => {
  // Seven password hashes, three browser contexts and an axe run: past 30 s in WebKit when
  // other tests run beside it, so WebKit gets the slow-test budget (3 × the timeout).
  test.slow(browserName === "webkit");
  const email = newEmail();
  await signUpByApi(page, email);
  const other = await otherDevice(browser, email);
  await openMenu(page);

  await openSheet(page);
  await expect(sheet(page).getByText("Minst 8 tegn. Andre enheter logges ut.")).toBeVisible();
  await current(page).fill("feil passord her");
  await next(page).fill(NEW_PASSWORD);
  await submit(page).click();

  await expect(sheet(page).getByText("Feil passord.")).toBeVisible();
  await expect(current(page)).toHaveAttribute("aria-invalid", "true");
  await expect(current(page)).toBeFocused();
  await expect(sheet(page)).toBeVisible();
  // The error state too: the danger text, `aria-invalid` and the linked message.
  await expectNoSeriousAxeFindings(page);

  await current(page).fill(PASSWORD);
  await submit(page).click();
  await expect(sheet(page)).toBeHidden();
  await expect(page.locator('[aria-live="polite"]')).toContainText("Passordet er endret.");
  await expect(page).toHaveURL(/\/meny$/);
  expect((await page.request.get("/api/game")).status()).toBe(200);

  // The other device's next action shows the login screen.
  await other.goto("/meny");
  await expect(other).toHaveURL(/\/logg-inn\?utlogget=1$/);
  await expect(
    other.getByText("Du ble logget ut. Logg inn igjen for å spille videre."),
  ).toBeVisible();
  await other.context().close();

  expect(await logInStatus(browser, email, PASSWORD)).toBe(401);
  expect(await logInStatus(browser, email, NEW_PASSWORD)).toBe(204);
});

test("/meny with the password sheet open fits and passes axe at every width", async ({
  page,
  baseURL,
}) => {
  const requests = watchRequests(page, baseURL!);
  await signUpByApi(page, newEmail());
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await openMenu(page);
    await page.waitForLoadState("load");
    await expect(row(page)).toBeVisible();
    await expectNoHorizontalScroll(page);
    await expectOneLiveRegion(page);

    await openSheet(page);
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await page.keyboard.press("Escape");
    await expect(sheet(page)).toBeHidden();
  }
  expect(requests.offOrigin).toEqual([]);
});
