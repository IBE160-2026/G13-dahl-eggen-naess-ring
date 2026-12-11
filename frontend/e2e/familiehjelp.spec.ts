// Asking family for help (Story 7.4, FR-27, FR-45, UX-DR44), in all three browsers against
// the compose stack: sign up, pick a goal and a look, save the whole gift and close its
// result, then store v1's E-004 «Skjermen sprakk» as the month's event with
// `prepareEvent` (month 1 is never drawn) and reload. «Spør mamma om hjelp» is the third
// option. The answer is drawn (AD-6), so the spec follows whichever comes:
//
// - money (a loan or a gift): it is the month's choice, and the result shows mum's line;
//   a loan shows «Lån fra mamma» on /penger with «Betal ned lånet»;
// - advice or a no: the event stays open, mum's answer is the option's description, and
//   asking again keeps it; the free «Leve med sprekkene» then closes the event.
//
// The event gate is checked at the four widths with axe, for horizontal scroll and for the
// one live region.
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  prepareEvent,
  watchRequests,
  WIDTHS,
} from "./helpers";

const ASK = /Spør mamma om hjelp/;

type Shown = {
  pending: string;
  event: { event_id: string } | null;
  credit: {
    family: {
      loan: { name: string } | null;
      answers: { option: number; text: string }[];
      results: { result_id: string; outcomes: { text: string }[] }[];
    } | null;
  } | null;
};

function uniqueEmail(): string {
  return `e2e.familie.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

/** Signs up, picks a goal and a look, saves the whole gift and closes its result. */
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
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Hjem/ })).toBeFocused();
  return email;
}

async function current(page: Page): Promise<Shown> {
  const answer = await page.request.get("/api/game");
  expect(answer.status()).toBe(200);
  return ((await answer.json()) as { state: Shown }).state;
}

test("asking mum in an event: money is the month's choice, a no keeps the event open", async ({
  page,
  baseURL,
  browserName,
}) => {
  test.slow(browserName !== "chromium");
  const requests = watchRequests(page, baseURL!);
  const email = await throughTheGift(page);
  prepareEvent(email, "E-004");
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: "Hva gjør du?" })).toBeFocused();
  const ask = page.getByRole("button", { name: ASK });
  await expect(ask).toBeVisible();
  await expect(ask).not.toHaveAttribute("aria-disabled");
  await checkEveryWidth(page);

  await page.setViewportSize({ width: 390, height: 800 });
  await ask.click();
  // Either the result (money) or the event with mum's answer under the option.
  const result = page.getByRole("heading", { level: 1, name: "Du spurte mamma om hjelp." });
  const stillOpen = page.getByRole("heading", { level: 1, name: "Hva gjør du?" });
  await expect(result.or(stillOpen)).toBeVisible();
  let shown = await current(page);

  if (shown.pending === "event") {
    const answer = shown.credit?.family?.answers[0];
    expect(answer, "mum's answer is in the view").toBeTruthy();
    await expect(page.getByRole("button", { name: ASK })).toHaveAccessibleDescription(answer!.text);
    // Asking again keeps the same answer and moves nothing.
    await page.getByRole("button", { name: ASK }).click();
    await expect(stillOpen).toBeVisible();
    shown = await current(page);
    expect(shown.credit?.family?.answers).toEqual([answer]);
    // The free option closes the event.
    await page.getByRole("button", { name: /Leve med sprekkene/ }).click();
    await expect(
      page.getByRole("heading", { level: 1, name: "Du lever med sprekkene." }),
    ).toBeFocused();
  } else {
    await expect(result).toBeFocused();
    const line = shown.credit?.family?.results[0]?.outcomes[0]?.text;
    expect(line, "mum's line for the money").toBeTruthy();
    await expect(page.getByText(line!)).toBeVisible();
    if (shown.credit?.family?.loan) {
      await page.goto("/penger");
      await expect(page.getByRole("heading", { level: 2, name: "Lån fra familien" })).toBeVisible();
      await expect(page.getByText(shown.credit.family.loan.name)).toBeVisible();
      await expect(page.getByRole("heading", { level: 3, name: "Betal ned lånet" })).toBeVisible();
    }
  }
  expect(requests.offOrigin).toEqual([]);
});
