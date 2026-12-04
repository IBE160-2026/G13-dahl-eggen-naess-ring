// Surface 03 «Logg inn», surface 26 «Meny» and the session rules (spec 1.4), in all three
// browsers against the compose stack. Every request comes from one network, so each browser
// signs up once (60 an hour, FR-1) and logs in again as often as it needs.
import { expect, test, type Browser, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  waitForHydration,
  watchRequests,
  WIDTHS,
} from "./helpers";

const PASSWORD = "riktig hest batteri";
const LOGGED_OUT = "Du ble logget ut. Logg inn igjen for å spille videre.";
const LOGGED_OUT_URL = /\/logg-inn\?utlogget=1$/;

test.describe.configure({ mode: "serial" });

let email = "";

test.beforeAll(async ({ request }) => {
  email = `e2e.login.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
  const response = await request.post("/api/account", {
    data: { email, password: PASSWORD, nickname: "Mak", stay_logged_in: false },
  });
  expect(response.status()).toBe(204);
});

/** A form field by its name, not its label (the Firefox axe crash noted in sign-up.spec). */
const field = (page: Page, name: "email" | "password") => page.locator(`input[name="${name}"]`);

async function logInWithForm(page: Page, password = PASSWORD) {
  await page.goto("/logg-inn");
  await waitForHydration(page);
  await field(page, "email").fill(email);
  await field(page, "password").fill(password);
  await page.getByRole("button", { name: "Logg inn", exact: true }).click();
}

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

test("«Logg ut» lands on the first screen, and logging in again lands on /hjem", async ({
  page,
}) => {
  await logInWithForm(page);
  await expect(page).toHaveURL(/\/hjem$/);
  await expect(page.getByRole("heading", { level: 1, name: /^Hei, / })).toBeVisible();

  await page.getByRole("link", { name: "Meny" }).click();
  await expect(page).toHaveURL(/\/meny$/);
  await expect(page).toHaveTitle("Meny · LifeMode");
  await page.getByRole("button", { name: "Logg ut", exact: true }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Gjør de dyre feilene her.");

  await page.goto("/hjem");
  await expect(page).toHaveURL(LOGGED_OUT_URL);

  await logInWithForm(page);
  await expect(page).toHaveURL(/\/hjem$/);
  await expect(page.getByRole("heading", { level: 1, name: /^Hei, / })).toBeVisible();
});

test("a logged-in visit to /, /logg-inn or /ny-bruker ends on /hjem", async ({ page }) => {
  await logInByApi(page);
  for (const path of ["/", "/logg-inn", "/ny-bruker"]) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/hjem$/);
    await expect(page.getByRole("heading", { level: 1, name: /^Hei, / })).toBeVisible();
  }
});

test("«Logg ut på alle enheter» leaves every browser on the login screen", async ({ browser }) => {
  const here = await newLoggedInPage(browser);
  const other = await newLoggedInPage(browser);
  await other.goto("/hjem");
  await expect(other.getByRole("heading", { level: 1, name: /^Hei, / })).toBeVisible();

  await here.goto("/meny");
  await here.getByRole("button", { name: "Logg ut på alle enheter" }).click();
  const sheet = here.getByRole("dialog", { name: "Logge ut på alle enheter?" });
  await expect(sheet.getByText("Du må logge inn igjen overalt, også her.")).toBeVisible();
  await sheet.getByRole("button", { name: "Logg ut overalt" }).click();
  await expect(here).toHaveURL(LOGGED_OUT_URL);
  await expect(here.getByText(LOGGED_OUT)).toBeVisible();

  await other.goto("/hjem");
  await expect(other).toHaveURL(LOGGED_OUT_URL);
  await expect(other.getByText(LOGGED_OUT)).toBeVisible();

  await here.context().close();
  await other.context().close();
});

test("an ended session on /hjem ends on the login page, with no loop", async ({ page }) => {
  const navigations: string[] = [];
  page.on("framenavigated", (frame) => {
    if (frame === page.mainFrame()) navigations.push(new URL(frame.url()).pathname);
  });
  await page.goto("/hjem");
  await expect(page).toHaveURL(LOGGED_OUT_URL);
  await expect(page.getByText(LOGGED_OUT)).toBeVisible();
  // Give a loop the time to show itself: the page must stay put.
  await page.waitForTimeout(1000);
  await expect(page).toHaveURL(LOGGED_OUT_URL);
  expect(navigations.filter((path) => path === "/logg-inn").length).toBeLessThanOrEqual(1);
});

test("a wrong password says so, keeps the email and clears the password", async ({ page }) => {
  await logInWithForm(page, "feil passord");
  await expect(page.getByText("Feil e-post eller passord.")).toBeVisible();
  await expect(field(page, "email")).toBeFocused();
  await expect(field(page, "email")).toHaveValue(email);
  await expect(field(page, "password")).toHaveValue("");
  await expect(field(page, "email")).toHaveAttribute("aria-invalid", "true");
  await expect(field(page, "password")).toHaveAttribute("aria-invalid", "true");
  await expect(page).toHaveURL(/\/logg-inn$/);
  await expectNoSeriousAxeFindings(page);
});

test("/logg-inn and /meny fit, pass axe and stay on this origin at every width", async ({
  page,
  baseURL,
  browserName,
}) => {
  // Two pages at four widths and nine axe runs: just past 30 s in WebKit on a slow machine,
  // so WebKit gets the slow-test budget (3 × the timeout), as in reset.spec.ts.
  test.slow(browserName === "webkit");
  const requests = watchRequests(page, baseURL!);
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/logg-inn?utlogget=1");
    await expect(page).toHaveTitle("Logg inn · LifeMode");
    await expect(page.getByText(LOGGED_OUT)).toBeVisible();
    await page.waitForLoadState("load");
    await expectNoHorizontalScroll(page);
    await expectOneLiveRegion(page);
    await expectNoSeriousAxeFindings(page);
  }

  await logInByApi(page);
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await page.goto("/meny");
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Meny");
    await page.waitForLoadState("load");
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
  }
  await page.getByRole("button", { name: "Logg ut på alle enheter" }).click();
  await expect(page.getByRole("dialog", { name: "Logge ut på alle enheter?" })).toBeVisible();
  // Measure contrast once the sheet has slid in, not halfway through its fade.
  await page.waitForFunction(() =>
    document.getAnimations().every((animation) => animation.playState !== "running"),
  );
  await expectNoSeriousAxeFindings(page);
  expect(requests.offOrigin).toEqual([]);
});
