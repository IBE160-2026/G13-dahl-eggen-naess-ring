// An invitation and its thread (Story 6.2, FR-53, FR-55, UX-DR15, UX-DR17; #392), in all
// three browsers against the compose stack. The test signs up and gets a copy of the seeded
// life `ci-stille` (February, on the hub, 9 523 kr in savings; `copySeededLife`, #339), then
// stores test-v1's invitation M-030 from Ida to A-008 «Kino» as February's one message
// (`prepareMessages`). Both are test-only copies of v1's that the draw never picks (M-030
// requires `e2e_only`), so no v1 content change can break the test.
//
// The thread shows the invitation with its activity: the invitation line, the cost and the
// effect from the plan's list, «Legg i planen» and «Nei takk». «Nei takk» goes back to the
// inbox and sends nothing. «Legg i planen» places it on the first free evening: the card
// gives way to «Lagt i planen.», which takes focus, and the place is announced. The plan
// shows it on «Kveld 1». Then the savings move to the BSU through the API, so the current
// account and savings hold nothing: the plan warns that it won't happen, and after «Fortsett
// til mars» the hub shows the «Ble ikke noe av» card with the view's sentence. The thread
// then reads «Invitasjonen gjaldt bare i februar.».
//
// Every game text and figure asserted is read from the API's view; only the client's chrome
// («Legg i planen», «Nei takk», «Lagt i planen.», the announcement, the list's name and the
// line after the month) is written here. The thread and the hub are checked at the four
// widths with axe, for horizontal scroll and for the one live region.
import { expect, test, type Page } from "@playwright/test";
import {
  copySeededLife,
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  prepareMessages,
  watchRequests,
  WIDTHS,
} from "./helpers";

// The view's fields the test reads, loosely typed: the API's own types are the app's.
type Activity = {
  id: string;
  title: string;
  description: string;
  meta: string;
  invitation: string | null;
  placed: boolean;
};
type Shown = {
  state_version: number;
  pending: string;
  playthrough_id: string | null;
  plan_version: number;
  calendar: { month: number } | null;
  bank: { accounts: { key: string; amount: number }[] };
  hub: { heading: string; continue_label: string | null } | null;
  phone: {
    rows: {
      key: string;
      kind: string;
      sender_name: string;
      text: string;
      month_name: string;
      activity: string | null;
    }[];
  } | null;
  plan: {
    activities: Activity[];
    evenings: {
      slot: number;
      label: string;
      activity: string | null;
      title: string;
      warning: string | null;
    }[];
    dropped: { activity: string; label: string; text: string }[];
  } | null;
};

/** test-v1's invitation and its activity (#392). */
const INVITATION = { id: "M-030", month: 2 };
const ACTIVITY = "A-008";
const DROPPED_LIST = "Aktiviteter som ikke ble noe av";

