// Surface 23, the year end (Story 4.1, FR-15), in all three browsers against the compose
// stack. The stack has no seeded users, so the spec signs up, picks a goal and a look,
// saves the whole pengegave and plays to December the way continue.spec.ts does,
// answering each drawn event with the first option the engine doesn't lock. December
// opens on the year end: focus on its h1, the title «<heading> · LifeMode», the year's
// chips and the teaser, checked at the four widths with axe, for horizontal scroll and for
// the one live region. «Fortsett» leads to December's hub with its CTA; a reload shows the
// year end once more (the page session is gone), and «Ferdig for nå» then leads to the hub
// with the saved line, and the CTA still continues to January.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

const MONTHS = [
  "januar",
  "februar",
  "mars",
  "april",
  "mai",
  "juni",
  "juli",
  "august",
  "september",
  "oktober",
  "november",
  "desember",
];

function uniqueEmail(): string {
  return `e2e.year.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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
  await expect(
    page.getByRole("heading", { level: 1, name: "Du sparte hele pengegaven." }),
  ).toBeFocused();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
}

/** From January's hub to December: each month's CTA, and each drawn event answered and its
 *  result closed. */
async function playToDecember(page: Page): Promise<void> {
  for (let index = 1; index < MONTHS.length; index += 1) {
    await page.getByRole("button", { name: `Fortsett til ${MONTHS[index]}` }).click();
    const hub = page.getByRole("heading", { level: 1, name: `Hjem, ${MONTHS[index]}` });
    const event = page.getByRole("heading", { level: 1, name: "Hva gjør du?" });
    const yearEnd = page.getByRole("heading", { level: 1, name: / er over$/ });
    await expect(hub.or(event).or(yearEnd)).toBeFocused();
    if (await event.isVisible()) {
      await page.locator('main button:not([aria-disabled="true"])').first().click();
      await expect(page.getByRole("list", { name: "Hva endret seg" })).toBeVisible();
      await page.getByRole("button", { name: "Fortsett" }).click();
      await expect(hub.or(yearEnd)).toBeFocused();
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

test("December opens on the year end; «Fortsett» and «Ferdig for nå» lead to the hub", async ({
  page,
  baseURL,
}) => {
  // Twelve months of requests and four widths with axe: every browser gets the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await throughTheGift(page);
  await playToDecember(page);

  const heading = page.getByRole("heading", { level: 1, name: "2026 er over" });
  await expect(heading).toBeFocused();
  await expect(page).toHaveTitle("2026 er over · LifeMode");
  await expect(page.getByText(/kr inn$/)).toBeVisible();
  await expect(page.getByText(/kr ut$/)).toBeVisible();
  // Story 6.5: the year's tax line under the chips; this player has no job, so no wages.
  await expect(page.getByText("Ingen skatt i år: du har ikke hatt lønn.")).toBeVisible();
  const next = page.getByRole("region", { name: "Neste" });
  await expect(next.getByRole("heading", { level: 2, name: "Mopedlappen" })).toBeVisible();
  await expect(next).toContainText("fra 16 år");
  await expect(page.getByRole("list", { name: "Hva endret seg i år" })).toContainText(
    "Trivselsmålet er 50.",
  );
  await expect(page.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
  await checkEveryWidth(page);

  // «Fortsett»: December's hub, and nothing locks the player out.
  await page.getByRole("button", { name: "Fortsett", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, desember" })).toBeFocused();
  await expect(page.getByRole("button", { name: /Fortsett til januar/ })).toBeVisible();
  await expect(page.getByText("Alt er lagret.", { exact: false })).toHaveCount(0);

  // A reload starts a new page session: the year end shows once more.
  await page.reload();
  await expect(heading).toBeFocused();

  // «Ferdig for nå»: the hub with the saved line, and the CTA still continues.
  await page.getByRole("button", { name: "Ferdig for nå" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, desember" })).toBeFocused();
  const saved = "Alt er lagret. Du kan fortsette når du vil.";
  await expect(page.getByText(saved, { exact: true })).toBeVisible();
  // Announced after the hub's heading, in the one live region.
  await expect(page.locator('[aria-live="polite"]')).toHaveText(`Hjem, desember. ${saved}`);
  await checkEveryWidth(page);
  await page.getByRole("button", { name: /Fortsett til januar/ }).click();
  // January is an active month: its hub, or its drawn event first.
  const january = page.getByRole("heading", { level: 1, name: "Hjem, januar" });
  const event = page.getByRole("heading", { level: 1, name: "Hva gjør du?" });
  await expect(january.or(event)).toBeFocused();
  await expect(page.getByText("Januar · 16 år · 2027")).toBeAttached();
  expect(requests.offOrigin).toEqual([]);
});
