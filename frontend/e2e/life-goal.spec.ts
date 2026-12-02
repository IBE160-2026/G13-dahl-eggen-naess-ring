// Surface 05 «Livsmål» and the placeholder setup gate (spec 2.2), in all three browsers
// against the compose stack: sign up, see the three goals, pick one and confirm, then see
// the setup gate. Each gate is checked at every width with axe, for horizontal scroll and
// for the one live region.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

function uniqueEmail(): string {
  return `e2e.goal.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

test("a new player picks a life goal and starts a life", async ({ page, baseURL }) => {
  const requests = watchRequests(page, baseURL!);
  // Sign up through the API on this origin, so the cookie is the browser's.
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
  const greeting = page.getByRole("heading", { level: 1, name: "Hei, Mak" });
  await expect(greeting).toBeFocused();
  await expect(page).toHaveTitle("Livsmål · LifeMode");

  const group = page.getByRole("group", { name: "Livsmål" });
  await expect(group.getByRole("radio")).toHaveCount(3);
  const confirm = page.getByRole("button", { name: /Start som 15-åring/ });
  await expect(confirm).toHaveAttribute("aria-disabled", "true");
  await expect(page.getByText("Velg et livsmål først.")).toBeVisible();
  await checkEveryWidth(page);

  await group.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await expect(confirm).not.toHaveAttribute("aria-disabled", "true");
  await confirm.click();

  const started = page.getByRole("heading", { level: 1, name: "Livet ditt har startet" });
  await expect(started).toBeFocused();
  await expect(page).toHaveTitle("Livet ditt har startet · LifeMode");
  await expect(page.getByText("Spare til noe stort")).toBeVisible();
  await expect(page.getByText("Pengegaven kommer i neste versjon.")).toBeVisible();
  await checkEveryWidth(page);

  // A reload or another visit lands on the same gate: the server holds the game.
  await page.reload();
  await expect(started).toBeVisible();
  expect(requests.offOrigin).toEqual([]);
});
