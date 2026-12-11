// Surface 25, the ending at 20 (Story 4.4-4.6, FR-41-FR-43), in all three browsers against
// the compose stack (D7 in the Epic 4 retro, #383): sign up, then get a copy of the seeded
// life `ci-ferdig` (`copySeededLife`, #339), which has played all 60 months on the frozen
// test content and is `completed`. /hjem shows the ending as a full-screen gate: the h1
// and its lead, the facts card (the goal, wellbeing with its pill, the debt), «Valgene som
// betydde mest» with one `<details>` per choice that opens to its line and tip, and one
// «Spill på nytt». The expected texts are read from the committed view of `ci-ferdig`
// (`dump-view-fixtures`, kept current by `test_seed.py`), so an engine change moves both.
// The screen is checked at every width with axe, for horizontal scroll and for the one live
// region. «Spill på nytt» only sets the page session's flag (Story 4.6): the start screens
// follow, nothing is sent, and the life stays `completed` until the life-goal screen starts
// a new one.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import {
  copySeededLife,
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

type Ending = {
  heading: string;
  lead: string;
  choices_heading: string;
  facts: { id: string; label: string; sub: string | null; text: string }[];
  choices: { title: string; amount_text: string; line: string; tip: string | null }[];
};

const ENDING = (
  JSON.parse(
    readFileSync(join(__dirname, "../src/shared/test/fixtures/views/ci-ferdig.json"), "utf8"),
  ) as { year: { ending: Ending } }
).year.ending;

function uniqueEmail(): string {
  return `e2e.ending.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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

/** Signs up and gets a copy of the finished seeded life. */
async function toTheEnding(page: Page): Promise<void> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  copySeededLife(email, "ci-ferdig");
}

test("the ending shows the facts and the choices that mattered, and «Spill på nytt» starts over", async ({
  page,
  baseURL,
  browserName,
}) => {
  // One screen at four widths with axe, with the choices opened: WebKit and Firefox get
  // the slow-test budget, as in event.spec.ts.
  test.slow(browserName !== "chromium");
  const requests = watchRequests(page, baseURL!);
  await page.setViewportSize({ width: 390, height: 800 });
  await toTheEnding(page);

  await page.goto("/hjem");
  await expect(page.getByRole("heading", { level: 1, name: ENDING.heading })).toBeFocused();
  await expect(page.getByText(ENDING.lead)).toBeVisible();
  // A full-screen gate: no tab bar.
  await expect(page.getByRole("navigation", { name: "Hovedmeny" })).toHaveCount(0);

  // The facts card: each fact's label, its line under it and its value, in one group, so a
  // label is tied to its own value.
  const facts = page.locator("dl > div");
  await expect(facts).toHaveCount(ENDING.facts.length);
  for (const [index, fact] of ENDING.facts.entries()) {
    const group = facts.nth(index);
    await expect(group.getByRole("term")).toContainText(fact.label);
    if (fact.sub) await expect(group.getByRole("term")).toContainText(fact.sub);
    await expect(group.getByRole("definition")).toHaveText(fact.text);
  }

  // «Valgene som betydde mest»: one closed `<details>` per choice, which opens to its line
  // and tip.
  expect(ENDING.choices.length).toBeGreaterThan(0);
  const section = page.getByRole("region", { name: ENDING.choices_heading });
  await expect(
    section.getByRole("heading", { level: 2, name: ENDING.choices_heading }),
  ).toBeVisible();
  const choices = section.locator("details");
  await expect(choices).toHaveCount(ENDING.choices.length);
  for (const [index, choice] of ENDING.choices.entries()) {
    const details = choices.nth(index);
    await expect(details).not.toHaveAttribute("open");
    await expect(details.locator("summary")).toContainText(choice.title);
    await expect(details.locator("summary")).toContainText(choice.amount_text);
    await details.locator("summary").click();
    await expect(details).toHaveAttribute("open");
    await expect(details.getByText(choice.line)).toBeVisible();
    if (choice.tip) await expect(details.getByText(choice.tip)).toBeVisible();
  }
  await checkEveryWidth(page);

  // One «Spill på nytt»: the start screens follow, and nothing is sent (no action, and the
  // life is still `completed`).
  const actions: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/game/actions")) actions.push(request.method());
  });
  const playAgain = page.getByRole("button", { name: "Spill på nytt" });
  await expect(playAgain).toHaveCount(1);
  await playAgain.click();
  await expect(page.getByRole("radio", { name: /Spare til noe stort/ })).toBeVisible();
  expect(actions).toEqual([]);
  const game = await page.request.get("/api/game");
  expect(game.status()).toBe(200);
  const { state } = (await game.json()) as { state: { status: string } };
  expect(state.status).toBe("completed");

  expect(requests.offOrigin).toEqual([]);
});
