// Surface 08 «Hjem» and the month loop (spec 2.6), in all three browsers against the
// compose stack: sign up, pick a goal and a look, save the whole pengegave and close its
// result. January's hub shows the timeline, the mirror, «Denne måneden» and the CTA; one
// tap continues to a quiet February, and two more to April, an active month, which opens
// on its drawn event. The first option the event doesn't lock is chosen, its result is
// closed, and «Fortsett» leads back to April's hub, whose «Denne måneden» now says
// something happened. February's hub, the event and April's hub are checked at every
// width with axe, for horizontal scroll and for the one live region (January's hub is the
// same surface and gets its parts and focus checked); at 320 px the hub keeps the timeline,
// the mirror, «Denne måneden» and the CTA in view (UX-DR38). Story 2.7: the gift's result
// shows its wellbeing chips, each hub shows the wellbeing tile under «Denne måneden» (its
// (i) opens the sheet on the trivselsmål), and April's result shows the chosen option's
// wellbeing chip; the hubs with the tile get the same width, axe and scroll checks.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  waitForAnimations,
  watchRequests,
  WIDTHS,
} from "./helpers";

function uniqueEmail(): string {
  return `e2e.continue.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

/** The hub's four parts, each visible (UX-DR38). */
async function expectHubParts(page: Page, cta: RegExp) {
  await expect(page.getByTestId("timeline")).toBeVisible();
  await expect(page.getByTestId("scene")).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "Denne måneden" })).toBeVisible();
  await expect(page.getByRole("button", { name: cta })).toBeVisible();
}

/** The wellbeing tile under «Denne måneden» (Story 2.7, UX-DR13): the score out of 100
 *  with its pill word, and the three parts each with a value and a word. */
async function expectWellbeingTile(page: Page, footer: string) {
  const tile = page.getByRole("region", { name: "Trivsel" });
  await expect(tile).toBeVisible();
  await expect(tile.getByText("/100")).toBeVisible();
  await expect(tile.getByRole("listitem")).toHaveText([
    /^Stress \d+ (lavt|middels|høyt)$/,
    /^Fritid \d+ (bra|ok|lite)$/,
    /^Sosialt \d+ (bra|ok|lite)$/,
  ]);
  await expect(tile.getByText(footer, { exact: true })).toBeVisible();
}

/** Signs up, picks a goal and a look, saves the whole gift and closes its result. */
async function throughTheGift(page: Page): Promise<void> {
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
  // Saving it all: stress −2 and social −2, one chip each after the money (Story 2.7).
  await expect(page.getByText("Stress \u22122", { exact: true })).toBeVisible();
  await expect(page.getByText("Sosialt \u22122", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Fortsett" }).click();
}

test("the hub continues month by month, and April opens on its drawn event", async ({
  page,
  baseURL,
  browserName,
}) => {
  // Four setup gates, three surfaces at four widths with axe and a dozen requests: WebKit
  // gets the slow-test budget, as in gift.spec.ts. Firefox too since Story 5.1, whose
  // inbox in the pane axe also checks at 1280 px (about 33 s under a parallel run).
  test.slow(browserName !== "chromium");
  const requests = watchRequests(page, baseURL!);
  await throughTheGift(page);

  // January's hub: the hidden h1 has focus, the CTA names the next month.
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  await expect(page).toHaveTitle("Hjem · LifeMode");
  await expectHubParts(page, /Fortsett til februar/);
  // #257: January's «Denne måneden» names the pengegave, the month's only choice.
  await expect(page.getByText("Du fikk pengegaven og tok ditt første valg.")).toBeVisible();
  await expect(page.getByRole("img")).toHaveCount(1);
  await expect(page.getByTestId("scene-marker")).toHaveText("Mak");
  // «Meny», the phone sticker (Story 5.1), the timeline's «Året ›» (Story 4.2) and the
  // tabs, Hjem, Plan, Mobil, Jobb and Penger (Story 3.1; Plan since 6.1).
  await expect(page.getByRole("main").getByRole("link")).toHaveCount(3);
  await expect(page.getByRole("main").getByRole("link", { name: /^Året/ })).toHaveCount(1);
  await expect(page.getByTestId("scene-stickers").getByRole("link")).toHaveText(["Mobil"]);
  await expect(
    page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true").getByRole("link"),
  ).toHaveText(["Hjem", "Plan", "Mobil", "Jobb", "Penger"]);
  // January after saving the whole gift: stress 18, free time 100, social 58 (ok: 50-59);
  // score 80.
  await expectWellbeingTile(page, "Trivselsmålet er 50.");
  const january = page.getByRole("region", { name: "Trivsel" });
  await expect(january.getByRole("listitem")).toHaveText([
    "Stress 18 lavt",
    "Fritid 100 bra",
    "Sosialt 58 ok",
  ]);
  await expect(january.getByText("Det går bra")).toBeVisible();

  // One tap: a quiet February, the hub again with focus on its new h1.
  await page.getByRole("button", { name: /Fortsett til februar/ }).click();
  const february = page.getByRole("heading", { level: 1, name: "Hjem, februar" });
  await expect(february).toBeFocused();
  await expect(page.getByText("Februar · 15 år · 2026")).toBeAttached();
  await expectHubParts(page, /Fortsett til mars/);
  // No wage or spending chip yet: the quiet line from Story 6.3 (T-268, #276).
  await expect(page.getByText("Ingen lønn denne måneden.")).toBeVisible();
  await expectWellbeingTile(page, "Trivselsmålet er 50.");
  // The (i) opens the sheet on the trivselsmål, and «Skjønner» returns focus to it.
  const info = page.getByRole("button", { name: "Hva er trivselsmålet?" });
  // A real click: with penger.spec.ts, the only real-browser WebKit check of #269. Keep it.
  await info.click();
  const sheet = page.getByRole("dialog", { name: "Trivselsmålet" });
  await expect(sheet).toBeVisible();
  await waitForAnimations(page);
  await expectNoSeriousAxeFindings(page);
  await sheet.getByRole("button", { name: "Skjønner" }).click();
  await expect(sheet).toBeHidden();
  await expect(info).toBeFocused();
  await checkEveryWidth(page);
  await page.setViewportSize({ width: 320, height: 800 });
  await expectHubParts(page, /Fortsett til mars/);
  // All four parts in view at once at 320 px (UX-DR38), from the top of the page: the
  // (i) closed above keeps focus further down, under the wellbeing tile.
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect(page.getByTestId("timeline")).toBeInViewport();
  await expect(page.getByTestId("scene")).toBeInViewport();
  await expect(page.getByRole("heading", { level: 2, name: "Denne måneden" })).toBeInViewport();
  await expect(page.getByRole("button", { name: /Fortsett til mars/ })).toBeInViewport();

  // A reload keeps February: the month is stored, never inferred.
  await page.reload();
  await expect(february).toBeFocused();

  // March is quiet too; April is active and opens on its event.
  await page.getByRole("button", { name: /Fortsett til mars/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, mars" })).toBeFocused();
  await page.getByRole("button", { name: /Fortsett til april/ }).click();
  const event = page.getByRole("heading", { level: 1, name: "Hva gjør du?" });
  await expect(event).toBeFocused();
  await expect(page.getByTestId("scene")).toHaveAttribute("data-dim", "true");
  await checkEveryWidth(page);

  // The first option the engine doesn't lock; its result, then April's hub.
  await page.locator('main button:not([aria-disabled="true"])').first().click();
  await expect(page.getByRole("list", { name: "Hva endret seg" })).toBeVisible();
  // Every option has a wellbeing effect: at least one wellbeing chip (Story 2.7).
  await expect(page.getByText(/^(Stress|Sosialt) [+\u2212]\d+$/).first()).toBeVisible();
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, april" })).toBeFocused();
  await expectHubParts(page, /Fortsett til mai/);
  // April held an event, but there is still no wage or spending chip: the quiet line (T-268).
  await expect(page.getByText("Ingen lønn denne måneden.")).toBeVisible();
  await expectWellbeingTile(page, "Trivselsmålet er 50.");
  await checkEveryWidth(page);
  expect(requests.offOrigin).toEqual([]);
});
