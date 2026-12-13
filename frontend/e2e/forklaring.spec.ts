// What the game explains (Epic 9, #427), in all three browsers against the compose stack:
// the «Forenklet» note and «Om tallene» (Story 9.3), the «Tidligere valg» note (Story 9.2)
// and the bank's «Hva kommer neste måned» (Story 9.4). Each test signs up and gets a copy of
// a seeded life on the frozen test content (`copySeededLife`, #339). Every game text and
// amount asserted is read from the API's view (or `GET /api/disclosures`); only the client's
// own chrome (headings such as «Banken» and «Denne måneden», «Skjønner», «Om tallene», «Hva
// kommer neste måned», the sheet's pointer and the announcement) is written here. Each surface
// is checked at every width with axe, for horizontal scroll and for the one live region.
//
// - `ci-stille` (February, on the hub): the hub's first unseen disclosure is a `role="note"`
//   named «Forenklet». «Skjønner» stores it on the server: the next one takes its place, focus
//   moves to the (i) beside the heading, and a reload keeps it seen. The (i) opens a sheet
//   with the seen text and the pointer to «Om tallene». From the menu, «Om tallene» lists the
//   API's groups and rows, and a row opens to its text.
// - `ci-oppfolger` (October): E-007 «Jonas gjør opp» waits as the follow-up of July's «Låne
//   Jonas pengene» (Story 5.5). The event gate and the result show the «Tidligere valg» note
//   with the view's sentence; the bank's +750 kr row shows it in its compact form. Nothing
//   is charged next month, so «Hva kommer neste måned» opens to the engine's empty line.
// - `ci-slutt-ikke-naadd` (month 59): monthly costs from earlier choices (a cost run). The
//   bank shows its own «Forenklet» note, one compact note per row the view notes, and «Hva
//   kommer neste måned» opens in place to every charge, the total and the spending note.
import { expect, test, type Locator, type Page } from "@playwright/test";
import {
  copySeededLife,
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  waitForAnimations,
  watchRequests,
  WIDTHS,
} from "./helpers";

// The view's fields the checks read, loosely typed: the API's own types are the app's.
type Note = { label: string; text: string };
type Disclosure = {
  id: string;
  screen: string;
  label: string;
  title: string;
  text: string;
  seen: boolean;
};
type UpcomingRow = { key: string; text: string; amount_text: string; balance: boolean };
type Shown = {
  pending: string;
  event: { title: string; heading: string; options: { option: number; text: string }[] } | null;
  results: { heading: string }[];
  bank: { entries: { id: string; text: string; amount_text: string }[] };
  explain: {
    disclosures: Disclosure[];
    event: { earlier: Note | null } | null;
    results: { result_id: string; earlier: Note | null }[];
    entries: { entry_id: string; earlier: Note | null }[];
    upcoming: {
      rows: UpcomingRow[];
      total_label: string;
      total_text: string | null;
      note: string | null;
      empty: string | null;
    };
  };
};
type AboutPage = {
  groups: { name: string; items: { id: string; title: string; text: string }[] }[];
};

const UPCOMING_LABEL = "Hva kommer neste måned";

