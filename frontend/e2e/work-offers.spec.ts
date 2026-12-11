// The employer's offers (spec 6.6), surface 16 and the offer's thread, in all three
// browsers against the compose stack. Sign up, pick a goal and a look, save the whole
// pengegave and close its result. Month 1 opens no job and no answer comes in it, so the
// test stores the state a request leaves (`prepareWork` and `prepareMessages`, psql as
// `prepareEvent`): the part-time job held at 10 t i uka, the boss's answer M-060 «Flere
// timer» open in January, and its message. The Jobb tab has its dot («Jobb, noe nytt»),
// /jobb locks «Spør om flere timer» with «Svar på tilbudet først.» and shows the offer
// under «Fra sjefen» with its terms, preview and «Tilbudet gjelder bare i januar.». The
// message's thread shows the same card. «Ja takk» there sends `answer_work_offer`: the
// status line reads «Du sa ja takk.» and has focus, the dot is gone, and /jobb's asking
// buttons are open again. Then the extra shifts: stored as from February, /jobb shows them
// in the job card with «Avslutt ekstravaktene»; ending them before they start removes them.
// /jobb with the offer is checked at every width with axe, for horizontal scroll and for
// the one live region.
import { execFileSync } from "node:child_process";
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  prepareMessages,
  watchRequests,
  WIDTHS,
} from "./helpers";

/** Merges `work` into the `work` section of the playthrough of the user with `email`
 *  (Story 6.6): how this test holds a job and an employer offer in month 1, which no job
 *  is open in and no answer comes in. psql in the compose stack's `db` container, as
 *  `prepareEvent` in `helpers.ts`; the values go in as psql variables. Kept in this file
 *  so the shared helpers stay as they are. */
function prepareWork(email: string, work: Record<string, unknown>): void {
  const sql = `UPDATE playthroughs p SET state = jsonb_set(p.state, '{work}',
      COALESCE(p.state->'work', '{}'::jsonb) || :'work'::jsonb)
    FROM users u WHERE u.id = p.user_id AND u.email = :'email' AND p.status = 'active';`;
  const args = ["compose", "exec", "-T", "db", "psql", "-U", "lifemode", "-d", "lifemode"];
  args.push("-v", "ON_ERROR_STOP=1", "-v", `email=${email}`, "-v", `work=${JSON.stringify(work)}`);
  const out = execFileSync("docker", args, { encoding: "utf8", input: sql }).trim();
  expect(out).toBe("UPDATE 1");
}

const JOB = { option: "part_time_job", weekly_hours: "10", start_month: 1, choice_seq: 1 };
const OFFER = { month: 1, kind: "hours", direction: "more", weekly_hours: "12", extra_hours: "2" };
const ANSWER = {
  id: "M-060",
  month: 1,
  params: { hours: "2 t", weekly: "12 t", start: "februar", months: "0 måneder" },
};
const SHIFTS = { start_month: 2, end_month: 4, hours: "2", offered_month: 1 };

function uniqueEmail(): string {
  return `e2e.work.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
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

function tabs(page: Page) {
  return page.getByRole("navigation", { name: "Hovedmeny" }).locator("visible=true");
}

/** Signs up, saves the whole gift and closes its result; returns the address. */
async function throughTheGift(page: Page): Promise<string> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toBeFocused();
  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem, januar" })).toBeFocused();
  return email;
}

test("an hours offer is answered in its thread, and extra shifts are ended", async ({
  page,
  baseURL,
}) => {
  watchRequests(page, baseURL!);
  await page.setViewportSize({ width: 390, height: 800 });
  const email = await throughTheGift(page);
  prepareWork(email, { jobs: [JOB], offers: [OFFER] });
  prepareMessages(email, [ANSWER]);

  await page.goto("/jobb");
  await expect(page.getByRole("heading", { level: 1, name: "Jobb" })).toBeVisible();
  await expect(tabs(page).getByRole("link", { name: "Jobb, noe nytt" })).toBeVisible();
  const more = page.getByRole("button", { name: "Spør om flere timer" });
  await expect(more).toHaveAttribute("aria-disabled", "true");
  await expect(more).toHaveAccessibleDescription("Svar på tilbudet først.");
  const employer = page.getByRole("region", { name: "Fra sjefen" });
  const card = employer.getByRole("region", { name: "Flere timer" });
  await expect(card).toContainText("12 t i uka fra februar");
  await expect(card).toContainText("2 t mer");
  await expect(card).toContainText("Tilbudet gjelder bare i januar.");
  await checkEveryWidth(page);

  // The same card in the message's thread; the answer is given there.
  await page.goto("/mobil/m1-0");
  const thread = page.getByRole("region", { name: "Flere timer" });
  await expect(thread).toBeVisible();
  await thread.getByRole("button", { name: "Ja takk" }).click();
  // «Du sa ja takk.» shows twice on the thread page (CI: strict mode), so check the focused one.
  await expect(page.locator(":focus")).toHaveText("Du sa ja takk.");
  await expect(thread.getByRole("button", { name: "Ja takk" })).toHaveCount(0);
  await expect(tabs(page).getByRole("link", { name: "Jobb", exact: true })).toBeVisible();

  await page.goto("/jobb");
  await expect(page.getByRole("button", { name: "Spør om flere timer" })).not.toHaveAttribute(
    "aria-disabled",
  );

  // Extra shifts from February, ended in January before they start: they are gone.
  prepareWork(email, { extra_shifts: [SHIFTS] });
  await page.reload();
  const end = page.getByRole("button", { name: "Avslutt ekstravaktene" });
  await expect(end).toBeVisible();
  await end.click();
  await expect(page.getByRole("button", { name: "Avslutt ekstravaktene" })).toHaveCount(0);
});
