// Surface 26's «Slett bruker» row and sheet (spec 1.7), in all three browsers against the compose
// stack. Every request comes from one network, so each browser signs up only a few times (60 an
// hour, FR-1).
import { expect, test, type Browser, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

const PASSWORD = "riktig hest batteri";

test.describe.configure({ mode: "serial" });

function newEmail(): string {
  return `e2e.slett.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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
  page.locator('button[aria-haspopup="dialog"]', { hasText: "Slett bruker" });
const sheet = (page: Page) => page.getByRole("dialog", { name: "Slette brukeren?" });
/** The field by its name, not its label (the Firefox axe crash noted in sign-up.spec). */
const field = (page: Page) => page.locator('input[name="password"]');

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

test("a wrong password is refused; the right one deletes the user everywhere", async ({
  page,
  browser,
}) => {
  const email = newEmail();
  await signUpByApi(page, email);
  const other = await otherDevice(browser, email);
  await openMenu(page);

  await openSheet(page);
  await expect(
    sheet(page).getByText("E-posten og hele spillet ditt slettes. Det kan ikke angres."),
  ).toBeVisible();
  await field(page).fill("feil passord her");
  await sheet(page).getByRole("button", { name: "Slett bruker" }).click();

  await expect(sheet(page).getByText("Feil passord.")).toBeVisible();
  await expect(field(page)).toHaveAttribute("aria-invalid", "true");
  await expect(field(page)).toBeFocused();
  await expect(sheet(page)).toBeVisible();

  await field(page).fill(PASSWORD);
  await sheet(page).getByRole("button", { name: "Slett bruker" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.locator('[aria-live="polite"]')).toContainText("Brukeren er slettet.");

  expect((await page.request.get("/api/game")).status()).toBe(401);
  expect((await other.request.get("/api/game")).status()).toBe(401);
  await other.context().close();

  const login = await page.request.post("/api/session", {
    data: { email, password: PASSWORD, stay_logged_in: false },
  });
  expect(login.status()).toBe(401);

  // The same address can sign up again.
  await signUpByApi(page, email);
});

test("/meny with the delete sheet open fits and passes axe at every width", async ({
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
