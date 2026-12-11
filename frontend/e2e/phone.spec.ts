// The phone (spec 5.1): surfaces 09 (toast), 10 (inbox) and 11 (thread), in all three
// browsers against the compose stack. Month 1 gets no drawn messages, and from month 2
// the selection step (Story 5.2) draws them, so the test fixes each month's messages with
// `prepareMessages` (psql, as `copySeededLife`). Sign up, pick a goal and a
// look, save the whole pengegave and close its result; under the start gates /mobil sends
// the player to /hjem. January's hub has nothing new: the sticker reads «Mobil». Two
// messages are stored for January and the page reloaded: below 1100 px the toast comes
// first with «og 1 til», the sticker reads «2 nye» (named «2 nye meldinger») and the tab
// «Mobil, 2 nye»; from 1100 px the pane holds the inbox and the toast is hidden. Esc in
// the toast closes it with focus on «Denne måneden», and a reload brings it back. The toast
// opens the thread; back in the inbox that row has lost its dot and the counts are one
// less, and a reload restores both. An unknown key shows the not-found text. A row in the
// pane opens the thread in the centre column. Next month (its drawn messages replaced) the
// two sit under «Tidligere» with no mark, and a third stored for February is the only new
// one. Every phone screen is
// checked at every width with axe, for horizontal scroll and for the one live region.
// (E4 in the Epic 5 retro, 2026-12-11: one test became three, each with its own life, so
// WebKit has a whole time limit for each part.)
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  prepareMessages,
  watchRequests,
  WIDTHS,
} from "./helpers";

const FIRST = { id: "M-001", month: 1 };
const SECOND = { id: "M-002", month: 1 };
const THIRD = { id: "M-003", month: 2 };

