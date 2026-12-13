// Asking family for help (Story 7.4, FR-27, FR-45, UX-DR44), in all three browsers against
// the compose stack: sign up, get a copy of the seeded life `ci-stille` (February, on the
// hub, 9 523 kr in savings; `copySeededLife`, #339), then store test-v1's E-900 «Skjermen
// sprakk igjen» as the month's event with `prepareEvent` and open /hjem. E-900 is a test-only
// copy of v1's E-004 that the draw never picks (it requires `e2e_only`, #463), so no v1
// content change can break the test. «Spør mamma om hjelp» is the third option. Mum's
// answer is a draw (AD-6), so each test stores it first (`prepareFamilyAnswer`, as the
// backend's tests pre-fill the draw store), and both paths run every time:
//
// - a no: the event stays open, mum's answer is the option's description, asking again keeps
//   it, and the free «Leve med sprekkene» then closes the event;
// - a loan of all of it (#418): the money lands at once and the event stays open with mum's
//   answer under the option; «Reparere skjermen nå» is then the month's choice, whose result
//   shows mum's line; /penger shows «Lån fra familien» and «Betal ned lånet» pays 500 kr.
//
// The event gate is checked at the four widths with axe, for horizontal scroll and for the
// one live region.
import { execFileSync } from "node:child_process";
import { expect, test, type Page } from "@playwright/test";
import {
  copySeededLife,
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  prepareEvent,
  watchRequests,
  WIDTHS,
} from "./helpers";

const ASK = /Spør mamma om hjelp/;
/** test-v1's ordinary event with family help (#463). */
const EVENT = "E-900";
const NBSP = "\u00a0";
/** Draw outcomes with test-v1's odds (lend all 25, lend part 15, gift 10, advice 25, no 25). */
const LEND_ALL = 0;
const NO = 90;

/** Stores mum's answer for `EVENT` in the open month of the playthrough of the user with
 *  `email`: the draw store's `<month>:family_help:E-900` (AD-6), read back by the engine
 *  instead of a new draw; «UPDATE 1» only when the draw store is there to write into
 *  (`jsonb_set` would otherwise leave the state as it was). psql in the compose stack's
 *  `db` container, as `prepareEvent`; the values go in as psql variables, never spliced
 *  into the SQL. */
function prepareFamilyAnswer(email: string, roll: number): void {
  const sql = `UPDATE playthroughs p SET state = jsonb_set(p.state,
      ARRAY['draws', 'values',
        (p.state->'core'->>'current_month') || ':family_help:' || :'event_id'],
      to_jsonb(:'roll'::int))
    FROM users u WHERE u.id = p.user_id AND u.email = :'email' AND p.status = 'active'
      AND p.state #> '{draws,values}' IS NOT NULL;`;
  const args = ["compose", "exec", "-T", "db", "psql", "-U", "lifemode", "-d", "lifemode"];
  args.push("-v", "ON_ERROR_STOP=1", "-v", `email=${email}`, "-v", `roll=${roll}`);
  args.push("-v", `event_id=${EVENT}`);
  const out = execFileSync("docker", args, { encoding: "utf8", input: sql }).trim();
  expect(out).toBe("UPDATE 1");
}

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

/** Signs up and gets a copy of `ci-stille`'s life: February, on the hub. */
async function onTheHub(page: Page): Promise<string> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  copySeededLife(email, "ci-stille");
  return email;
}

async function current(page: Page): Promise<Shown> {
  const answer = await page.request.get("/api/game");
  expect(answer.status()).toBe(200);
  return ((await answer.json()) as { state: Shown }).state;
}

/** On `ci-stille`'s hub, E-900 stored with mum's answer `roll`, on the event gate. */
async function toTheEvent(page: Page, roll: number): Promise<void> {
  const email = await onTheHub(page);
  prepareEvent(email, EVENT);
  prepareFamilyAnswer(email, roll);
  await page.goto("/hjem");
  await expect(page.getByRole("heading", { level: 1, name: "Hva gjør du?" })).toBeFocused();
  expect((await current(page)).event?.event_id).toBe(EVENT);
}