function uniqueEmail(): string {
  return `e2e.forklaring.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

/** Signs up and gets a copy of the life of the seeded user `seeded`. */
async function withSeededLife(page: Page, seeded: string): Promise<void> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  copySeededLife(email, seeded);
}

async function current(page: Page): Promise<Shown> {
  const answer = await page.request.get("/api/game");
  expect(answer.status()).toBe(200);
  return ((await answer.json()) as { state: Shown }).state;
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

/** A «Tidligere valg» note as a screen reader reads it: the label, «: » and the sentence. */
function spoken(note: Note): string {
  return `${note.label}: ${note.text}`;
}

/** The past-choice notes inside `scope`. */
function pastChoiceNotes(scope: Page | Locator): Locator {
  return scope.locator('[data-note="past-choice"]');
}

/** The bank's closed row: its button, and the panel the button controls. */
async function upcomingRow(page: Page): Promise<{ button: Locator; panel: Locator }> {
  const button = page.getByRole("button", { name: UPCOMING_LABEL });
  const panelId = await button.getAttribute("aria-controls");
  expect(panelId).toBeTruthy();
  return { button, panel: page.locator(`[id="${panelId}"]`) };
}

/** Opens the closed row by key; focus stays on its button, as for «Hvorfor?». */
async function openUpcoming(page: Page): Promise<Locator> {
  const { button, panel } = await upcomingRow(page);
  await expect(button).toHaveAttribute("aria-expanded", "false");
  await expect(panel).toBeHidden();
  await button.focus();
  await button.press("Enter");
  await expect(button).toHaveAttribute("aria-expanded", "true");
  await expect(button).toBeFocused();
  await expect(panel).toBeVisible();
  return panel;
}

test("«Forenklet» shows once on the hub, «Skjønner» stores it, and «Om tallene» lists every simplification", async ({
  page,
  baseURL,
  browserName,
}) => {
  // Four surfaces (the note twice, the sheet, Om tallene) at four widths with axe.
  test.slow(browserName !== "chromium");
  const requests = watchRequests(page, baseURL!);
  await withSeededLife(page, "ci-stille");
  const shown = await current(page);
  const hub = shown.explain.disclosures.filter((item) => item.screen === "hub");
  // Two on the hub, none seen yet: the first is the note, the second waits for «Skjønner».
  expect(hub.length).toBeGreaterThanOrEqual(2);
  expect(hub.every((item) => !item.seen)).toBe(true);
  const [first, second] = hub;

  await page.goto("/hjem");
  await expect(page.getByRole("heading", { level: 2, name: "Denne måneden" })).toBeVisible();
  const note = page.getByRole("note", { name: first.label });
  await expect(note).toHaveCount(1);
  await expect(note).toHaveAttribute("data-disclosure", first.id);
  await expect(note).toContainText(first.text);
  // The note isn't live: only announce()'s region is.
  await expect(note).not.toHaveAttribute("aria-live");
  // Nothing seen yet, so no (i) beside the heading.
  const info = page.getByRole("button", { name: `${first.label}: ${first.title}` });
  await expect(info).toHaveCount(0);
  await checkEveryWidth(page);

  // «Skjønner»: the server stores it, the next one takes its place and focus moves to the (i).
  await note.getByRole("button", { name: "Skjønner" }).click();
  await expect(info).toBeFocused();
  await expect(note).toHaveAttribute("data-disclosure", second.id);
  await expect(note).toContainText(second.text);
  await expect(page.locator('[aria-live="polite"]:not(#__next-route-announcer__)')).toHaveText(
    "Forklaringen ligger bak i-knappen og under Om tallene.",
  );
  const stored = (await current(page)).explain.disclosures;
  expect(stored.find((item) => item.id === first.id)?.seen).toBe(true);
  expect(stored.find((item) => item.id === second.id)?.seen).toBe(false);
  await checkEveryWidth(page);

  // A reload keeps it seen: the record is the server's, not the page's.
  await page.reload();
  await expect(page.getByRole("note", { name: second.label })).toHaveAttribute(
    "data-disclosure",
    second.id,
  );
  await expect(info).toBeVisible();

  // The (i) opens the sheet with the seen text and the pointer to «Om tallene».
  await info.click();
  const sheet = page.getByRole("dialog", { name: first.label });
  await expect(sheet).toBeVisible();
  await expect(sheet).toContainText(first.text);
  await expect(sheet).toContainText("Alle forklaringene står under Om tallene i menyen.");
  await waitForAnimations(page);
  await checkEveryWidth(page);
  await sheet.getByRole("button", { name: "Skjønner" }).click();
  await expect(sheet).toBeHidden();
  await expect(info).toBeFocused();

  // «Om tallene» from the menu: the API's groups and rows, in order.
  const about = await page.request.get("/api/disclosures");
  expect(about.status()).toBe(200);
  const { groups } = (await about.json()) as AboutPage;
  const items = groups.flatMap((group) => group.items);
  await page.getByRole("link", { name: "Meny" }).click();
  await page.getByRole("link", { name: "Om tallene" }).click();
  await expect(page).toHaveURL(/\/om-tallene$/);
  await expect(page).toHaveTitle("Om tallene · LifeMode");
  await expect(page.getByRole("heading", { level: 1, name: "Om tallene" })).toBeVisible();
  // The library's groups, then the client's month-end note (#393).
  await expect(page.getByRole("heading", { level: 2 })).toHaveText([
    ...groups.map((group) => group.name),
    "Om forklaringene",
  ]);
  for (const group of groups) {
    await expect(
      page.getByRole("region", { name: group.name }).locator("details > summary"),
    ).toHaveText(group.items.map((item) => item.title));
  }
  await expect(page.locator("details[data-disclosure]")).toHaveCount(items.length);
  // No tabs: the page opens over a full-screen gate too.
  await expect(page.getByRole("navigation", { name: "Hovedmeny" })).toHaveCount(0);
  // A row opens to its text; the hub's disclosure is among them.
  const row = page.locator(`details[data-disclosure="${first.id}"]`);
  await expect(row.getByText(first.text)).toBeHidden();
  await row.locator("summary").click();
  await expect(row).toHaveAttribute("open", "");
  await expect(row.getByText(first.text)).toBeVisible();
  await checkEveryWidth(page);
  await expect(page.getByRole("link", { name: "Tilbake til menyen" })).toHaveAttribute(
    "href",
    "/meny",
  );

  expect(requests.offOrigin).toEqual([]);
});

test("a follow-up names the earlier choice on its event, its result and its bank row", async ({
  page,
  baseURL,
  browserName,
}) => {
  // Three surfaces at four widths with axe.
  test.slow(browserName !== "chromium");
  const requests = watchRequests(page, baseURL!);
  await withSeededLife(page, "ci-oppfolger");
  const shown = await current(page);
  expect(shown.pending).toBe("event");
  const earlier = shown.explain.event?.earlier;
  expect(earlier, "the waiting event is a follow-up of an earlier choice").toBeTruthy();

  // The event gate: the note under the event's text.
  await page.goto("/hjem");
  const event = shown.event!;
  await expect(page.getByRole("heading", { level: 1, name: event.heading })).toBeFocused();
  await expect(page).toHaveTitle(`${event.title} · LifeMode`);
  await expect(pastChoiceNotes(page)).toHaveCount(1);
  await expect(pastChoiceNotes(page)).toHaveText(spoken(earlier!));
  // The history icon is decorative, and the note isn't live.
  await expect(pastChoiceNotes(page).locator(':scope > [aria-hidden="true"]')).toHaveCount(1);
  await expect(pastChoiceNotes(page)).not.toHaveAttribute("aria-live");
  await checkEveryWidth(page);

  // The result: the money is taken back (the event's first option), so the note names the
  // same earlier choice.
  await page.getByRole("button", { name: event.options[0].text }).click();
  await expect(page.getByRole("heading", { level: 1 })).not.toHaveText(event.heading);
  // Read once the result shows, so the choice is stored.
  const answered = await current(page);
  expect(answered.explain.results.at(-1)?.earlier).toEqual(earlier);
  await expect(
    page.getByRole("heading", { level: 1, name: answered.results.at(-1)!.heading }),
  ).toBeFocused();
  await expect(pastChoiceNotes(page)).toHaveCount(1);
  await expect(pastChoiceNotes(page)).toHaveText(spoken(earlier!));
  await checkEveryWidth(page);

  // The bank: the row the money came back on has the compact note, and only the rows the view
  // notes do.
  await page
    .getByRole("navigation", { name: "Hovedmeny" })
    .locator("visible=true")
    .getByRole("link", { name: "Penger" })
    .click();
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  const month = page.locator('section[aria-labelledby="bank-month"]');
  const noted = answered.explain.entries.filter((entry) => entry.earlier !== null);
  expect(noted.map((entry) => entry.earlier)).toEqual([earlier]);
  await expect(pastChoiceNotes(month)).toHaveCount(1);
  await expect(pastChoiceNotes(month)).toHaveText(spoken(earlier!));
  const back = answered.bank.entries.find((entry) => entry.id === noted[0].entry_id)!;
  // `has` is matched inside each list item, so its locator starts from the page.
  const row = month.getByRole("listitem").filter({ has: pastChoiceNotes(page) });
  await expect(row).toContainText(back.text);
  await expect(row).toContainText(back.amount_text);

  // Nothing is charged in November and no wage comes: the closed row holds the engine's one
  // line and no note.
  const empty = answered.explain.upcoming.empty;
  expect(empty).toBeTruthy();
  expect(answered.explain.upcoming.note).toBeNull();
  const panel = await openUpcoming(page);
  await expect(panel).toHaveText(empty!);
  await checkEveryWidth(page);

  expect(requests.offOrigin).toEqual([]);
});

test("a cost run's bank rows name their earlier choices, and next month's costs open in place", async ({
  page,
  baseURL,
  browserName,
}) => {
  test.slow(browserName !== "chromium");
  const requests = watchRequests(page, baseURL!);
  await withSeededLife(page, "ci-slutt-ikke-naadd");
  const shown = await current(page);
  expect(shown.pending).toBe("none");

  await page.goto("/penger");
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();

  // The bank's own «Forenklet» note: its first unseen disclosure, one at a time, not live.
  const bankNotes = shown.explain.disclosures.filter(
    (item) => item.screen === "bank" && !item.seen,
  );
  expect(bankNotes.length).toBeGreaterThanOrEqual(1);
  const disclosure = page.getByRole("note", { name: bankNotes[0].label });
  await expect(disclosure).toHaveCount(1);
  await expect(disclosure).toHaveAttribute("data-disclosure", bankNotes[0].id);
  await expect(disclosure).toContainText(bankNotes[0].text);
  await expect(disclosure).not.toHaveAttribute("aria-live");

  // One compact note per row the view notes, in the bank's order: the monthly costs started
  // by choices in earlier months.
  const notes = new Map(shown.explain.entries.map((entry) => [entry.entry_id, entry.earlier]));
  const expected = shown.bank.entries
    .map((entry) => notes.get(entry.id) ?? null)
    .filter((note): note is Note => note !== null);
  expect(expected.length).toBeGreaterThanOrEqual(2);
  const month = page.locator('section[aria-labelledby="bank-month"]');
  await expect(pastChoiceNotes(month)).toHaveText(expected.map(spoken));
  await checkEveryWidth(page);

  // «Hva kommer neste måned»: every charge with its amount, the total, then any debt's
  // balance, and the note that spending comes on top.
  const { rows, total_label, total_text, note } = shown.explain.upcoming;
  const charges = rows.filter((row) => !row.balance);
  const balances = rows.filter((row) => row.balance);
  expect(charges.length).toBeGreaterThanOrEqual(2);
  expect(total_text).toBeTruthy();
  expect(note).toBeTruthy();
  const panel = await openUpcoming(page);
  await expect(panel.getByRole("listitem")).toHaveText([
    ...charges.map((row) => `${row.text}${row.amount_text}`),
    `${total_label}${total_text}`,
    ...balances.map((row) => `${row.text}${row.amount_text}`),
  ]);
  await expect(panel.getByText(note!)).toBeVisible();
  await checkEveryWidth(page);

  // It closes again by key, and focus stays on its button.
  const { button } = await upcomingRow(page);
  await button.press("Enter");
  await expect(button).toHaveAttribute("aria-expanded", "false");
  await expect(button).toBeFocused();
  await expect(panel).toBeHidden();

  expect(requests.offOrigin).toEqual([]);
});
