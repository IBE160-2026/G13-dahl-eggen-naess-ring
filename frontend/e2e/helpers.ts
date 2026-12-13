// Page-level checks shared by the e2e specs (AD-20, NFR-1, NFR-2, NFR-3), and the helpers
// that write game state behind the app's back (`copySeededLife`, #339;
// `prepareEvent`, Story 2.5; `prepareMessages`, Story 5.1).
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

export const WIDTHS = [320, 390, 900, 1280];
export const AXE_TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"];

/** Records every request to another origin (NFR-3) and every font request. */
export function watchRequests(page: Page, baseURL: string) {
  const origin = new URL(baseURL).origin;
  const offOrigin: string[] = [];
  const fonts: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.protocol === "data:" || url.protocol === "blob:") return;
    if (url.origin !== origin) offOrigin.push(request.url());
    else if (url.pathname.endsWith(".woff2")) fonts.push(url.pathname);
  });
  return { offOrigin, fonts };
}

/** Waits until React has hydrated the page's form. Until then a click submits it as a plain
 *  form and what was typed is lost, which a loaded machine hits (#200). React marks a
 *  hydrated element with its own `__reactProps$…` key. */
export async function waitForHydration(page: Page) {
  await page.waitForFunction(() => {
    const form = document.querySelector("form");
    return !!form && Object.keys(form).some((key) => key.startsWith("__reactProps$"));
  });
}

/** Waits until no animation runs, such as the sheet's 0.35 s fade from 40 % opacity. Axe
 *  measures what is painted, so mid-fade the sheet's text fails color-contrast. A click
 *  returns sooner than a keypress in WebKit, so a click-opened sheet is often still fading. */
export async function waitForAnimations(page: Page) {
  await page.waitForFunction(() =>
    document.getAnimations().every((animation) => animation.playState !== "running"),
  );
}

export async function expectNoHorizontalScroll(page: Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
}

/** Playwright's Firefox (build 1572) crashes the tab when an ARIA element reflection
 *  property such as `ariaLabelledByElements` is read from both the page's world and
 *  Playwright's isolated one, in either order (#256). Role queries read it in the isolated
 *  world, axe in the page's. This removes the properties from the page's world only, so
 *  axe falls back to the `aria-*` id attributes. That gives the same answer as long as
 *  every referenced id exists (a broken one is still reported) and the app never sets
 *  or reads the properties, which it doesn't. They stay gone until the next full page
 *  load. Playwright's role queries keep their own copy. Main frame only: the app has no
 *  iframes. */
async function dropAriaElementReflection(page: Page) {
  if (page.context().browser()?.browserType().name() !== "firefox") return;
  await page.evaluate(() => {
    for (const name of Object.getOwnPropertyNames(Element.prototype)) {
      if (/^aria\w+Elements?$/.test(name)) Reflect.deleteProperty(Element.prototype, name);
    }
  });
}

/** Axe measures what is painted, so it waits for every animation to end first. The toast
 *  drops in from 30 % opacity (Story 5.1), and WebKit often measured it mid-fade. */
export async function expectNoSeriousAxeFindings(page: Page) {
  await waitForAnimations(page);
  await dropAriaElementReflection(page);
  const results = await new AxeBuilder({ page }).withTags(AXE_TAGS).analyze();
  const serious = results.violations.filter(
    (v) => v.impact === "serious" || v.impact === "critical",
  );
  expect(serious.map((v) => `${v.id}: ${v.help}`)).toEqual([]);
}

/** The one polite live region (AD-19): no other element of ours announces. Next.js mounts its
 *  own route announcer (`#__next-route-announcer__`, assertive, in a shadow root) that the app
 *  can't configure; it is the only exception allowed here. */
export async function expectOneLiveRegion(page: Page) {
  const ours = page.locator(
    ':is([aria-live], [role="status"], [role="alert"]):not(#__next-route-announcer__)',
  );
  await expect(ours).toHaveCount(1);
  await expect(ours).toHaveAttribute("aria-live", "polite");
  const all = page.locator('[aria-live], [role="status"], [role="alert"]');
  expect(await all.count()).toBeLessThanOrEqual(2);
}

/** Gives the user with `email`, who has no life yet, a copy of the life of the seeded user
 *  `seeded` (README, «Testspillere»), such as `ci-hendelse`: the same state and versions,
 *  with its own playthrough id. The state is one the engine made by playing on the frozen
 *  `test-v1` content, so a content change in v1 can't move it, and no test or browser uses
 *  up the seeded user itself. `last_played_at` is now, so the recap gate doesn't show. The
 *  history (`action_log`) isn't copied. Fails first when the seeded life isn't the expected
 *  one (`expectFreshSeededLife`). psql in the compose stack's `db` container: set
 *  COMPOSE_PROJECT_NAME when the stack runs under another project name. */
export function copySeededLife(email: string, seeded: string): void {
  expectFreshSeededLife(seeded);
  const sql = `INSERT INTO playthroughs (id, user_id, status, current_month, state_version, seed,
      config_version, library_version, state_schema, last_played_at, state)
    SELECT new.id, u.id, p.status, p.current_month, p.state_version, p.seed,
      p.config_version, p.library_version, p.state_schema, now(),
      jsonb_set(p.state, '{core,playthrough_id}', to_jsonb(new.id::text), false)
    FROM playthroughs p
      JOIN users s ON s.id = p.user_id AND s.email = :'seeded_email'
      JOIN users u ON u.email = :'email'
      CROSS JOIN (SELECT gen_random_uuid() AS id) new;`;
  runPsql(sql, { email, seeded_email: `${seeded}@lifemode.test` }, "INSERT 0 1");
}

