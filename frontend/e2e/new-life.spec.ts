// Surface 26's «Start et nytt liv» row and its confirm sheet (spec 4.6), in all three browsers
// against the compose stack: on month 1's hub, the menu shows the row; confirming «Start på
// nytt» ends the life early and lands on the start screens («Hei, …»), and a new start reaches
// the look step. The sheet is checked with axe, for horizontal scroll and for the one live
// region at every width.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  waitForAnimations,
  WIDTHS,
} from "./helpers";

function uniqueEmail(): string {
  return `e2e.nyttliv.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

const row = (page: Page) => page.getByRole("button", { name: "Start et nytt liv" });
const sheet = (page: Page) => page.getByRole("dialog", { name: "Starte et nytt liv?" });

/** Signs up, picks a goal and a look, saves the whole gift and closes its result. */
async function toTheHub(page: Page): Promise<void> {
  const signUp = await page.request.post("/api/account", {
    data: {
      email: uniqueEmail(),
      password: "riktig hest batteri",
      nickname: "Mak",
      stay_logged_in: false,
    },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toBeFocused();
  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Du sparte hele pengegaven." }),
  ).toBeFocused();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("button", { name: /Fortsett til februar/ })).toBeVisible();
}

test("the menu ends the life early, and a new start reaches the look step", async ({ page }) => {
  await toTheHub(page);
  await page.getByRole("link", { name: "Meny" }).first().click();
  await expect(page).toHaveTitle("Meny · LifeMode");
  await expect(row(page)).toBeVisible();
  await expect(row(page)).not.toHaveAttribute("aria-disabled", "true");

  await row(page).click();
  await expect(sheet(page)).toBeVisible();
  await waitForAnimations(page);
  await expect(
    sheet(page).getByText("Livet du har nå, slettes og kan ikke hentes tilbake."),
  ).toBeVisible();
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }

  await sheet(page).getByRole("button", { name: "Start på nytt" }).click();
  await expect(page).toHaveURL(/\/hjem$/);
  await expect(page.getByRole("heading", { level: 1, name: "Hei, Mak" })).toBeFocused();
  // A login later lands on the start screens too: the ended life has no ending.
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Hei, Mak" })).toBeVisible();

  await page.getByRole("radio", { name: /Ingen gjeld og en buffer/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
});

test("the menu hides «Start et nytt liv» during setup", async ({ page }) => {
  const signUp = await page.request.post("/api/account", {
    data: {
      email: uniqueEmail(),
      password: "riktig hest batteri",
      nickname: "Mak",
      stay_logged_in: false,
    },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
  await page.goto("/meny");
  await expect(page.getByRole("button", { name: /^Kallenavn/ })).not.toHaveAttribute(
    "aria-disabled",
    "true",
  );
  await expect(row(page)).toHaveCount(0);
});
