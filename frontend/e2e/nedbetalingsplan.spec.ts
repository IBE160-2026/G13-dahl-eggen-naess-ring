// The payment plan (Story 7.8, FR-32b, FR-45, rule 15, UX-DR24, UX-DR27), in all three
// browsers against the compose stack. The stack has no seeded users, so the spec plays a
// path into a crisis month with card debt through the API: the first look, the last gift
// option (the pengegave spent), the part-time job, each event's first unlocked option and
// «Ikke gjør noe nå» on a card warning, to month 37 (January at 18 with a steady wage).
// There it takes the card with «minstebeløpet», turns «Bruk kortet» on, sets high spending,
// quits the job and puts what the current account and savings hold into the BSU (as far
// as the year's cap reaches), so purchases go on the card and its bill can't be paid. It
// continues (ignoring a crisis with no card debt) until a crisis step offers «Del opp hele
// kortgjelden». Probed on library v1 with 80 API playthroughs of this path against a local
// stack (2026-12-12): the plan is first offered in months 39-59, and about 1 life in 13 ends
// at month 60 without it. Then the spec plays the path again with a new account, up to
// three lives (#507).
//
// On /hjem the crisis step's option shows its note (the instalment, the months and what is
// left each month); choosing it moves the whole card balance into the plan. On /penger the
// card owes 0 kr, «Bruk kortet» is off and locked with the engine's reason, and the plan
// shows with what is left and its payoff. Checked at the four widths with axe, for
// horizontal scroll and for the one live region.
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

/** January at 18: the card's row opens (FR-18, rule 6). */
const CARD_MONTH = 37;
const PLAN_OPTION = "payment_plan";
// The plan's term (`payment_plan_term`) and the last month: a plan offered late is cut to
// the months left by month 60 (rule 13, `months_by_last`).
const PLAN_TERM = 12;
const LAST_MONTH = 60;
/** The lives the path plays at most before it fails: the draws decide whether one offers the
 *  plan before month 60. */
const LIVES = 3;

// The view's fields the path reads, loosely typed: the API's own types are the app's.
type Shown = {
  status: string;
  pending: string;
  playthrough_id: string | null;
  plan_version: number;
  calendar: { month: number } | null;
  start: { library_version: string };
  avatar: { looks: { id: string }[] };
  gift: { options: { option: number }[] };
  event: { event_id: string; options: { option: number; locked: boolean; action: unknown }[] };
  job: {
    current: unknown;
    offers: { option: string; locked_reason: string | null }[];
  } | null;
  bank: { accounts: { key: string; amount: number }[] } | null;
  credit: {
    card: {
      balance: number;
      use: { on: boolean; locked_reason: string | null };
      warning: unknown;
    } | null;
  } | null;
  crisis: {
    step: { title: string; options: { id: string; label: string; note: string | null }[] } | null;
  } | null;
  payment_plan: { name: string; left: number; left_text: string } | null;
};

