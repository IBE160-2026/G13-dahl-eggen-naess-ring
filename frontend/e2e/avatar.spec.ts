// Surface 06 «Utseende» (spec 2.4), in all three browsers against the compose stack: sign
// up, pick a goal, land on the avatar step, reload (still 06, no recap), pick «Genser 3»
// and «Videre», then see the gift's and the result's mirror in look 3's colours. The avatar
// gate is checked at every width (one column, and two from 860 px) with axe, for horizontal
// scroll and for the one live region.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

function uniqueEmail(): string {
  return `e2e.avatar.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

/** The scene's computed hoodie colour and the colour look `n`'s token resolves to. */
async function hoodieAndToken(page: Page, n: number) {
  return page.getByTestId("scene").evaluate((scene, look) => {
    const style = getComputedStyle(scene);
    return {
      hoodie: style.getPropertyValue("--sc-hoodie").trim(),
      token: style.getPropertyValue(`--sc-look-${look}-hoodie`).trim(),
    };
  }, n);
}

test("a new player picks a look and sees it in the mirror", async ({ page, baseURL }) => {
  const requests = watchRequests(page, baseURL!);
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
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();

  const heading = page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" });
  await expect(heading).toBeFocused();
  await expect(page).toHaveTitle("Utseende · LifeMode");
  const group = page.getByRole("group", { name: "Utseende" });
  await expect(group.getByRole("button")).toHaveCount(6);
  await expect(group.getByRole("button", { name: "Genser 1" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  // Nothing is typed, and the scene is one image whose name holds the nickname.
  await expect(page.getByRole("textbox")).toHaveCount(0);
  await expect(page.getByRole("img")).toHaveCount(1);
  await expect(page.getByRole("img")).toHaveAccessibleName(/Mak/);
  // The pengegave amount never shows before its own screen: no kroner amount on 06.
  await expect(page.getByText(/pengegave/i)).toHaveCount(0);
  // JavaScript's \s also matches the no-break space the engine writes in amounts.
  await expect(page.getByText(/\d\s?\d{3}\s?kr/)).toHaveCount(0);
  await checkEveryWidth(page);

  // A reload resumes on 06 with no recap. (No title check right after a load: WebKit can
  // apply the route's own title late, #215.)
  await page.reload();
  await expect(heading).toBeVisible();
  await expect(page.getByRole("button", { name: /Videre/ })).toBeVisible();

  await group.getByRole("button", { name: "Genser 3" }).click();
  await expect(group.getByRole("button", { name: "Genser 3" })).toHaveAttribute(
    "aria-pressed",
    "true",
  );
  const preview = await hoodieAndToken(page, 3);
  expect(preview.token).not.toBe("");
  expect(preview.hoodie).toBe(preview.token);
  await page.getByRole("button", { name: /Videre/ }).click();

  const gift = page.getByRole("heading", { level: 1, name: /^Du har fått / });
  await expect(gift).toBeFocused();
  await expect(page).toHaveTitle("Pengegave · LifeMode");
  const shown = await hoodieAndToken(page, 3);
  expect(shown.token).not.toBe("");
  expect(shown.hoodie).toBe(shown.token);

  // The look is stored: a reload shows it again.
  await page.reload();
  await expect(gift).toBeVisible();
  const reloaded = await hoodieAndToken(page, 3);
  expect(reloaded.token).not.toBe("");
  expect(reloaded.hoodie).toBe(reloaded.token);

  // The result (13) wears the look too.
  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Du sparte hele pengegaven." }),
  ).toBeFocused();
  const result = await hoodieAndToken(page, 3);
  expect(result.token).not.toBe("");
  expect(result.hoodie).toBe(result.token);
  expect(requests.offOrigin).toEqual([]);
});
