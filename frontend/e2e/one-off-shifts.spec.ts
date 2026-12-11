// One-off shifts (spec 6.7), surfaces 16 and 15, in all three browsers against the compose
// stack. Sign up, pick a goal and a look, save the whole pengegave and close its result.
// Month 1 opens no job, so the test stores the state the month step leaves (`prepareWork`,
// psql as in work-offers.spec.ts): the part-time job held at 10 t i uka and one shift,
// «Varetelling» (6,5 t), offered in January. /jobb lists it under «Vakter du kan ta i
// januar» with «6,5 t · +887 kr lønn i februar» (6,5 t × 136,41 kr at 15) and «Til planen»,
// which opens /plan with the Jobb filter pressed. «Legg til» there sends `place_shift`: the
// first free evening shows Varetelling and has focus, and /jobb's row has the chip «I
// planen». /plan with the shift is checked at every width with axe, for horizontal scroll
// and for the one live region.
import { execFileSync } from "node:child_process";
import { expect, test, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  watchRequests,
  WIDTHS,
} from "./helpers";

/** Merges `work` into the `work` section of the playthrough of the user with `email`, as
 *  `prepareWork` in work-offers.spec.ts (kept in each file so the shared helpers stay as
 *  they are). */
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
const SHIFT = { month: 1, shift: "stocktaking", hours: "6.5" };
const META = "6,5 t · +887 kr lønn i februar";

function uniqueEmail(): string {
  return `e2e.shifts.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

async function checkEveryWidth(page: Page) {
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }
  await page.setViewportSize({ width: 1280, height: 800 });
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

test("a one-off shift goes from /jobb to an evening in the plan", async ({ page, baseURL }) => {
  watchRequests(page, baseURL!);
  // From 1100px the add list is beside the evenings.
  await page.setViewportSize({ width: 1280, height: 800 });
  const email = await throughTheGift(page);
  prepareWork(email, { jobs: [JOB], shift_offers: [SHIFT] });

  await page.goto("/jobb");
  await expect(page.getByRole("heading", { level: 1, name: "Jobb" })).toBeVisible();
  const shifts = page.getByRole("region", { name: "Vakter du kan ta i januar" });
  await expect(shifts).toContainText("Varetelling");
  await expect(shifts).toContainText(META);
  await shifts.getByRole("link", { name: "Til planen" }).click();

  await expect(page).toHaveURL(/\/plan#jobb$/);
  const list = page.getByRole("region", { name: "Legg til en aktivitet" });
  await expect(list.getByRole("button", { name: "Jobb" })).toHaveAttribute("aria-pressed", "true");
  await expect(list.getByRole("heading", { level: 3, name: "Varetelling" })).toBeVisible();
  await list.getByRole("button", { name: "Legg til", description: "Varetelling" }).click();
  const evening = page.getByRole("list", { name: "Kveldene" }).getByRole("listitem").first();
  await expect(evening).toContainText("Varetelling");
  await expect(evening).toBeFocused();
  await expect(list.getByText("Planlagt")).toBeVisible();
  await checkEveryWidth(page);

  await page.goto("/jobb");
  const placed = page.getByRole("region", { name: "Vakter du kan ta i januar" });
  await expect(placed.getByText("I planen")).toBeVisible();
  await expect(placed.getByRole("link", { name: "Til planen" })).toHaveCount(0);
});
