// The consumer loan (Story 7.3, FR-25, FR-45, UX-DR25, UX-DR44), in all three browsers
// against the compose stack. The spec plays «nesten-18»'s path through the API as
// kredittkort.spec.ts does (the part-time job, each event's first free option, «continue»)
// to month 37, January at 18 with a steady wage. On /penger the «Forbrukslån» section shows
// «Du kan låne opptil» with the view's most; «Se hva et lån koster» opens the sheet with the
// three terms and the view's quote; 5 000 kr with «Se pris» shows the engine's quote (the same
// as `GET /api/game/quote` gives); «Ta lånet» takes it, and the section shows the loan
// running with «Betal ned forbrukslånet». Checked at the four widths with axe, for
// horizontal scroll and for the one live region.
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

const NBSP = " ";
/** January at 18: the consumer loan's row opens (FR-18, FR-25). */
const LOAN_MONTH = 37;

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
    loan: {
      offer: { max: number | null; max_text: string | null; locked_reason: string | null } | null;
    } | null;
  } | null;
};

type Quote = { monthly_text: string; last_text: string; total_text: string; cost_text: string };

function uniqueEmail(): string {
  return `e2e.loan.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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
  if (shown.calendar!.month >= LOAN_MONTH) return null;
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
  expect(shown.calendar?.month).toBe(LOAN_MONTH);
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
}

test("at 18 with a steady wage the bank offers a consumer loan, and «Ta lånet» takes it", async ({
  page,
  baseURL,
}) => {
  // 37 months through the API and four widths with axe twice: the slow budget.
  test.slow();
  const requests = watchRequests(page, baseURL!);
  await playToEighteen(page);
  const offered = (await current(page.request)).credit?.loan?.offer;
  expect(offered?.locked_reason).toBeNull();
  expect(offered?.max).toBeGreaterThanOrEqual(5000);

  await page.goto("/penger");
  await expect(page.getByRole("heading", { level: 1, name: "Banken" })).toBeFocused();
  const section = page.getByRole("region", { name: "Forbrukslån" });
  await expect(section).toContainText(`Du kan låne opptil${offered!.max_text!}`);
  await checkEveryWidth(page);

  await section.getByRole("button", { name: "Se hva et lån koster" }).click();
  const sheet = page.getByRole("dialog", { name: "Hva koster lånet?" });
  const terms = sheet.getByRole("group", { name: "Nedbetalingstid" }).getByRole("button");
  await expect(terms).toHaveText(["12 måneder", "24 måneder", "36 måneder"]);
  await expect(terms.first()).toHaveAttribute("aria-pressed", "true");
  await expect(sheet.getByText("Lånet koster")).toBeVisible();

  // Another amount's price is the engine's quote, read-only.
  const answer = await page.request.get("/api/game/quote?kind=loan&amount=5000&term=12");
  expect(answer.status()).toBe(200);
  const quote = ((await answer.json()) as { quote: Quote }).quote;
  await sheet.getByLabel("Beløp du vil låne").fill("5000");
  await sheet.getByRole("button", { name: "Se pris" }).click();
  await expect(sheet.getByText("Hver måned").locator("xpath=following-sibling::*[1]")).toHaveText(
    quote.monthly_text,
  );
  await expect(sheet.getByText("Lånet koster").locator("xpath=following-sibling::*[1]")).toHaveText(
    quote.cost_text,
  );
  await checkEveryWidth(page);

  await sheet.getByRole("button", { name: "Ta lånet" }).click();
  await expect(sheet).toBeHidden();
  await expect(
    section.getByRole("heading", { level: 3, name: "Betal ned forbrukslånet" }),
  ).toBeVisible();
  await expect(section).toContainText(`\u22125${NBSP}000${NBSP}kr`);
  await expect(section.getByRole("button", { name: "Se hva et lån koster" })).toHaveCount(0);
  await checkEveryWidth(page);

  // A reload keeps the loan (the state is the server's).
  await page.reload();
  await expect(page.getByRole("region", { name: "Forbrukslån" })).toContainText(
    `\u22125${NBSP}000${NBSP}kr`,
  );
  expect(requests.offOrigin).toEqual([]);
});