function uniqueEmail(): string {
  return `e2e.plan.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function current(request: APIRequestContext): Promise<Shown> {
  const answer = await request.get("/api/game");
  expect(answer.status()).toBe(200);
  return ((await answer.json()) as { state: Shown }).state;
}

async function act(
  request: APIRequestContext,
  shown: Shown,
  action: Record<string, unknown>,
): Promise<Shown> {
  const answer = await request.post("/api/game/actions", {
    data: {
      request_id: crypto.randomUUID(),
      playthrough_id: shown.playthrough_id,
      month: action.type === "start" ? 1 : shown.calendar!.month,
      action,
    },
  });
  expect(answer.status(), JSON.stringify(action)).toBe(200);
  return ((await answer.json()) as { state: Shown }).state;
}

function account(shown: Shown, key: string): number {
  return shown.bank?.accounts.find((row) => row.key === key)?.amount ?? 0;
}

function planOffered(shown: Shown): boolean {
  return shown.crisis?.step?.options.some((option) => option.id === PLAN_OPTION) ?? false;
}

/** The next action on the path, or null at a crisis step that offers the plan. */
function next(shown: Shown): Record<string, unknown> | null {
  if (shown.status === "none") {
    return { type: "start", life_goal: "save_big", library_version: shown.start.library_version };
  }
  if (shown.pending === "setup_avatar") {
    return { type: "avatar_choice", look: shown.avatar.looks[0].id };
  }
  if (shown.pending === "setup_gift") {
    return { type: "gift_choice", option: shown.gift.options.at(-1)!.option };
  }
  if (shown.pending === "crisis_step") {
    return planOffered(shown) ? null : { type: "crisis_choice", option: "ignore" };
  }
  if (shown.pending === "event") {
    if (shown.credit?.card?.warning) return { type: "answer_card_warning", option: "nothing" };
    const free = shown.event.options.find((option) => !option.locked && !option.action);
    expect(free, `every option of ${shown.event.event_id} is locked`).toBeDefined();
    return { type: "event_choice", option: free!.option };
  }
  const job = shown.job;
  const offered = job?.offers.some(
    (offer) => offer.option === "part_time_job" && offer.locked_reason === null,
  );
  if (shown.calendar!.month < CARD_MONTH && job && job.current === null && offered) {
    return { type: "take_job", option: "part_time_job" };
  }
  return { type: "continue", plan_version: shown.plan_version };
}

/** At 18: the card on «minstebeløpet» and in use, high spending, no job, and the money in
 *  the BSU, so the card's bill can't be paid. */
async function intoCardDebt(request: APIRequestContext, shown: Shown): Promise<Shown> {
  shown = await act(request, shown, { type: "take_card", payment: { mode: "minimum" } });
  shown = await act(request, shown, { type: "set_card_use", on: true });
  shown = await act(request, shown, { type: "set_spending_level", level: "high" });
  // The path takes the part-time job only when it is offered: with none held, quitting is
  // refused `no_job`.
  if (shown.job?.current) shown = await act(request, shown, { type: "quit_job" });
  const savings = account(shown, "savings");
  if (savings > 0)
    shown = await act(request, shown, { type: "transfer", source: "savings", amount: savings });
  const money = account(shown, "current");
  // A deposit above the year's cap is cut to it, not refused (rule 9).
  if (money > 0) shown = await act(request, shown, { type: "bsu_deposit", amount: money });
  return shown;
}

/** Plays one life on the path until a crisis step offers the plan, or the life is no longer
 *  active (it ended at month 60 without one). */
async function playALife(request: APIRequestContext): Promise<Shown> {
  let shown = await current(request);
  let indebted = false;
  for (let step = 0; step < 400; step += 1) {
    if (shown.status !== "none" && shown.status !== "active") break;
    if (!indebted && shown.pending === "none" && (shown.calendar?.month ?? 0) >= CARD_MONTH) {
      shown = await intoCardDebt(request, shown);
      indebted = true;
      continue;
    }
    const action = next(shown);
    if (action === null) break;
    shown = await act(request, shown, action);
  }
  return shown;
}

async function playToThePlan(page: Page): Promise<Shown> {
  let shown: Shown | undefined;
  let lives = 0;
  for (let life = 1; life <= LIVES; life += 1) {
    lives = life;
    // A new account for each life: the ended one stays the old account's.
    if (life > 1) await page.context().clearCookies();
    const signUp = await page.request.post("/api/account", {
      data: {
        email: uniqueEmail(),
        password: "riktig hest batteri",
        nickname: "Jonas",
        stay_logged_in: false,
      },
    });
    expect(signUp.status()).toBe(204);
    shown = await playALife(page.request);
    // Only a life that ran to month 60 without the offer is played again: a life that ends
    // earlier fails on the assertions below.
    const ended = shown.status !== "none" && shown.status !== "active";
    if (!ended || shown.calendar?.month !== LAST_MONTH) break;
  }
  expect(
    shown!.pending,
    `${lives} lives played; the last stopped in month ${shown!.calendar?.month} with status ${shown!.status}`,
  ).toBe("crisis_step");
  expect(planOffered(shown!), "no crisis step offered the payment plan").toBe(true);
  expect(shown!.credit?.card?.balance ?? 0).toBeGreaterThan(0);
  return shown!;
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

test("a crisis month's payment plan: the option, the blocked card and the plan in the bank", async ({
  page,
  baseURL,
}) => {
  // Several years through the API and two pages at four widths with axe: the slow budget.
  test.slow();
  // Up to LIVES lives on the path: the extra time is for the extra lives, not a wait for the app.
  test.setTimeout(test.info().timeout * LIVES);
  const requests = watchRequests(page, baseURL!);
  const before = await playToThePlan(page);
  const owed = before.credit!.card!.balance;
  const option = before.crisis!.step!.options.find((o) => o.id === PLAN_OPTION)!;

  // The crisis step on /hjem: the option with its note (the instalment, the months and
  // what is left each month).
  await page.goto("/hjem");
  const heading = page.getByRole("heading", { level: 1, name: before.crisis!.step!.title });
  await expect(heading).toBeVisible();
  const months = Math.min(PLAN_TERM, LAST_MONTH - (before.calendar?.month ?? 0));
  // The engine's words: «1 måned» when the plan is offered in month 59 (`months_text`).
  const term = `i måneden i ${months === 1 ? "1 måned" : `${months} måneder`}`;
  expect(option.note).toContain(term);
  await expect(page.getByText(term).first()).toBeVisible();
  await checkEveryWidth(page);

  // Choosing it moves the whole card balance into the plan.
  const chosen = page.waitForResponse(
    (r) => r.url().endsWith("/api/game/actions") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: new RegExp(option.label) }).click();
  expect((await chosen).ok()).toBe(true);
  const after = await current(page.request);
  expect(after.credit?.card?.balance).toBe(0);
  expect(after.credit?.card?.use.on).toBe(false);
  expect(after.payment_plan?.left).toBe(owed);

  // /penger: the card's switch is off and locked, and the plan shows.
  await page.goto("/penger");
  const reason = after.credit!.card!.use.locked_reason!;
  expect(reason).toBeTruthy();
  const switchRow = page.getByRole("switch", { name: /Bruk kortet/ });
  await expect(switchRow).toHaveAttribute("aria-checked", "false");
  await expect(switchRow).toHaveAttribute("aria-disabled", "true");
  await expect(page.getByText(reason, { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "Kortgjelda delt opp" })).toBeVisible();
  await expect(page.getByText(after.payment_plan!.left_text).first()).toBeVisible();
  // The payoff's heading; its field or, with no money left, its locked «Betal» follows.
  await expect(page.getByRole("heading", { level: 3, name: "Betal ned planen" })).toBeVisible();
  await checkEveryWidth(page);
  expect(requests.offOrigin).toEqual([]);
});