/** Where `dump-view-fixtures` writes each CI seed user's view; `test_seed.py` keeps it current. */
const SEED_VIEWS = join(__dirname, "../src/shared/test/fixtures/views");

/** Fails with the way out when the stack's seeded life `seeded` is missing, or differs from
 *  its committed view: someone played on as that user (a new `state_version`), or the engine
 *  changed after the life was seeded (another savings balance). */
function expectFreshSeededLife(seeded: string): void {
  const view = JSON.parse(readFileSync(join(SEED_VIEWS, `${seeded}.json`), "utf8")) as {
    state_version: number;
    bank: { accounts: { key: string; amount: number }[] };
  };
  const savings = view.bank.accounts.find((account) => account.key === "savings")?.amount;
  const sql = `SELECT p.state_version, p.state #>> '{ledger,savings,amount}'
    FROM playthroughs p JOIN users u ON u.id = p.user_id WHERE u.email = :'email';`;
  const found = psql(sql, { email: `${seeded}@lifemode.test` });
  const expected = `${view.state_version}|${savings}`;
  if (found === expected) return;
  const problem = found
    ? `has been played on, or is from an older engine (state_version|savings is ${found}, not ${expected})`
    : "has no life in this database";
  throw new Error(
    `The seeded user ${seeded}@lifemode.test ${problem}. Seed the lives again; this deletes ` +
      "EVERY life in the database, also your own: docker compose exec backend sh -c " +
      '"python -m app.cli clear-game-data && python -m app.cli seed" (README, «Testspillere»).',
  );
}

/** Stores `eventId` as the current month's event in the playthrough of the user with
 *  `email`, in AD-8's stored-item shape as the selection step (Story 2.6) stores a drawn
 *  one. For a test-only event of `test-v1` that the draw never picks, such as E-900 with
 *  asking family for help (Story 7.4, #463), on a copy of a seeded life: the playthrough
 *  must be on `test-v1`, which has the event. Every other test plays what `copySeededLife`
 *  (#339) gives, whose notes on psql hold here too. */
export function prepareEvent(email: string, eventId: string, version = 1): void {
  const sql = `UPDATE playthroughs p SET state = jsonb_set(p.state, '{selection}', jsonb_build_object(
      'month', (p.state->'core'->>'current_month')::int,
      'event', jsonb_build_object('source', 'library', 'id', :'event_id', 'version', :'version'::int)))
    FROM users u WHERE u.id = p.user_id AND u.email = :'email' AND p.status = 'active';`;
  runPsql(sql, { email, event_id: eventId, version: String(version) });
}

/** A message as the kernel's `messages` section stores it (Story 5.2): AD-8's stored-item
 *  shape, the month it arrived and the parameters its text needs. */
export type PreparedMessage = { id: string; month: number; params?: Record<string, string> };

/** Runs `sql` with psql in the compose stack's `db` container; the values go in as psql
 *  variables, never spliced into the SQL. Returns psql's answer: bare rows, or the tag. */
function psql(sql: string, variables: Record<string, string>): string {
  const args = ["compose", "exec", "-T", "db", "psql", "-U", "lifemode", "-d", "lifemode"];
  args.push("-At", "-v", "ON_ERROR_STOP=1");
  for (const [name, value] of Object.entries(variables)) args.push("-v", `${name}=${value}`);
  return execFileSync("docker", args, { encoding: "utf8", input: sql }).trim();
}

/** `psql` for a write: one row must change (`done` is psql's answer). */
function runPsql(sql: string, variables: Record<string, string>, done = "UPDATE 1"): void {
  expect(psql(sql, variables)).toBe(done);
}

/** Sets this calendar year's BSU deposits to `deposited` in the playthrough of the user
 *  with `email` (Story 3.2): how an e2e test reaches the year's cap without a 27 500 kr
 *  gift. psql in the compose stack's `db` container, as `copySeededLife`. */
export function setBsuDeposited(email: string, deposited: number): void {
  const sql = `UPDATE playthroughs p SET state = jsonb_set(p.state, '{money,bsu,deposited}',
      to_jsonb(:'deposited'::int))
    FROM users u WHERE u.id = p.user_id AND u.email = :'email' AND p.status = 'active';`;
  runPsql(sql, { email, deposited: String(deposited) });
}

/** Replaces the arrived messages (the kernel section `messages`, Story 5.2) in the
 *  playthrough of the user with `email`, and empties the carried ones: how an e2e test
 *  fixes which messages a month holds, whatever the selection step drew, or stores one the
 *  draw never picks, such as test-v1's invitation M-030 (#392). psql in the compose
 *  stack's `db` container, as `copySeededLife`. */
export function prepareMessages(email: string, messages: PreparedMessage[]): void {
  const stored = messages.map(({ id, month, params }) => ({
    source: "library",
    id,
    version: 1,
    month,
    params: params ?? {},
  }));
  const sql = `UPDATE playthroughs p SET state = jsonb_set(p.state, '{messages}',
      jsonb_build_object('arrived', :'messages'::jsonb, 'carried', '[]'::jsonb))
    FROM users u WHERE u.id = p.user_id AND u.email = :'email' AND p.status = 'active';`;
  runPsql(sql, { email, messages: JSON.stringify(stored) });
}
