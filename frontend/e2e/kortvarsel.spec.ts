// The card warning (Story 7.6, FR-31, FR-46a, UX-DR27; #413), in all three browsers against
// the compose stack. Each test signs up and gets a copy of the seeded life `ci-kort` (January
// at 18, the part-time job's steady wage, 18 181 kr on the current account and the savings in
// the BSU; `copySeededLife`, #339), played on the frozen test content, so no v1 change can
// move it. Through the API it takes the card, turns «Bruk kortet» on and sets high spending
// from February, then continues: February's bill isn't paid in full, so interest starts and
// the card warning is February's event (whether or not a regular event would have come).
//
// - «Minstebeløpet» (the reason `chose`): the heading takes focus, the facts card shows every
//   row of the view, the (i) on «minstebeløpet» opens its sheet, and «Ikke gjør noe nå» answers
//   it, after which the hub's heading takes focus.
// - «Minstebeløpet» again: «Betal hele regningen fremover» answers it, and the bank's payment
//   choice is then «Hele regningen» (from the next bill).
// - «Hele regningen» with the current account put in this year's BSU (the reason
//   `couldnt`): the accounts pay part of the bill, the view's heading says so, and the warning
//   offers no «Betal hele regningen fremover». «Skru av kortet» answers it, and the bank's
//   «Bruk kortet» is off.
//
// Every game text and figure asserted is read from the API's view (the heading, the facts
// card's rows, the options and their sub lines); only the client's chrome («Skjønner», the
// bank's labels) is written here. Each warning is checked at the four widths with axe, for
// horizontal scroll and for the one live region.
import { expect, test, type Page } from "@playwright/test";
import {
  copySeededLife,
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

// The view's fields the tests read, loosely typed: the API's own types are the app's.
type WarningOption = "pay_full" | "use_off" | "nothing" | "ask_family";
type Warning = {
  reason: "couldnt" | "chose";
  heading: string;
  rows: { key: string; label: string; value: string; info: boolean }[];
  info: { label: string; title: string; text: string };
  options: { option: WarningOption; text: string; sub: string | null }[];
};
type Shown = {
  pending: string;
  playthrough_id: string | null;
  hub: { heading: string } | null;
  plan_version: number;
  calendar: { month: number } | null;
  bank: { accounts: { key: string; amount: number }[] };
  credit: {
    card: {
      use: { on: boolean };
      choices: { mode: string; title: string; current: boolean }[];
      warning: Warning | null;
    } | null;
  } | null;
};

/** January at 18 (`ci-kort`), and the February the card warning comes in. */
const CARD_MONTH = 37;

function uniqueEmail(): string {
  return `e2e.kortvarsel.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function current(page: Page): Promise<Shown> {
  const answer = await page.request.get("/api/game");
  expect(answer.status()).toBe(200);
  return ((await answer.json()) as { state: Shown }).state;
}

async function act(page: Page, shown: Shown, action: Record<string, unknown>): Promise<Shown> {
  const answer = await page.request.post("/api/game/actions", {
    data: {
      request_id: crypto.randomUUID(),
      playthrough_id: shown.playthrough_id,
      month: shown.calendar!.month,
      action,
    },
  });
  expect(answer.status(), JSON.stringify(action)).toBe(200);
  return ((await answer.json()) as { state: Shown }).state;
}

function account(shown: Shown, key: string): number {
  return shown.bank.accounts.find((a) => a.key === key)?.amount ?? 0;
}

/** Signs up with a copy of `ci-kort`, takes the card with `payment`, turns «Bruk kortet»
 *  on and sets high spending; with `emptyAccounts` the current account then goes into
 *  this year's BSU (`ci-kort` has no savings left), so February's bill finds too little.
 *  Continues to February and returns the warning, with /hjem open on it. */
async function toTheWarning(
  page: Page,
  payment: "minimum" | "full",
  emptyAccounts = false,
): Promise<Warning> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  copySeededLife(email, "ci-kort");
  let shown = await current(page);
  expect(shown.calendar?.month).toBe(CARD_MONTH);
  shown = await act(page, shown, { type: "take_card", payment: { mode: payment } });
  shown = await act(page, shown, { type: "set_card_use", on: true });
  // High spending, so February's bill is well above the 300 kr minimum floor.
  shown = await act(page, shown, { type: "set_spending_level", level: "high" });
  if (emptyAccounts) {
    expect(account(shown, "savings")).toBe(0);
    shown = await act(page, shown, { type: "bsu_deposit", amount: account(shown, "current") });
    expect(account(shown, "current")).toBe(0);
  }
  shown = await act(page, shown, { type: "continue", plan_version: shown.plan_version });
  expect(shown.calendar?.month).toBe(CARD_MONTH + 1);
  expect(shown.pending).toBe("event");
  const warning = shown.credit?.card?.warning;
  expect(warning, "February's bill wasn't paid in full").toBeTruthy();

  await page.goto("/hjem");
  const heading = page.getByRole("heading", { level: 1, name: warning!.heading });
  await expect(heading).toBeFocused();
  await expect(page).toHaveTitle(`${warning!.heading} · LifeMode`);
  return warning!;
}

/** The facts card shows the view's rows in order, and each option is a button with its
 *  sub line as its description. */
async function expectTheWarning(page: Page, warning: Warning) {
  // This month's interest is one of the facts (FR-31).
  expect(warning.rows.map((row) => row.key)).toContain("interest");
  const facts = page.getByLabel(warning.rows[0].label, { exact: true });
  await expect(facts.locator("dt")).toHaveCount(warning.rows.length);
  for (const [index, row] of warning.rows.entries()) {
    await expect(facts.locator("dt").nth(index)).toHaveText(row.label);
    await expect(facts.locator("dd").nth(index)).toHaveText(row.value);
  }
  for (const option of warning.options) {
    const button = page.getByRole("button", { name: option.text, exact: true });
    await expect(button).toBeVisible();
    if (option.sub) await expect(button).toHaveAccessibleDescription(option.sub);
  }
}

function optionText(warning: Warning, option: WarningOption): string {
  const found = warning.options.find((o) => o.option === option);
  expect(found, `the warning offers ${option}`).toBeTruthy();
  return found!.text;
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

/** Answers the warning with the option and waits for the hub, named as the view names it. */
async function answer(page: Page, warning: Warning, option: WarningOption): Promise<Shown> {
  await page.getByRole("button", { name: optionText(warning, option), exact: true }).click();
  await expect.poll(async () => (await current(page)).pending).toBe("none");
  const shown = await current(page);
  expect(shown.credit?.card?.warning).toBeNull();
  await expect(page.getByRole("heading", { level: 1, name: shown.hub!.heading })).toBeFocused();
  return shown;
}

test("the card warning is February's event and «Ikke gjør noe nå» answers it", async ({
  page,
  baseURL,
}) => {
  // Four widths with axe: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  const warning = await toTheWarning(page, "minimum");
  expect(warning.reason).toBe("chose");
  expect(warning.options.map((o) => o.option)).toEqual([
    "pay_full",
    "use_off",
    "ask_family",
    "nothing",
  ]);
  await expectTheWarning(page, warning);
  await checkEveryWidth(page);

  // The (i) on «minstebeløpet», in its own row, opens its sheet, and «Skjønner» closes it.
  const infoRow = warning.rows.findIndex((row) => row.info);
  expect(infoRow, "a row has the (i)").toBeGreaterThanOrEqual(0);
  const facts = page.getByLabel(warning.rows[0].label, { exact: true });
  await facts.locator("dt").nth(infoRow).getByRole("button", { name: warning.info.label }).click();
  const sheet = page.getByRole("dialog", { name: warning.info.title });
  await expect(sheet).toBeVisible();
  await expect(sheet).toContainText(warning.info.text);
  await sheet.getByRole("button", { name: "Skjønner" }).click();
  await expect(sheet).toBeHidden();

  // «Ikke gjør noe nå» is always offered; the hub follows, and the card is as it was.
  const shown = await answer(page, warning, "nothing");
  expect(shown.credit?.card?.use.on).toBe(true);
  expect(shown.credit?.card?.choices.find((c) => c.current)?.mode).toBe("minimum");
  expect(requests.offOrigin).toEqual([]);
});

test("«Betal hele regningen fremover» makes the whole bill the payment choice", async ({
  page,
  baseURL,
}) => {
  test.slow();
  const requests = watchRequests(page, baseURL!);
  const warning = await toTheWarning(page, "minimum");
  expect(warning.reason).toBe("chose");
  await expectTheWarning(page, warning);

  const shown = await answer(page, warning, "pay_full");
  const full = shown.credit?.card?.choices.find((c) => c.current);
  expect(full?.mode).toBe("full");
  expect(shown.credit?.card?.use.on).toBe(true);

  // The bank shows it: «Hele regningen» is the choice in use.
  await page.goto("/penger");
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  const panel = page.getByRole("region", { name: "Kredittkort" });
  const choice = panel.getByRole("radio", { name: full!.title });
  await expect(choice).toBeChecked();
  await expect(choice).toHaveAccessibleName(/Dette bruker du nå/);
  expect(requests.offOrigin).toEqual([]);
});

test("a bill the accounts couldn't pay, answered with «Skru av kortet»", async ({
  page,
  baseURL,
}) => {
  // Four widths with axe: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  const warning = await toTheWarning(page, "full", true);
  expect(warning.reason).toBe("couldnt");
  // Paying the whole bill from now on is already the choice: it isn't offered.
  expect(warning.options.map((o) => o.option)).toEqual(["use_off", "ask_family", "nothing"]);
  await expectTheWarning(page, warning);
  await checkEveryWidth(page);

  const shown = await answer(page, warning, "use_off");
  expect(shown.credit?.card?.use.on).toBe(false);
  expect(shown.credit?.card?.choices.find((c) => c.current)?.mode).toBe("full");

  // The bank shows it: «Bruk kortet» is off.
  await page.goto("/penger");
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  const toggle = page
    .getByRole("region", { name: "Kredittkort" })
    .getByRole("switch", { name: /Bruk kortet/ });
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  expect(requests.offOrigin).toEqual([]);
});
