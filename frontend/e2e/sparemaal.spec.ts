// The savings target and «Aktiviteter i år» (Story 9.5, FR-57, FR-55, FR-49, UX-DR23), in all
// three browsers against the compose stack. The spec starts a life through the API (the
// first look, the first gift option), opens /penger, picks «Billappen» in «Velg sparemål»'s
// sheet and sends it with «Velg»: the sheet closes, the card's heading reads «Sparemål:
// Billappen» and takes focus, and the progress bar is named by it. «Aktiviteter i år» opens
// in place with the engine's empty line, since no month has ended. The bank with the target
// and the open row is checked at the four widths with axe, for horizontal scroll and for the
// one live region.
import { expect, test, type APIRequestContext } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  waitForHydration,
  watchRequests,
  WIDTHS,
} from "./helpers";

// The view's fields the path reads, loosely typed: the API's own types are the app's.
type Shown = {
  status: string;
  pending: string;
  playthrough_id: string | null;
  calendar: { month: number } | null;
  start: { library_version: string };
  avatar: { looks: { id: string }[] };
  gift: { options: { option: number }[] };
  explain: {
    savings_target: { heading: string; target: string | null; percent_text: string | null };
  } | null;
};

function uniqueEmail(): string {
  return `e2e.sparemaal.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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

test("a savings target pinned from the bank, its progress and the year's activities", async ({
  page,
  baseURL,
}) => {
  // The bank at four widths with axe: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  const signUp = await page.request.post("/api/account", {
    data: {
      email: uniqueEmail(),
      password: "riktig hest batteri",
      nickname: "Ida",
      stay_logged_in: false,
    },
  });
  expect(signUp.status()).toBe(204);
  let shown = await current(page.request);
  shown = await act(page.request, shown, {
    type: "start",
    life_goal: "save_big",
    library_version: shown.start.library_version,
  });
  shown = await act(page.request, shown, {
    type: "avatar_choice",
    look: shown.avatar.looks[0].id,
  });
  shown = await act(page.request, shown, {
    type: "gift_choice",
    option: shown.gift.options[0].option,
  });
  expect(shown.pending).toBe("none");
  expect(shown.explain?.savings_target?.target).toBeNull();

  await page.goto("/penger");
  await waitForHydration(page);
  await expect(
    page.getByRole("heading", { level: 2, name: "Sparemål", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Velg sparemål" }).click();
  const sheet = page.getByRole("dialog", { name: "Bytt sparemål" });
  await expect(sheet).toBeVisible();
  await sheet.getByRole("radio", { name: /Billappen/ }).check();
  // The pin answers before the state is read (no race with the API).
  const pinned = page.waitForResponse(
    (r) => r.url().endsWith("/api/game/actions") && r.request().method() === "POST",
  );
  await sheet.getByRole("button", { name: "Velg", exact: true }).click();
  expect((await pinned).ok()).toBe(true);
  await expect(sheet).toBeHidden();

  const target = (await current(page.request)).explain!.savings_target!;
  expect(target.target).toBe("car_licence");
  const heading = page.getByRole("heading", { level: 2, name: "Sparemål: Billappen" });
  await expect(heading).toBeFocused();
  const bar = page.getByRole("progressbar", { name: "Sparemål: Billappen" });
  await expect(bar).toHaveAttribute("aria-valuetext", target.percent_text!);
  await expect(page.getByRole("button", { name: "Bytt sparemål" })).toBeVisible();

  // «Aktiviteter i år» opens in place: no month has ended, so the engine's one line.
  const activities = page.getByRole("button", { name: "Aktiviteter i år" });
  await activities.click();
  await expect(activities).toHaveAttribute("aria-expanded", "true");
  await expect(page.getByText("Du har ikke betalt for noen aktiviteter i år ennå.")).toBeVisible();

  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
  expect(requests.offOrigin).toEqual([]);
});
