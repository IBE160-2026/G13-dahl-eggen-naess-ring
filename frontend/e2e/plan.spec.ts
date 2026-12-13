// The month plan, /plan (surface 15, Story 6.1, FR-52, FR-53, UX-DR14, UX-DR40; #385), in
// all three browsers against the compose stack. Each test signs up and gets a copy of the
// seeded life `ci-stille` (February, on the hub, four free evenings and nothing planned;
// `copySeededLife`, #339), played on the frozen test content.
//
// - The Plan tab carries its dot, named «Plan, noe nytt», and is reached by Tab and opened
//   by Enter. Below 1100 px an empty evening's «Legg til» opens the add list in a sheet
//   titled with the evening; Enter on an activity's «Legg til» places it there, the evening
//   takes focus and the place is announced. Enter on the evening's × removes it, focus goes
//   back to its «Legg til» and the empty evening is announced. From 1100 px the list is
//   beside the evenings, «Legg til» places on the first free evening, and after a remove
//   focus goes to the list's heading.
// - With two activities placed in February and the month continued, «Samme kvelder som i
//   februar» places them again in March, with focus on the first evening. Filling the other
//   two evenings takes the dot away: the tab is named «Plan», and the list locks the rest
//   with the engine's reason.
//
// Every game text and figure asserted is read from the API's view; only the client's chrome
// («Legg til», «Fjern … fra …», the announcements, the list's heading) is written here. The
// plan is checked at the four widths with axe, for horizontal scroll and for the one live
// region.
import { expect, test, type Locator, type Page } from "@playwright/test";
import {
  copySeededLife,
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

// The view's fields the tests read, loosely typed: the API's own types are the app's.
type Evening = { slot: number; label: string; activity: string | null; title: string };
type Plan = {
  title: string;
  free: number;
  locked_line: string | null;
  repeat_text: string | null;
  evenings: Evening[];
  activities: { id: string; title: string; placed: boolean; locked_reason: string | null }[];
};
type Shown = {
  playthrough_id: string | null;
  plan_version: number;
  calendar: { month: number } | null;
  plan: Plan | null;
};

const ADD_LIST_HEADING = "Legg til en aktivitet";
/** Two free activities, placed in February for the repeat. */
const FIRST = "A-001";
const SECOND = "A-002";

function uniqueEmail(): string {
  return `e2e.plan.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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

/** Signs up with a copy of `ci-stille`: February, four free evenings. */
async function onTheHub(page: Page): Promise<Shown> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  copySeededLife(email, "ci-stille");
  const shown = await current(page);
  expect(shown.plan?.free).toBe(4);
  return shown;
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

function tabs(page: Page): Locator {
  return page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true");
}

function liveRegion(page: Page): Locator {
  return page.locator('[aria-live="polite"]:not(#__next-route-announcer__)');
}

function activityTitle(plan: Plan, id: string): string {
  const activity = plan.activities.find((a) => a.id === id);
  expect(activity, `${id} is in the plan's list`).toBeTruthy();
  return activity!.title;
}

/** An activity's «Legg til» in the add list inside `scope` (the sheet or the side list). */
function addButton(scope: Locator, title: string): Locator {
  return scope
    .getByRole("listitem")
    .filter({ has: scope.page().getByRole("heading", { level: 3, name: title, exact: true }) })
    .getByRole("button", { name: "Legg til", exact: true });
}

/** The side list from 1100 px: the section the list's heading names. */
function sideList(page: Page): Locator {
  return page.getByRole("region", { name: ADD_LIST_HEADING });
}

/** Moves focus to `target` with the keyboard from the top of the page. WebKit on macOS
 *  skips links on plain Tab (as Safari does), so it falls back to Alt+Tab there; Playwright's
 *  WebKit on Windows reaches them with neither (#204), so there only the focus is set. */
async function tabTo(page: Page, target: Locator, browserName: string) {
  for (const key of ["Tab", "Alt+Tab"]) {
    await page.locator("body").focus();
    for (let i = 0; i < 80; i++) {
      await page.keyboard.press(key);
      if (await target.evaluate((el) => el === document.activeElement)) return;
    }
  }
  expect(`${browserName} on ${process.platform}`).toBe("webkit on win32");
  await page.keyboard.press("Tab");
  await target.focus();
}

test("place and remove by keyboard, in the sheet below 1100 px and the list from 1100 px", async ({
  page,
  baseURL,
  browserName,
}) => {
  // Two screens at four widths with axe and a keyboard walk: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await page.setViewportSize({ width: 390, height: 800 });
  let shown = await onTheHub(page);
  const plan = shown.plan!;

  // The Plan tab has its dot while evenings are free; Tab reaches it and Enter opens /plan.
  await page.goto("/hjem");
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  const planTab = tabs(page).getByRole("link", { name: "Plan, noe nytt" });
  await expect(planTab).toBeVisible();
  await checkEveryWidth(page);
  await tabTo(page, planTab, browserName);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/plan$/);
  await expect(page.getByRole("heading", { level: 1, name: plan.title })).toBeFocused();
  await expect(page).toHaveTitle("Plan · LifeMode");
  // One row per free evening, and the locked line for what school takes.
  const rows = page.getByRole("list", { name: "Kveldene" }).getByRole("listitem");
  await expect(rows).toHaveCount(plan.evenings.length + (plan.locked_line ? 1 : 0));
  await checkEveryWidth(page);

  // Below 1100 px: «Legg til» on the first evening opens the sheet for it.
  const first = plan.evenings[0];
  const title = activityTitle(plan, FIRST);
  await page.getByRole("button", { name: `Legg til, ${first.label}` }).press("Enter");
  const sheet = page.getByRole("dialog", { name: first.label });
  await expect(sheet).toBeVisible();
  await addButton(sheet, title).press("Enter");
  await expect(sheet).toBeHidden();
  const filled = page.locator(`[data-slot="${first.slot}"]`);
  await expect(filled).toBeFocused();
  await expect(filled).toContainText(title);
  await expect(liveRegion(page)).toHaveText(`${title} er lagt på ${first.label}.`);
  shown = await current(page);
  expect(shown.plan!.evenings[0].activity).toBe(FIRST);
  await checkEveryWidth(page);

  // The × removes it: focus goes back to the evening's «Legg til».
  await page.getByRole("button", { name: `Fjern ${title} fra ${first.label}` }).press("Enter");
  const add = page.getByRole("button", { name: `Legg til, ${first.label}` });
  await expect(add).toBeFocused();
  await expect(liveRegion(page)).toHaveText(`${first.label} er tom igjen.`);
  shown = await current(page);
  expect(shown.plan!.evenings.every((e) => e.activity === null)).toBe(true);

  // From 1100 px the list is beside the evenings: «Legg til» places on the first free one.
  await page.setViewportSize({ width: 1280, height: 800 });
  await expect(add).toBeHidden();
  const side = sideList(page);
  await expect(side.getByRole("heading", { level: 2, name: ADD_LIST_HEADING })).toBeVisible();
  await addButton(side, title).press("Enter");
  await expect(filled).toBeFocused();
  await expect(filled).toContainText(title);
  // After a remove focus goes to the list's heading: the evening's «Legg til» is hidden.
  await page.getByRole("button", { name: `Fjern ${title} fra ${first.label}` }).press("Enter");
  await expect(side.getByRole("heading", { level: 2, name: ADD_LIST_HEADING })).toBeFocused();
  expect(requests.offOrigin).toEqual([]);
});

