// The credit card (Story 7.1, FR-19, FR-26, UX-DR24, NFR-6), in all three browsers against
// the compose stack. The stack has no seeded users, so the spec plays the seed user
// «nesten-18»'s path through the API: sign up as «Emil», the goal, the first look and gift
// option, the part-time job when it is offered, each drawn event's first option the engine
// doesn't lock, and «continue» to month 37, January at 18 with a steady wage. On /penger
// the card offer sits right after «Kontoene dine» with the engine's cost of a full limit
// paid only at the minimum; «Ta kortet» takes it with the whole bill, and the card panel
// shows the card row, «Slik betaler du kortregningen» with the choice in use, and «Betal
// ekstra» locked with nothing owed. Checked at the four widths with axe, for horizontal
// scroll and for the one live region.
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

const NBSP = " ";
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
};

function uniqueEmail(): string {
  return `e2e.card.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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

async function playToEighteen(page: Page): Promise<void> {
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
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

test("at 18 with a steady wage the bank offers the card, and «Ta kortet» takes it", async ({
  page,
  baseURL,
}) => {
  // 37 months through the API and four widths with axe twice: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await playToEighteen(page);

  await page.goto("/penger");
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  const offer = page.getByRole("region", { name: "Kredittkort" });
  // Right after the accounts (UX-DR24).
  const accounts = page.getByRole("region", { name: "Kontoene dine" });
  await expect(accounts.locator("xpath=following-sibling::*[1]")).toHaveAttribute(
    "aria-labelledby",
    "bank-card",
  );
  await expect(offer).toContainText(`10${NBSP}000${NBSP}kr`);
  await expect(offer).toContainText(`22,6${NBSP}%`);
  // The cost of a full limit paid only at the minimum (worked example 12, NFR-4).
  await expect(offer).toContainText(
    `51 måneder, 15${NBSP}508${NBSP}kr i alt, 5${NBSP}508${NBSP}kr i renter`,
  );
  await expect(offer.getByRole("radio", { name: /Hele regningen/ })).toBeChecked();
  await checkEveryWidth(page);

  await offer.getByRole("button", { name: "Ta kortet" }).click();
  const panel = page.getByRole("region", { name: "Kredittkort" });
  await expect(panel.getByRole("heading", { level: 3, name: "Betal ekstra" })).toBeVisible();
  await expect(panel).toContainText(`Grense 10${NBSP}000${NBSP}kr`);
  const full = panel.getByRole("radio", { name: /Hele regningen/ });
  await expect(full).toBeChecked();
  await expect(full).toHaveAccessibleName(/Dette bruker du nå/);
  await expect(panel.getByText("Du skylder ingenting på kortet.")).toBeVisible();
  await expect(panel.getByRole("button", { name: "Ta kortet" })).toHaveCount(0);
  await checkEveryWidth(page);

  // A reload keeps the card (the state is the server's).
  await page.reload();
  await expect(page.getByRole("region", { name: "Kredittkort" })).toContainText(
    `Grense 10${NBSP}000${NBSP}kr`,
  );
  expect(requests.offOrigin).toEqual([]);
});
