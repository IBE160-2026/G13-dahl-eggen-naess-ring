// A shared PC (Story 2.10, FR-2, AD-18), in all three browsers against the compose stack:
// player A plays to the pengegave and logs out; player B logs in on the same page and sees
// only B's own game, with nothing left from A's. Two sign-ups per browser (60 an hour).
import { expect, test, type Page } from "@playwright/test";

const PASSWORD = "riktig hest batteri";
const A = "Annabel";
const B = "Bentern";

function uniqueEmail(who: string): string {
  return `e2e.shared.${who}.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

/** Picks a goal and a look (Story 2.4) and waits for the pengegave's focused heading. */
async function reachTheGift(page: Page) {
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  const heading = page.getByRole("heading", { level: 1, name: /^Du har fått / });
  await expect(heading).toBeFocused();
  return heading;
}

test("the next player on a shared PC sees nothing from the last one's game", async ({
  page,
  playwright,
  baseURL,
}) => {
  // B is made from a separate context, so the page never holds B's cookie before the login.
  const bEmail = uniqueEmail("b");
  const outside = await playwright.request.newContext({ baseURL });
  const made = await outside.post("/api/account", {
    data: { email: bEmail, password: PASSWORD, nickname: B, stay_logged_in: false },
  });
  expect(made.status()).toBe(204);
  await outside.dispose();

  // A plays to the gift.
  const signUp = await page.request.post("/api/account", {
    data: { email: uniqueEmail("a"), password: PASSWORD, nickname: A, stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  const aGift = await (await reachTheGift(page)).textContent();
  await expect(page.getByRole("img")).toHaveAccessibleName(new RegExp(A));

  // A logs out through the menu and lands on the first screen.
  await page.getByRole("link", { name: "Meny" }).click();
  await expect(page).toHaveURL(/\/meny$/);
  await page.getByRole("button", { name: "Logg ut", exact: true }).click();
  await expect(page).toHaveURL(/\/$/);
  // The first screen, where the next person sits down, shows and reads nothing of A's.
  const region = page.locator('[aria-live="polite"]');
  await expect(region).not.toContainText(aGift!);
  await expect(page.locator("body")).not.toContainText(A);

  // B logs in on the same page, through the form.
  await page.getByRole("link", { name: "Logg inn" }).click();
  await expect(page).toHaveURL(/\/logg-inn$/);
  await page.locator('input[name="email"]').fill(bEmail);
  await page.locator('input[name="password"]').fill(PASSWORD);
  await page.getByRole("button", { name: "Logg inn", exact: true }).click();

  // B's own start screen: B's name, and no trace of A's name or A's gift.
  await expect(page).toHaveURL(/\/hjem$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(`Hei, ${B}`);
  await expect(page.getByRole("radio", { name: /Spare til noe stort/ })).not.toBeChecked();
  const text = await page.locator("body").innerText();
  expect(text).not.toContain(A);
  expect(text).not.toContain(aGift!);
  await expect(region).not.toContainText(A);
  await expect(region).not.toContainText(aGift!);

  // B's gift is B's: the scene names B, never A.
  await reachTheGift(page);
  await expect(page.getByRole("img")).toHaveAccessibleName(new RegExp(B));
  await expect(page.getByRole("img")).not.toHaveAccessibleName(new RegExp(A));
});
