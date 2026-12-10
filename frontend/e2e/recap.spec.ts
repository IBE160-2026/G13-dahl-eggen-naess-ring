// Surface 24, the recap (Story 4.3, FR-16, UJ-2), in all three browsers against the compose
// stack. The stack has no seeded users, so each test signs up and plays through the API's
// own screens. A login by the form opens an active life on the recap: focus on «Hei igjen,
// <nickname>», the title, the facts card and the teaser, checked at the four widths with
// axe, for horizontal scroll and for the one live region. «Meny» stays reachable and the
// recap is still due on the way back; its button leads to the hub. A login during setup
// gives the setup step, since the recap would reveal the pengegave.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  waitForHydration,
  watchRequests,
  WIDTHS,
} from "./helpers";

const PASSWORD = "riktig hest batteri";
const RECAP = "Hei igjen, Mak";

function uniqueEmail(): string {
  return `e2e.recap.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

/** Signs up a new user on the page's context (the cookie stays on it) and opens /hjem on the
 *  life-goal screen, then picks a goal and a look: the gift step. */
async function toTheGift(page: Page, email: string): Promise<void> {
  const signUp = await page.request.post("/api/account", {
    data: { email, password: PASSWORD, nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toBeFocused();
}

async function logInWithForm(page: Page, email: string): Promise<void> {
  await page.goto("/logg-inn");
  await waitForHydration(page);
  await page.locator('input[name="email"]').fill(email);
  await page.locator('input[name="password"]').fill(PASSWORD);
  await page.getByRole("button", { name: "Logg inn", exact: true }).click();
  await expect(page).toHaveURL(/\/hjem$/);
}

test("a login opens an active life on the recap, and its button leads to the hub", async ({
  page,
  baseURL,
}) => {
  test.slow();
  const requests = watchRequests(page, baseURL!);
  const email = uniqueEmail();
  await toTheGift(page, email);
  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();

  // Log out through the menu, then in again by the form.
  await page.getByRole("link", { name: "Meny" }).click();
  await page.getByRole("button", { name: "Logg ut", exact: true }).click();
  await expect(page).toHaveURL(/\/$/);
  await logInWithForm(page, email);

  const heading = page.getByRole("heading", { level: 1, name: RECAP });
  await expect(heading).toBeFocused();
  await expect(page).toHaveTitle(`${RECAP} · LifeMode`);
  await expect(page.getByText("Alt er som da du gikk.")).toBeVisible();
  // The facts card: where the player is and the current account (the gift is all saved).
  await expect(page.getByRole("term")).toHaveText([
    "Du er her",
    "Brukskonto",
    "Nye meldinger",
    "Planlagt",
  ]);
  await expect(page.getByRole("definition").first()).toHaveText("Januar · 15 år · 2026");
  await expect(page.getByRole("definition").nth(1)).toHaveText(/^0\s+kr$/);
  // Month 1 gets no messages (Story 5.2).
  await expect(page.getByRole("definition").nth(2)).toHaveText("0");
  // Nothing planned in January's four free evenings (Story 6.1).
  await expect(page.getByRole("definition").nth(3)).toHaveText("0 av 4 frie kvelder");
  await expect(page.getByRole("region", { name: "Neste" })).toBeVisible();
  // Full screen: no tabs, «Meny» reachable.
  await expect(page.getByRole("navigation")).toHaveCount(0);
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }

  // «Meny» shows the menu; back from it, the recap is still due.
  await page.getByRole("link", { name: "Meny" }).click();
  await expect(page).toHaveURL(/\/meny$/);
  await page.goBack();
  await expect(heading).toBeFocused();

  await page.getByRole("button", { name: "Fortsett i januar" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  await expect(page.locator('[aria-live="polite"]')).toHaveText("Hjem, januar");
  expect(requests.offOrigin).toEqual([]);
});

test("a login during setup gives the setup step, not the recap", async ({ page }) => {
  const email = uniqueEmail();
  await toTheGift(page, email);
  const logOut = await page.request.delete("/api/session");
  expect(logOut.status()).toBe(204);
  await logInWithForm(page, email);
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toBeFocused();
  await expect(page.getByRole("heading", { level: 1, name: RECAP })).toHaveCount(0);
});
