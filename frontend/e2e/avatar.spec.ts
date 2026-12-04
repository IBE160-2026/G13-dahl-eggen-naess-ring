// Surface 06 «Utseende» (spec 2.4), in all three browsers against the compose stack: sign
// up, pick a goal, land on the look step, reload (still the look step, «Blå genser»
// checked, the goal not asked), tab through it at 320 px (the 3 × 2 grid), pick «Lilla
// genser», confirm, and then the mirror figure wears look 4's hoodie and shade on the gift
// (surface 07) and on the result (surface 13). The look step is checked at every width
// with axe, for horizontal scroll and for the one live region.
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

/** The scene's computed hoodie and shade colours, and look `n`'s tokens, on the page. */
async function hoodies(page: Page, n: number) {
  return page.getByTestId("scene").evaluate((scene, look) => {
    const probe = document.createElement("div");
    scene.appendChild(probe);
    const colour = (value: string) => {
      probe.style.color = value;
      return getComputedStyle(probe).color;
    };
    const result = {
      actual: [colour("var(--sc-hoodie)"), colour("var(--sc-hoodie-shade)")],
      expected: [colour(`var(--sc-look-${look}-hoodie)`), colour(`var(--sc-look-${look}-shade)`)],
    };
    probe.remove();
    return result;
  }, n);
}

test("a new player picks a look and the mirror wears it on the gift and the result", async ({
  page,
  baseURL,
  browserName,
}) => {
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
  await page.getByRole("button", { name: /Velg utseende/ }).click();

  const heading = page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" });
  await expect(heading).toBeFocused();
  await expect(page).toHaveTitle("Utseende · LifeMode");
  const group = page.getByRole("group", { name: "Utseende" });
  await expect(group.getByRole("radio")).toHaveCount(6);
  await expect(page.getByRole("textbox")).toHaveCount(0);
  await expect(page.getByRole("img")).toHaveCount(1);
  await expect(page.getByRole("img")).toHaveAccessibleName(/Mak/);
  await expect(page.getByTestId("timeline")).toHaveCount(0);
  await expect(page.getByRole("link")).toHaveCount(1);
  await expect(page.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
  // No amount before the gift screen.
  await expect(page.getByText(/kr/)).toHaveCount(0);
  await checkEveryWidth(page);

  // A reload lands on the same step: the goal isn't asked again, look 1 is picked.
  await page.reload();
  await expect(heading).toBeVisible();
  await expect(page.getByRole("group", { name: "Livsmål" })).toHaveCount(0);
  await expect(page.getByRole("radio", { name: "Blå genser" })).toBeChecked();
  await expect(page.getByTestId("look-name")).toHaveText("Blå genser");

  // At 320 px the looks sit in a 3 × 2 grid; the keyboard order is still «Meny», the look
  // group (one stop, on the checked look) and then the confirm. Focus starts on the h1,
  // which sits between «Meny» and the group and is not a tab stop. WebKit skips links on
  // plain Tab (as Safari does), so it tabs with Alt there. Playwright's WebKit on Windows
  // reaches links with neither (#204), so there the order is checked from the group on.
  const linksByKeyboard = !(browserName === "webkit" && process.platform === "win32");
  const tab = browserName === "webkit" && linksByKeyboard ? "Alt+Tab" : "Tab";
  await page.setViewportSize({ width: 320, height: 800 });
  await expect(heading).toBeFocused();
  if (linksByKeyboard) {
    await page.keyboard.press(`Shift+${tab}`);
    await expect(page.getByRole("link", { name: "Meny" })).toBeFocused();
  }
  await page.keyboard.press(tab);
  await expect(page.getByRole("radio", { name: "Blå genser" })).toBeFocused();
  await page.keyboard.press(tab);
  await expect(page.getByRole("button", { name: /Start som 15-åring/ })).toBeFocused();

  await page.getByRole("radio", { name: "Lilla genser" }).check();
  await expect(page.getByTestId("look-name")).toHaveText("Lilla genser");
  const preview = await hoodies(page, 4);
  expect(preview.actual).toEqual(preview.expected);
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();

  const gift = page.getByRole("heading", { level: 1, name: /^Du har fått / });
  await expect(gift).toBeFocused();
  await expect(page).toHaveTitle("Pengegave · LifeMode");
  const onGift = await hoodies(page, 4);
  expect(onGift.actual).toEqual(onGift.expected);
  expect(onGift.actual).not.toEqual((await hoodies(page, 1)).expected);

  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Du sparte hele pengegaven." }),
  ).toBeFocused();
  const onResult = await hoodies(page, 4);
  expect(onResult.actual).toEqual(onResult.expected);
  expect(requests.offOrigin).toEqual([]);
});
