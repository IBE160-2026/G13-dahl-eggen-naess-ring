// The four ending screens (surface 25, Story 10.5, FR-41, UX-DR34), in all three browsers
// against the compose stack. Each test signs up, gets a copy of one of the month-59 seed
// lives on the frozen test content (`copySeededLife`, #339): `ci-slutt-ekte-seier`,
// `ci-slutt-hul-seier`, `ci-slutt-ikke-naadd` or `ci-slutt-tap`, and plays its last months
// through the API by the backend's `play_out` policy (`year/ending_players.py`): a crisis
// ignored, an event's first open option, else continue, until the life is completed. The
// stored ending must be the user's; /hjem then shows it as a full-screen gate with its own
// h1 (focused) and lead, read from the API's view, so no kroner or event id is asserted
// here. The screen is checked at every width with axe, for horizontal scroll and for the
// one live region. ending.spec.ts checks the screen's facts, choices and «Spill på nytt».
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import {
  copySeededLife,
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

type EndingKind = "real_win" | "hollow_win" | "not_reached" | "loss";

// The view's fields the policy and the checks read, loosely typed: the API's own types are
// the app's.
type Shown = {
  status: string;
  pending: string;
  playthrough_id: string | null;
  plan_version: number;
  calendar: { month: number } | null;
  event: {
    event_id: string;
    options: { option: number; locked: boolean; action?: string | null }[];
  };
  year: { ending: { kind: EndingKind; heading: string; lead: string } | null } | null;
};

/** Each ending's CI seed user, in month 59 with nothing pending. */
const USERS: [EndingKind, string][] = [
  ["real_win", "ci-slutt-ekte-seier"],
  ["hollow_win", "ci-slutt-hul-seier"],
  ["not_reached", "ci-slutt-ikke-naadd"],
  ["loss", "ci-slutt-tap"],
];

function uniqueEmail(): string {
  return `e2e.endings.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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
      month: shown.calendar!.month,
      action,
    },
  });
  expect(answer.status(), JSON.stringify(action)).toBe(200);
  return ((await answer.json()) as { state: Shown }).state;
}

/** The backend's `play_out`: a crisis ignored, the event's first open option, else
 *  continue; null once the life is completed. */
function playOut(shown: Shown): Record<string, unknown> | null {
  if (shown.status !== "active") return null;
  if (shown.pending === "crisis_step") return { type: "crisis_choice", option: "ignore" };
  if (shown.pending === "event") {
    const open = shown.event.options.find((option) => !option.locked && !option.action);
    expect(open, `every option of ${shown.event.event_id} is locked`).toBeDefined();
    return { type: "event_choice", option: open!.option };
  }
  return { type: "continue", plan_version: shown.plan_version };
}

/** Signs up, copies the seeded life `seeded` and plays it to its end through the API. */
async function toTheEnd(page: Page, seeded: string): Promise<Shown> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  copySeededLife(email, seeded);
  let shown = await current(page.request);
  expect(shown.calendar?.month).toBe(59);
  expect(shown.pending).toBe("none");
  for (let step = 0; step < 20; step += 1) {
    const action = playOut(shown);
    if (action === null) break;
    shown = await act(page.request, shown, action);
  }
  expect(shown.status).toBe("completed");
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

for (const [kind, seeded] of USERS) {
  test(`${seeded} plays out to the ${kind} ending, and its screen passes axe`, async ({
    page,
    baseURL,
    browserName,
  }) => {
    // A few months through the API and one screen at four widths with axe: WebKit and
    // Firefox get the slow-test budget, as in ending.spec.ts.
    test.slow(browserName !== "chromium");
    const requests = watchRequests(page, baseURL!);
    await page.setViewportSize({ width: 390, height: 800 });
    const shown = await toTheEnd(page, seeded);
    const ending = shown.year?.ending;
    expect(ending?.kind).toBe(kind);

    await page.goto("/hjem");
    await expect(page.getByRole("heading", { level: 1, name: ending!.heading })).toBeFocused();
    await expect(page.getByText(ending!.lead)).toBeVisible();
    // A full-screen gate: no tab bar.
    await expect(page.getByRole("navigation", { name: "Hovedmeny" })).toHaveCount(0);
    await checkEveryWidth(page);

    expect(requests.offOrigin).toEqual([]);
  });
}
