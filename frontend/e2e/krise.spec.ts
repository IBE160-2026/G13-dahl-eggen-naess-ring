// The crisis month (Story 7.7, FR-32b, FR-32c, FR-49, UX-DR26, UX-DR27), in all three browsers
// against the compose stack. The stack has no seeded users, so the spec plays the seed user
// «i-gjeld»'s path through the API: the first look, the last gift option (the pengegave
// spent), no job, each event's first unlocked option, and continue until the band says a
// crisis starts next month with nothing pending. On /penger the band reads «Krise i …». On
// /hjem the CTA opens the confirm sheet (#434), and «Fortsett likevel» continues into the
// crisis month: the crisis step's h1 (the event's title) takes focus. «Ikke gjør noe nå»
// ends the crisis, so its end screen's h1 takes focus; its «Fortsett» shows the hub. The step
// and the end screen are checked at the four widths with axe, for horizontal scroll and for
// the one live region. The crisis can land in any month (each life has its own seed): when
// Hjem's month is December with nothing pending, the year end comes before the hub, both
// before the CTA and after the crisis end, and the spec closes it (#579).
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

// The view's fields the path reads, loosely typed: the API's own types are the app's.
type Shown = {
  status: string;
  pending: string;
  year_end: boolean;
  playthrough_id: string | null;
  plan_version: number;
  calendar: { month: number } | null;
  start: { library_version: string };
  avatar: { looks: { id: string }[] };
  gift: { options: { option: number }[] };
  event: { event_id: string; options: { option: number; locked: boolean; action: unknown }[] };
  crisis: {
    check: { status: string; heading: string } | null;
    step: { title: string; options: { id: string; label: string }[] } | null;
    ended: { heading: string } | null;
  } | null;
};

function uniqueEmail(): string {
  return `e2e.krise.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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

/** The next action on «i-gjeld»'s path, or null once the band says `now` with nothing
 *  pending. */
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
  if (shown.pending === "crisis_step") return { type: "crisis_choice", option: "ignore" };
  if (shown.pending === "event") {
    const free = shown.event.options.find((option) => !option.locked && !option.action);
    expect(free, `every option of ${shown.event.event_id} is locked`).toBeDefined();
    return { type: "event_choice", option: free!.option };
  }
  if (shown.crisis?.check?.status === "now") return null;
  return { type: "continue", plan_version: shown.plan_version };
}

async function playIntoDebt(page: Page): Promise<Shown> {
  const signUp = await page.request.post("/api/account", {
    data: {
      email: uniqueEmail(),
      password: "riktig hest batteri",
      nickname: "Jonas",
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
  expect(shown.crisis?.check?.status).toBe("now");
  expect(shown.pending).toBe("none");
  return shown;
}

/** Waits for the hub, closing the year end first when the view has one. The crisis can land
 *  in any month, since each life gets its own seed, and in December with nothing pending Hjem
 *  shows the year end before the hub (Story 4.1). Its «Fortsett» closes it in the page
 *  session only, with no request (#579). */
async function toHub(page: Page) {
  const hub = page.getByRole("heading", { level: 1, name: /^Hjem, / });
  if ((await current(page.request)).year_end) {
    await expect(page.getByRole("heading", { level: 1, name: /^\d{4} er over$/ })).toBeFocused();
    await page.getByRole("button", { name: "Fortsett", exact: true }).click();
  }
  await expect(hub).toBeFocused();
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

test("a crisis month: the band, the confirm sheet, the step, ignoring it and its end", async ({
  page,
  baseURL,
}) => {
  // A year through the API and two screens at four widths with axe: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  const before = await playIntoDebt(page);
  const month = before.calendar!.month;

  // The bank's band says a crisis starts next month.
  await page.goto("/penger");
  await expect(page.getByText(/^Krise i /).first()).toBeVisible();

  // Hjem's CTA opens the confirm sheet; «Fortsett likevel» continues into the crisis.
  await page.goto("/hjem");
  await toHub(page);
  await page.getByRole("button", { name: /^Fortsett til / }).click();
  const sheet = page.getByRole("dialog");
  await expect(sheet).toBeVisible();
  // Each click's action answers before the state is read (no race with the API).
  const continued = page.waitForResponse(
    (r) => r.url().endsWith("/api/game/actions") && r.request().method() === "POST",
  );
  await sheet.getByRole("button", { name: "Fortsett likevel" }).click();
  expect((await continued).ok()).toBe(true);

  const opened = await current(page.request);
  expect(opened.calendar?.month).toBe(month + 1);
  expect(opened.pending).toBe("crisis_step");
  const step = opened.crisis!.step!;
  const heading = page.getByRole("heading", { level: 1, name: step.title });
  await expect(heading).toBeFocused();
  await expect(page).toHaveTitle(`${step.title} · LifeMode`);
  await expect(page.getByText("Valg 1 av maks 3")).toBeVisible();
  await checkEveryWidth(page);

  // «Ikke gjør noe nå» ends the crisis: the end screen's heading takes focus.
  const ignored = page.waitForResponse(
    (r) => r.url().endsWith("/api/game/actions") && r.request().method() === "POST",
  );
  await page.getByRole("button", { name: /Ikke gjør noe nå/ }).click();
  expect((await ignored).ok()).toBe(true);
  const ended = (await current(page.request)).crisis!.ended!;
  await expect(page.getByRole("heading", { level: 1, name: ended.heading })).toBeFocused();
  await checkEveryWidth(page);

  // «Fortsett» closes it in the page session: the hub follows (after the year end, when the
  // crisis month is December).
  await page.getByRole("button", { name: "Fortsett", exact: true }).click();
  await toHub(page);
  const after = await current(page.request);
  expect(after.pending).toBe("none");
  expect(requests.offOrigin).toEqual([]);
});
