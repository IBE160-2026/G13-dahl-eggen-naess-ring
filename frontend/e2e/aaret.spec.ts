// Surface 19, Året (Story 4.2, UX-DR30), in all three browsers against the compose stack.
// The spec signs up, saves the whole pengegave and plays to March, answering each drawn
// event with the first option the engine doesn't lock. On March's hub «Året ›» opens
// /aaret: focus on its h1 («15 år · 2026»), the title «Året · LifeMode», the life bar,
// the chart opened on March with «Neste måned» locked, and the unlocks. «Forrige måned»
// steps to February and a month's button to January, each read once in the one live
// region; «Vis som tabell» opens the same figures as a table. Året is checked at the four
// widths with axe, for horizontal scroll and for the one live region; «Tilbake» returns to
// the hub, and the timeline's month bar leads to Året too.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

const MONTHS = ["januar", "februar", "mars"];

function uniqueEmail(): string {
  return `e2e.aaret.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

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
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
}

/** From January's hub to March's: each month's CTA, and each drawn event answered and its
 *  result closed. */
async function playToMarch(page: Page): Promise<void> {
  for (let index = 1; index < MONTHS.length; index += 1) {
    await page.getByRole("button", { name: `Fortsett til ${MONTHS[index]}` }).click();
    const hub = page.getByRole("heading", { level: 1, name: `Hjem, ${MONTHS[index]}` });
    const event = page.getByRole("heading", { level: 1, name: "Hva gjør du?" });
    await expect(hub.or(event)).toBeFocused();
    if (await event.isVisible()) {
      await page.locator('main button:not([aria-disabled="true"])').first().click();
      await expect(page.getByRole("list", { name: "Hva endret seg" })).toBeVisible();
      await page.getByRole("button", { name: "Fortsett" }).click();
      await expect(hub).toBeFocused();
    }
  }
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

test("«Året ›» opens the year: the chart steps and announces, the table opens, «Tilbake» returns", async ({
  page,
  baseURL,
}) => {
  // Three months of requests and four widths with axe: every browser gets the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await throughTheGift(page);
  await playToMarch(page);
  await page.setViewportSize({ width: 390, height: 800 });

  await page.getByRole("link", { name: /^Året, / }).click();
  await expect(page).toHaveURL(/\/aaret$/);
  const heading = page.getByRole("heading", { level: 1, name: "15 år · 2026" });
  await expect(heading).toBeFocused();
  await expect(page).toHaveTitle("Året · LifeMode");

  const life = page.getByRole("region", { name: "Hele livet i spillet" }).getByRole("listitem");
  await expect(life).toHaveText([
    "15 år: 3 av 12 måneder",
    "16 år: 0 av 12 måneder",
    "17 år: 0 av 12 måneder",
    "18 år: 0 av 12 måneder",
    "19 år: 0 av 12 måneder",
  ]);

  // Three months with figures; the nine later ones are no buttons.
  const chart = page.getByRole("group", { name: "Inn og ut per måned" });
  const months = chart.getByRole("button");
  await expect(months).toHaveCount(3);
  await expect(months.nth(2)).toHaveAttribute("aria-pressed", "true");
  const money = page.getByRole("region", { name: "Pengene dine i år" });
  const detailName = money.getByRole("heading", { level: 3 });
  await expect(detailName).toHaveText("Mars · Åpent nå");
  const next = page.getByRole("button", { name: "Neste måned" });
  const previous = page.getByRole("button", { name: "Forrige måned" });
  await expect(next).toHaveAttribute("aria-disabled", "true");
  await expect(page.getByText(/^Året så langt: inn /)).toBeVisible();
  const unlocks = page.getByRole("region", { name: "Låses opp etter hvert" });
  await expect(unlocks.getByRole("heading", { level: 3, name: "Mopedlappen" })).toBeVisible();
  await expect(unlocks).toContainText("fra 16 år");
  await checkEveryWidth(page);
  await page.setViewportSize({ width: 390, height: 800 });

  // The arrow steps to February from the keyboard, keeps focus, and reads it once in the one
  // live region (the announcer alternates a trailing no-break space).
  const region = page.locator('[aria-live="polite"]');
  await previous.focus();
  await previous.press("Enter");
  await expect(previous).toBeFocused();
  await expect(detailName).toHaveText("Februar");
  await expect(months.nth(1)).toHaveAttribute("aria-pressed", "true");
  await expect(region).toHaveText(/^Februar: inn [^,]+\skr, ut [^,]+\skr, rente [^,]+\skr\s?$/);

  // A month's button: January, the first month, so «Forrige måned» takes the locked look.
  await months.nth(0).click();
  await expect(detailName).toHaveText("Januar");
  await expect(region).toHaveText(/^Januar: inn [^,]+\skr, ut [^,]+\skr, rente [^,]+\skr\s?$/);
  await expect(previous).toHaveAttribute("aria-disabled", "true");
  await expect(months.nth(0)).toHaveAccessibleName(/^Januar: inn /);

  // The table lists the same three months.
  await page.getByText("Vis som tabell").click();
  const table = page.getByRole("table");
  await expect(table).toBeVisible();
  await expect(table.getByRole("row")).toHaveCount(4);
  await expect(table.getByRole("row").nth(3)).toContainText("Mars");
  await checkEveryWidth(page);

  // «Tilbake» returns to the hub; the timeline's month bar leads back to Året.
  await page.setViewportSize({ width: 390, height: 800 });
  await page.getByRole("link", { name: "Tilbake" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, mars" })).toBeFocused();
  await page.getByTestId("timeline-bar").click();
  await expect(page).toHaveURL(/\/aaret$/);
  await expect(heading).toBeFocused();
  expect(requests.offOrigin).toEqual([]);
});