function uniqueEmail(): string {
  return `e2e.phone.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
  await page.setViewportSize({ width: 390, height: 800 });
}

function tabs(page: Page) {
  return page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true");
}

function sticker(page: Page) {
  return page.getByTestId("scene-stickers").getByRole("link");
}

/** Signs up and stops on the goal screen, a full-screen gate. */
async function signUp(page: Page): Promise<string> {
  const email = uniqueEmail();
  const response = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(response.status()).toBe(204);
  return email;
}

/** Picks a goal and a look, saves the whole gift and closes its result. */
async function throughTheGift(page: Page) {
  await page.goto("/hjem");
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toBeFocused();
  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
}

/** Signs up, goes through the gift, and stores January's two messages. */
async function twoInJanuary(page: Page): Promise<string> {
  await page.setViewportSize({ width: 390, height: 800 });
  const email = await signUp(page);
  await throughTheGift(page);
  prepareMessages(email, [FIRST, SECOND]);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  return email;
}

test("the toast and the counts, and the inbox in the pane from 1100 px", async ({
  page,
  baseURL,
}) => {
  // Two screens at four widths with axe, and a reload.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await page.setViewportSize({ width: 390, height: 800 });
  const email = await signUp(page);

  // Under a full-screen gate the phone isn't reachable.
  await page.goto("/mobil");
  await expect(page).toHaveURL(/\/hjem$/);
  await expect(page.getByRole("radio", { name: /Spare til noe stort/ })).toBeVisible();
  await throughTheGift(page);

  // Nothing new: «Mobil» on the sticker and the tab, no toast.
  await expect(sticker(page)).toHaveAccessibleName("Mobil");
  await expect(tabs(page).getByRole("link", { name: "Mobil", exact: true })).toBeVisible();
  await expect(page.getByTestId("message-toast")).toHaveCount(0);

  // Two arrive in January.
  prepareMessages(email, [FIRST, SECOND]);
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  const toast = page.getByTestId("message-toast");
  await expect(toast).toBeVisible();
  await expect(toast).toContainText("Mamma");
  await expect(toast).toContainText("og 1 til");
  // First in reading order: the first link in the page's main column.
  await expect(page.getByRole("main").getByRole("link").first()).toHaveAttribute(
    "href",
    "/mobil/m1-0",
  );
  await expect(sticker(page)).toHaveAccessibleName("2 nye meldinger");
  await expect(sticker(page)).toHaveText("2 nye");
  await expect(tabs(page).getByRole("link", { name: "Mobil, 2 nye" })).toBeVisible();
  await checkEveryWidth(page);

  // From 1100 px the pane holds the inbox and the toast is hidden.
  await page.setViewportSize({ width: 1280, height: 800 });
  await expect(toast).toBeHidden();
  const pane = page.getByRole("complementary", { name: "Mobilen" });
  await expect(pane.getByRole("heading", { level: 2, name: "Meldinger" })).toBeVisible();
  await expect(pane.getByRole("heading", { name: "Nye i januar" })).toBeVisible();
  await expect(pane.getByTestId("message-row")).toHaveCount(2);
  await page.setViewportSize({ width: 390, height: 800 });

  // Esc inside the toast closes it, and focus goes to «Denne måneden».
  await toast.getByRole("link").focus();
  await page.keyboard.press("Escape");
  await expect(toast).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 2, name: "Denne måneden" })).toBeFocused();
  // The closed toast lives in the page session only.
  await page.reload();
  await expect(toast).toBeVisible();

  expect(requests.offOrigin).toEqual([]);
});

test("the thread, with marks that live in the page only, and an unknown key", async ({
  page,
  baseURL,
}) => {
  // Three screens at four widths with axe, and a reload.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await twoInJanuary(page);

  // The toast opens the thread: read-only, with a back link to the inbox.
  const toast = page.getByTestId("message-toast");
  await toast.getByRole("link").click();
  await expect(page).toHaveURL(/\/mobil\/m1-0$/);
  await expect(page.getByRole("heading", { level: 1, name: "Mamma" })).toBeFocused();
  await expect(page).toHaveTitle("Mamma, januar · LifeMode");
  await expect(page.getByText("Vi betaler mobilen din til du fyller 18.")).toBeVisible();
  await expect(page.getByRole("main").getByRole("button")).toHaveCount(0);
  await expect(page.getByRole("main").getByRole("textbox")).toHaveCount(0);
  await checkEveryWidth(page);

  // Back in the inbox the opened row has no mark, and the counts are one less.
  await page.getByRole("link", { name: "Tilbake til meldingene" }).click();
  await expect(page).toHaveURL(/\/mobil$/);
  await expect(page.getByRole("heading", { level: 1, name: "Meldinger" })).toBeFocused();
  await expect(page).toHaveTitle("Meldinger · LifeMode");
  const rows = page.getByRole("main").getByTestId("message-row");
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(0)).not.toHaveAttribute("data-unread");
  await expect(rows.nth(1)).toHaveAttribute("data-unread", "true");
  await expect(rows.nth(1)).toContainText("Hei Mak!");
  await expect(tabs(page).getByRole("link", { name: "Mobil, 1 ny" })).toBeVisible();
  await expect(tabs(page).getByRole("link", { name: "Mobil, 1 ny" })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await checkEveryWidth(page);

  // A reload forgets what was opened.
  await page.reload();
  await expect(rows.nth(0)).toHaveAttribute("data-unread", "true");
  await expect(tabs(page).getByRole("link", { name: "Mobil, 2 nye" })).toBeVisible();

  // An unknown key: the not-found text, and a link back.
  await page.goto("/mobil/ukjent");
  await expect(page.getByRole("heading", { level: 1, name: "Fant ikke meldingen" })).toBeFocused();
  await expect(page.getByRole("link", { name: "Til meldingene" })).toHaveAttribute(
    "href",
    "/mobil",
  );
  await checkEveryWidth(page);

  // From 1100 px a row in the pane opens the thread in the centre column.
  const pane = page.getByRole("complementary", { name: "Mobilen" });
  await page.goto("/hjem");
  await page.setViewportSize({ width: 1280, height: 800 });
  await pane.getByTestId("message-row").nth(1).click();
  await expect(page).toHaveURL(/\/mobil\/m1-1$/);
  await expect(
    page.getByRole("main").getByRole("heading", { level: 1, name: "Emma" }),
  ).toBeFocused();
  await expect(page.getByRole("complementary")).toHaveCount(0);
  await page.setViewportSize({ width: 390, height: 800 });

  expect(requests.offOrigin).toEqual([]);
});

test("next month the two are earlier, and a third is new", async ({ page, baseURL }) => {
  // A month continued and one screen at four widths with axe (/code-review of PR #461).
  test.slow();
  const requests = watchRequests(page, baseURL!);
  const email = await twoInJanuary(page);

  // Next month the two are earlier, unmarked and uncounted; a third is February's.
  await page.goto("/hjem");
  await page.getByRole("button", { name: /Fortsett til februar/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, februar" })).toBeFocused();
  // February's drawn and bank messages (Story 5.2) are replaced by the three prepared.
  prepareMessages(email, [FIRST, SECOND, THIRD]);
  await page.goto("/mobil");
  await expect(page.getByRole("heading", { level: 1, name: "Meldinger" })).toBeFocused();
  const fresh = page.getByRole("region", { name: "Nye i februar" });
  const earlier = page.getByRole("region", { name: "Tidligere" });
  await expect(fresh.getByTestId("message-row")).toHaveCount(1);
  await expect(fresh.getByTestId("message-row")).toContainText("Banken");
  await expect(earlier.getByTestId("message-row")).toHaveCount(2);
  await expect(earlier.getByTestId("unread-dot")).toHaveCount(0);
  await expect(tabs(page).getByRole("link", { name: "Mobil, 1 ny" })).toBeVisible();
  await checkEveryWidth(page);

  expect(requests.offOrigin).toEqual([]);
});
