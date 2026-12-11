// The card warning (Story 7.6, FR-31, FR-46a, UX-DR27), in all three browsers against the
// compose stack. The stack has no seeded users, so the spec plays the seed user
// «nesten-18»'s path through the API to month 37 (January at 18 with a steady wage), as
// `kortbruk.spec.ts` does, takes the card with «det minste» and turns «Bruk kortet» on, all
// through the API, with high spending from February. Continuing puts February's spending on
// the card, and February's bill pays only the minimum: interest starts, so the card warning
// is February's event (whether or not a regular event would have come). On /hjem its
// heading takes focus; the facts card shows the interest, the (i) on «det minste» opens its
// sheet, and «Ikke gjør noe nå» answers it, after which the hub's heading takes focus.
// Checked at the four widths with axe, for horizontal scroll and for the one live region.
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
  event: { event_id: string; options: { option: number; locked: boolean }[] };
  job: {
    current: unknown;
    offers: { option: string; locked_reason: string | null }[];
  } | null;
  credit: {
    card: {
      rows: { value: string }[];
      warning: { reason: string; heading: string; options: { option: string }[] } | null;
    } | null;
  } | null;
};

function uniqueEmail(): string {
  return `e2e.kortvarsel.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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

/** The next action on «nesten-18»'s path, or null in month 37 with nothing pending. */
function next(shown: Shown): Record<string, unknown> | null {
  if (shown.status === "none") {
    return { type: "start", life_goal: "save_big", library_version: shown.start.library_version };
  }
  if (shown.pending === "setup_avatar") {
    return { type: "avatar_choice", look: shown.avatar.looks[0].id };
  }
  if (shown.pending === "setup_gift") {
    return { type: "gift_choice", option: shown.gift.options[0].option };
  }
  if (shown.pending === "event") {
    const free = shown.event.options.find((option) => !option.locked);
    expect(free, `every option of ${shown.event.event_id} is locked`).toBeDefined();
    return { type: "event_choice", option: free!.option };
  }
  if (shown.calendar!.month >= CARD_MONTH) return null;
  const job = shown.job;
  const offered = job?.offers.some(
    (offer) => offer.option === "part_time_job" && offer.locked_reason === null,
  );
  if (job && job.current === null && offered) {
    return { type: "take_job", option: "part_time_job" };
  }
  return { type: "continue", plan_version: shown.plan_version };
}

async function playToEighteen(page: Page): Promise<Shown> {
  const signUp = await page.request.post("/api/account", {
    data: {
      email: uniqueEmail(),
      password: "riktig hest batteri",
      nickname: "Emil",
      stay_logged_in: false,
    },
  });
  expect(signUp.status()).toBe(204);
  let shown = await current(page.request);
  for (let step = 0; step < 200; step += 1) {
    const action = next(shown);
    if (action === null) break;
    shown = await act(page.request, shown, action);
  }
  expect(shown.calendar?.month).toBe(CARD_MONTH);
  return shown;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

test("the card warning is February's event and «Ikke gjør noe nå» answers it", async ({
  page,
  baseURL,
}) => {
  // 38 months through the API and four widths with axe: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  let shown = await playToEighteen(page);
  shown = await act(page.request, shown, { type: "take_card", payment: { mode: "minimum" } });
  shown = await act(page.request, shown, { type: "set_card_use", on: true });
  // High spending from February, so its bill is well above the 300 kr minimum floor.
  shown = await act(page.request, shown, { type: "set_spending_level", level: "high" });
  shown = await act(page.request, shown, { type: "continue", plan_version: shown.plan_version });
  expect(shown.calendar?.month).toBe(CARD_MONTH + 1);
  expect(shown.pending).toBe("event");
  const warning = shown.credit?.card?.warning;
  expect(warning, "February's bill wasn't paid in full").toBeTruthy();

  await page.goto("/hjem");
  const heading = page.getByRole("heading", { level: 1, name: warning!.heading });
  await expect(heading).toBeFocused();
  await expect(page).toHaveTitle(`${warning!.heading} · LifeMode`);
  const facts = page.getByLabel("Kortregningen");
  await expect(facts.getByText("Rente denne måneden")).toBeVisible();
  await checkEveryWidth(page);

  // The (i) on «det minste» opens its sheet, and «Skjønner» closes it.
  await page.setViewportSize({ width: 390, height: 800 });
  await page.getByRole("button", { name: "Hva er det minste?" }).click();
  const sheet = page.getByRole("dialog", { name: "Det minste" });
  await expect(sheet).toBeVisible();
  await sheet.getByRole("button", { name: "Skjønner" }).click();
  await expect(sheet).toBeHidden();

  // «Ikke gjør noe nå» is always offered; the hub follows.
  await page.getByRole("button", { name: /Ikke gjør noe nå/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Hjem, februar/ })).toBeFocused();
  shown = await current(page.request);
  expect(shown.pending).toBe("none");
  expect(shown.credit?.card?.warning).toBeNull();
  expect(requests.offOrigin).toEqual([]);
});