function uniqueEmail(): string {
  return `e2e.invitasjon.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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

function invited(shown: Shown): Activity {
  const activity = shown.plan?.activities.find((a) => a.id === ACTIVITY);
  expect(activity, "the invited activity is in the plan's list").toBeTruthy();
  return activity!;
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

function liveRegion(page: Page) {
  return page.locator('[aria-live="polite"]:not(#__next-route-announcer__)');
}

/** From the inbox, opens the invitation's thread: its heading is the sender's name. */
async function openThread(page: Page, sender: string) {
  await page.goto("/mobil");
  await expect(page.getByRole("heading", { level: 1, name: "Meldinger" })).toBeFocused();
  await page.getByRole("main").getByTestId("message-row").filter({ hasText: sender }).click();
  await expect(page.getByRole("heading", { level: 1, name: sender })).toBeFocused();
}

test("an invitation goes in the plan from its thread, and a dropped one is a note card", async ({
  page,
  baseURL,
}) => {
  // Two screens at four widths with axe, a month continued: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await page.setViewportSize({ width: 390, height: 800 });
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  copySeededLife(email, "ci-stille");
  prepareMessages(email, [INVITATION]);
  let shown = await current(page);
  const row = shown.phone?.rows.find((r) => r.kind === "invitation");
  expect(row?.activity).toBe(ACTIVITY);
  const activity = invited(shown);
  expect(activity.invitation, "the invitation line").toBeTruthy();
  expect(activity.placed).toBe(false);

  // The thread: the message, then the activity with its two actions.
  await openThread(page, row!.sender_name);
  await expect(page).toHaveTitle(`${row!.sender_name}, ${row!.month_name} · LifeMode`);
  await expect(page.getByText(row!.text)).toBeVisible();
  const card = page.getByRole("region", { name: activity.title });
  await expect(card.getByText(activity.invitation!)).toBeVisible();
  await expect(card.getByText(activity.meta)).toBeVisible();
  await expect(card.getByText(activity.description)).toBeVisible();
  await expect(card.getByRole("button", { name: "Legg i planen" })).toBeVisible();
  await checkEveryWidth(page);

  // «Nei takk» goes back to the inbox and sends nothing.
  await card.getByRole("link", { name: "Nei takk" }).click();
  await expect(page).toHaveURL(/\/mobil$/);
  await expect(page.getByRole("heading", { level: 1, name: "Meldinger" })).toBeFocused();
  const after = await current(page);
  expect(after.state_version).toBe(shown.state_version);
  expect(invited(after).placed).toBe(false);

  // «Legg i planen» places it on the first free evening, and «Lagt i planen.» takes focus.
  await openThread(page, row!.sender_name);
  await page
    .getByRole("region", { name: activity.title })
    .getByRole("button", { name: "Legg i planen" })
    .click();
  await expect(page.getByText("Lagt i planen.")).toBeFocused();
  shown = await current(page);
  const evening = shown.plan!.evenings.find((e) => e.activity === ACTIVITY);
  expect(evening, "the invitation is on an evening").toBeTruthy();
  await expect(liveRegion(page)).toHaveText(`${evening!.title} er lagt på ${evening!.label}.`);
  await expect(page.getByRole("button", { name: "Legg i planen" })).toHaveCount(0);

  // The plan shows it on its evening.
  await page.goto("/plan");
  const slot = page.locator(`[data-activity="${ACTIVITY}"]`);
  await expect(slot).toContainText(evening!.label);
  await expect(slot).toContainText(evening!.title);

  // The savings go to the BSU, so the accounts can't pay for it: the plan warns.
  const savings = account(shown, "savings");
  expect(savings).toBeGreaterThan(0);
  shown = await act(page, shown, { type: "transfer", source: "savings", amount: savings });
  shown = await act(page, shown, { type: "bsu_deposit", amount: account(shown, "current") });
  const warned = shown.plan!.evenings.find((e) => e.activity === ACTIVITY);
  expect(warned?.warning, "continue would drop it").toBeTruthy();
  await page.reload();
  await expect(page.locator(`[data-activity="${ACTIVITY}"]`)).toContainText(warned!.warning!);

  // Next month the hub shows it as a «Ble ikke noe av» card.
  await page.goto("/hjem");
  await page.getByRole("button", { name: shown.hub!.continue_label! }).click();
  await expect.poll(async () => (await current(page)).calendar?.month).toBe(INVITATION.month + 1);
  shown = await current(page);
  await expect(page.getByRole("heading", { level: 1, name: shown.hub!.heading })).toBeFocused();
  const dropped = shown.plan!.dropped;
  expect(dropped.map((d) => d.activity)).toEqual([ACTIVITY]);
  const notes = page.getByRole("list", { name: DROPPED_LIST });
  await expect(notes.getByRole("listitem")).toHaveCount(1);
  await expect(notes).toContainText(dropped[0].label);
  await expect(notes).toContainText(dropped[0].text);
  await checkEveryWidth(page);

  // After its month the thread says the invitation was for February only.
  await page.goto(`/mobil/${row!.key}`);
  await expect(page.getByRole("heading", { level: 1, name: row!.sender_name })).toBeFocused();
  await expect(page.getByText(`Invitasjonen gjaldt bare i ${row!.month_name}.`)).toBeVisible();
  await expect(page.getByRole("button", { name: "Legg i planen" })).toHaveCount(0);
  expect(requests.offOrigin).toEqual([]);
});
