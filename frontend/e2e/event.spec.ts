// Surface 12 «Hendelse» and its result (spec 2.5), in all three browsers against the
// compose stack: sign up, pick a goal and a look, save the whole pengegave (0 kr left on
// the current account), close its result, then store E-004 «Skjermen sprakk» as the
// month's event with `prepareEvent` (month 1 is never drawn; continue.spec.ts reaches a
// drawn event) and reload. The event shows the dimmed mirror, the four facts and the
// options; the repair is locked and reads what it lacks. Choosing to live with the cracks
// shows its result, and «Fortsett» leads to the hub («Hjem, januar», Story 2.6). Each gate
// is checked at every width with axe, for horizontal scroll and for the one live region.
// The result's «Hvorfor?» (Story 9.1) names the choice and says it set the wellbeing; the
// choice moved no money, so there is no account line. It is checked open at every width.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  prepareEvent,
  watchRequests,
  WIDTHS,
} from "./helpers";

const NBSP = " ";

function uniqueEmail(): string {
  return `e2e.event.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

/** Signs up, picks a goal and a look, and saves the whole gift; returns the address. */
async function throughTheGift(page: Page): Promise<string> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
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
  return email;
}

test("a stored event is shown, a locked option says what it lacks, and a choice shows its result", async ({
  page,
  baseURL,
  browserName,
}) => {
  // Three setup gates, two gates at four widths with axe, and two reloads: WebKit gets the
  // slow-test budget, as in gift.spec.ts.
  // Firefox too since Story 5.1, whose inbox in the pane axe also checks at 1280 px
  // (26-28 s alone, against a 30 s limit).
  test.slow(browserName !== "chromium");
  const requests = watchRequests(page, baseURL!);
  const email = await throughTheGift(page);
  prepareEvent(email, "E-004");
  const game = await page.request.get("/api/game");
  expect(game.status()).toBe(200);
  // No wellbeing effect of an option before the pick (FR-13, AD-13). The wellbeing tile and
  // the results' chips name stress and social life (Story 2.7), so they are left out, as
  // in the backend's test_game_api.py; the event part and every other part are searched.
  const { state: shown } = (await game.json()) as { state: Record<string, unknown> };
  const rest = Object.fromEntries(
    Object.entries(shown).filter(([key]) => key !== "wellbeing" && key !== "results"),
  );
  for (const part of [JSON.stringify(shown.event), JSON.stringify(rest)]) {
    expect(part).not.toContain("stress");
    expect(part).not.toContain("social");
  }

  await page.reload();
  const heading = page.getByRole("heading", { level: 1, name: "Hva gjør du?" });
  await expect(heading).toBeFocused();
  await expect(page).toHaveTitle("Skjermen sprakk · LifeMode");
  await expect(page.getByTestId("scene")).toHaveAttribute("data-dim", "true");
  await expect(page.getByTestId("scene-marker")).toHaveText("Mak");
  await expect(page.getByRole("img")).toHaveCount(1);
  const facts = page.getByLabel("Dette har du");
  await expect(facts.getByRole("term")).toHaveText([
    "Brukskonto",
    "Sparekonto",
    "Gjeld",
    "Faste utgifter",
  ]);
  await expect(facts.getByRole("definition").first()).toHaveText(`0${NBSP}kr`);
  await expect(facts.getByRole("definition").last()).toHaveText(`0${NBSP}kr i mnd.`);
  const repair = page.getByRole("button", { name: /Reparere skjermen nå/ });
  await expect(repair).toHaveAttribute("aria-disabled", "true");
  await expect(repair).toHaveAccessibleDescription(`Mangler 2${NBSP}500${NBSP}kr`);
  await expect(page.getByText(`Mangler 2${NBSP}500${NBSP}kr`)).toBeVisible();
  // The timeline is inert: «Meny» is the only link.
  await expect(page.getByTestId("timeline")).toHaveAttribute("inert", "");
  // The tabs show over the event gate, so the bank is reachable (Story 3.1).
  await expect(page.getByRole("main").getByRole("link")).toHaveCount(1);
  await expect(
    page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true").getByRole("link"),
  ).toHaveText(["Hjem", "Mobil", "Penger"]);
  await checkEveryWidth(page);

  // A tap on the locked option sends nothing; the free option is chosen.
  const actions: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && new URL(request.url()).pathname === "/api/game/actions") {
      actions.push(request.url());
    }
  });
  await repair.click({ force: true });
  await expect(heading).toBeVisible();
  expect(actions).toEqual([]);
  await page.getByRole("button", { name: /Leve med sprekkene/ }).click();
  const result = page.getByRole("heading", { level: 1, name: "Du lever med sprekkene." });
  await expect(result).toBeFocused();
  await expect(page).toHaveTitle("Du lever med sprekkene. · LifeMode");
  await expect(page.getByRole("img")).toHaveAccessibleName(
    // The scene's own alt, then the room's (Story 8.1).
    "Speilbildet smiler: Sprukket. Det står ingen moped utenfor vinduet. Ingen lapp henger på speilet. Mobilen er hel.",
  );
  await expect(page.getByText("Rommet er som før.")).toBeVisible();
  // The tabs show over the result gate (Story 3.1); «Meny» and the timeline's «Året ›»
  // (Story 4.2) are the only other links.
  await expect(page.getByRole("main").getByRole("link")).toHaveText(["Meny", /^Året/]);
  await expect(
    page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true").getByRole("link"),
  ).toHaveText(["Hjem", "Mobil", "Penger"]);
  await checkEveryWidth(page);

  // «Hvorfor?» opens in place by key and keeps focus (Story 9.1).
  await page.setViewportSize({ width: 390, height: 800 });
  const why = page.getByRole("button", { name: "Hvorfor?" });
  await why.press("Enter");
  await expect(why).toHaveAttribute("aria-expanded", "true");
  await expect(why).toBeFocused();
  const panel = page.locator(`[id="${await why.getAttribute("aria-controls")}"]`);
  await expect(panel.getByRole("listitem")).toHaveText([
    "I januar valgte du «Leve med sprekkene».",
    "Trivselen endret seg fordi du valgte dette.",
  ]);
  await checkEveryWidth(page);

  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  await expect(page).toHaveTitle("Hjem · LifeMode");
  // After a reload neither the event nor its result shows.
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeVisible();
  expect(requests.offOrigin).toEqual([]);
});