test("«Samme kvelder» places last month's again, and a full plan takes the dot away", async ({
  page,
  baseURL,
}) => {
  // A month continued and one screen at four widths with axe: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await page.setViewportSize({ width: 1280, height: 800 });
  let shown = await onTheHub(page);
  for (const activity of [FIRST, SECOND]) {
    shown = await act(page, shown, {
      type: "place_activity",
      activity,
      slot: null,
      plan_version: shown.plan_version,
    });
  }
  shown = await act(page, shown, { type: "continue", plan_version: shown.plan_version });
  expect(shown.calendar?.month).toBe(3);
  const plan = shown.plan!;
  expect(plan.repeat_text, "last month's activities can be placed again").toBeTruthy();
  expect(plan.free).toBe(4);

  await page.goto("/plan");
  await expect(page.getByRole("heading", { level: 1, name: plan.title })).toBeFocused();
  await expect(tabs(page).getByRole("link", { name: "Plan, noe nytt" })).toBeVisible();
  await page.getByRole("button", { name: plan.repeat_text! }).press("Enter");
  await expect(page.locator(`[data-slot="${plan.evenings[0].slot}"]`)).toBeFocused();
  shown = await current(page);
  expect(shown.plan!.evenings.slice(0, 2).map((e) => e.activity)).toEqual([FIRST, SECOND]);
  for (const id of [FIRST, SECOND]) {
    await expect(page.locator(`[data-activity="${id}"]`)).toContainText(activityTitle(plan, id));
  }

  // Two more fill the plan: no free evening, no dot, and the rest locked with the reason.
  const side = sideList(page);
  const rest = plan.activities.filter((a) => ![FIRST, SECOND].includes(a.id) && !a.locked_reason);
  expect(rest.length, "two more can be placed").toBeGreaterThanOrEqual(2);
  for (const activity of rest.slice(0, 2)) {
    await addButton(side, activity.title).press("Enter");
    await expect(page.locator(`[data-activity="${activity.id}"]`)).toBeFocused();
  }
  shown = await current(page);
  expect(shown.plan!.free).toBe(0);
  await expect(tabs(page).getByRole("link", { name: "Plan", exact: true })).toBeVisible();
  await expect(tabs(page).getByRole("link", { name: "Plan, noe nytt" })).toHaveCount(0);
  const locked = shown.plan!.activities.find((a) => !a.placed && a.locked_reason);
  expect(locked, "an activity is locked with the engine's reason").toBeTruthy();
  await expect(side.getByText(locked!.locked_reason!).first()).toBeVisible();
  await checkEveryWidth(page);
  expect(requests.offOrigin).toEqual([]);
});