test("a no from mum keeps the event open with her answer under the option", async ({
  page,
  baseURL,
  browserName,
}) => {
  test.slow(browserName !== "chromium");
  const requests = watchRequests(page, baseURL!);
  await toTheEvent(page, NO);
  const ask = page.getByRole("button", { name: ASK });
  await expect(ask).not.toHaveAttribute("aria-disabled");
  await checkEveryWidth(page);

  await page.setViewportSize({ width: 390, height: 800 });
  await ask.click();
  const stillOpen = page.getByRole("heading", { level: 1, name: "Hva gjør du?" });
  let shown = await current(page);
  expect(shown.pending).toBe("event");
  const answer = shown.credit?.family?.answers[0];
  expect(answer, "mum's answer is in the view").toBeTruthy();
  await expect(page.getByRole("button", { name: ASK })).toHaveAccessibleDescription(answer!.text);
  await checkEveryWidth(page);
  // Asking again keeps the same answer and moves nothing.
  await page.setViewportSize({ width: 390, height: 800 });
  await page.getByRole("button", { name: ASK }).click();
  await expect(stillOpen).toBeVisible();
  shown = await current(page);
  expect(shown.credit?.family?.answers).toEqual([answer]);
  // The free option closes the event.
  await page.getByRole("button", { name: /Leve med sprekkene/ }).click();
  await expect(
    page.getByRole("heading", { level: 1, name: "Du lever med sprekkene." }),
  ).toBeFocused();
  expect(requests.offOrigin).toEqual([]);
});

test("a loan from mum keeps the event open, pays for the repair, and the bank pays some back", async ({
  page,
  baseURL,
  browserName,
}) => {
  test.slow(browserName !== "chromium");
  const requests = watchRequests(page, baseURL!);
  await toTheEvent(page, LEND_ALL);
  // The action answers before the state is read (no race with the API).
  const asked = page.waitForResponse(
    (r) => r.url().endsWith("/api/game/actions") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: ASK }).click();
  expect((await asked).ok()).toBe(true);
  // #418: asking is never the month's choice; mum's answer is under the option.
  let shown = await current(page);
  expect(shown.pending).toBe("event");
  const answer = shown.credit?.family?.answers[0];
  expect(answer, "mum's answer is in the view").toBeTruthy();
  await expect(page.getByRole("button", { name: ASK })).toHaveAccessibleDescription(answer!.text);
  // The repair is the month's choice, and its result names mum's money.
  await page.getByRole("button", { name: /Reparere skjermen nå/ }).click();
  const result = page.getByRole("heading", { level: 1, name: "Du reparerte skjermen." });
  await expect(result).toBeFocused();
  shown = await current(page);
  const line = shown.credit?.family?.results[0]?.outcomes[0]?.text;
  expect(line, "mum's line for the money").toBeTruthy();
  await expect(page.getByText(line!)).toBeVisible();
  expect(shown.credit?.family?.loan).toBeTruthy();

  await page.goto("/penger");
  await expect(page.getByRole("heading", { level: 2, name: "Lån fra familien" })).toBeVisible();
  await expect(page.getByText(shown.credit!.family!.loan!.name)).toBeVisible();
  // The loan card's own amount: the bank also lists the repair's −2 500 kr (#418).
  const card = page.getByRole("region", { name: "Lån fra familien" });
  await expect(card.getByText(`\u22122${NBSP}500${NBSP}kr`)).toBeVisible();
  await expect(page.getByRole("heading", { level: 3, name: "Betal ned lånet" })).toBeVisible();
  await page.getByLabel("Beløp å betale").fill("500");
  await page.getByRole("button", { name: "Betal", exact: true }).click();
  await expect(card.getByText(`\u22122${NBSP}000${NBSP}kr`)).toBeVisible();
  expect(requests.offOrigin).toEqual([]);
});
