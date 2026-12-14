// Card use (Story 7.2, FR-26, FR-45, rule 16, UX-DR24), in all three browsers against the
// compose stack. The stack has no seeded users, so the spec plays the seed user
// «nesten-18»'s path through the API to month 37 (January at 18 with a steady wage), as
// `kredittkort.spec.ts` does, and takes the card with «minstebeløpet» through the API. On
// /penger «Bruk kortet» is a switch that starts off; pressing it turns card use on, keeps
// focus on it and survives a reload. After one more month the month's spending has gone on
// the card (rule 16), so the card owes something and «Betal ekstra» is open. Checked at
// the four widths with axe, for horizontal scroll and for the one live region.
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
  credit: { card: { rows: { value: string }[] } | null } | null;
};

function uniqueEmail(): string {
  return `e2e.kortbruk.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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

test("«Bruk kortet» puts the month's spending on the card", async ({ page, baseURL }) => {
  // 38 months through the API and four widths with axe: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  let shown = await playToEighteen(page);
  shown = await act(page.request, shown, { type: "take_card", payment: { mode: "minimum" } });

  await page.goto("/penger");
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  const panel = page.getByRole("region", { name: "Kredittkort" });
  const toggle = panel.getByRole("switch", { name: /Bruk kortet/ });
  // Off when the card is taken: purchases are paid from the accounts.
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await expect(toggle).toHaveAccessibleDescription(/fra kontoene dine/);
  await expect(panel.getByText("Du skylder ingenting på kortet.")).toBeVisible();

  // By key, so WebKit, which doesn't focus a clicked button on every system, keeps focus on it.
  await toggle.press("Enter");
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await expect(toggle).toHaveAccessibleDescription(/går på kortet/);
  await expect(toggle).toBeFocused();
  await checkEveryWidth(page);

  // A reload keeps it on (the state is the server's).
  await page.reload();
  await expect(
    page.getByRole("region", { name: "Kredittkort" }).getByRole("switch", { name: /Bruk kortet/ }),
  ).toHaveAttribute("aria-checked", "true");

  // One more month: the spending goes on the card, and the bill pays only the minimum.
  shown = await current(page.request);
  shown = await act(page.request, shown, { type: "continue", plan_version: shown.plan_version });
  // The card's first row is what it owes against the limit: no longer 0 kr.
  expect(shown.credit?.card?.rows[0]?.value).not.toMatch(/^0\skr\sav/);
  await page.reload();
  const after = page.getByRole("region", { name: "Kredittkort" });
  await expect(after.getByRole("heading", { level: 3, name: "Betal ekstra" })).toBeVisible();
  await expect(after.getByText("Du skylder ingenting på kortet.")).toHaveCount(0);
  await expect(after.getByRole("textbox", { name: "Beløp å betale" })).toBeVisible();
  expect(requests.offOrigin).toEqual([]);
});
