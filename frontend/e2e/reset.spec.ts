// Surface 04 «Glemt passordet?» and surface 29 «Nytt passord» (spec 1.5), in all three
// browsers against the compose stack. Links come from the `[email:mock]` line in the backend
// log (as for the examiner) and from the team's CLI in the backend container (as in the
// playtest).
// Set COMPOSE_PROJECT_NAME when the stack runs under another project name.
import { execFileSync } from "node:child_process";
import { expect, test, type Browser, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  waitForHydration,
  watchRequests,
  WIDTHS,
} from "./helpers";

const FIRST_PASSWORD = "riktig hest batteri";
const NEW_PASSWORD = "nytt hest batteri 2";
const LOGGED_OUT_URL = /\/logg-inn\?utlogget=1$/;
const GONE =
  "Lenken virker ikke lenger. Den er brukt, for gammel eller byttet ut med en nyere lenke.";
const INCOMPLETE = "Lenken er ikke hel. Åpne lenken på nytt fra meldingen du fikk.";

test.describe.configure({ mode: "serial" });

let email = "";

test.beforeAll(async ({ request }) => {
  email = `e2e.reset.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
  const response = await request.post("/api/account", {
    data: { email, password: FIRST_PASSWORD, nickname: "Mak", stay_logged_in: false },
  });
  expect(response.status()).toBe(204);
});

/** A one-time link from `python -m app.cli reset-link` in the backend container. */
function cliLink(address: string): string {
  const out = execFileSync(
    "docker",
    ["compose", "exec", "-T", "backend", "python", "-m", "app.cli", "reset-link", address],
    { encoding: "utf8" },
  ).trim();
  expect(out).toMatch(/\/nytt-passord#token=[A-Za-z0-9_-]{43}$/);
  // The link names PUBLIC_BASE_URL; the tests may run against another address.
  return out.slice(out.indexOf("/nytt-passord"));
}

/** The path of the link in the newest `[email:mock]` line to `address` in the backend log,
 *  or null while there is none. The line is JSON, so its newlines are `\n` escapes. */
function mockLink(address: string): string | null {
  const log = execFileSync("docker", ["compose", "logs", "--no-color", "backend"], {
    encoding: "utf8",
    maxBuffer: 64 * 1024 * 1024,
  });
  const lines = log.split("\n").filter((line) => line.includes(`[email:mock] Til: ${address}\\n`));
  const match = lines.at(-1)?.match(/\/nytt-passord#token=[A-Za-z0-9_-]{43}/);
  return match ? match[0] : null;
}

/** A form field by its name, not its label (the Firefox axe crash noted in sign-up.spec). */
const field = (page: Page, name: "email" | "password") => page.locator(`input[name="${name}"]`);

async function newLoggedInPage(browser: Browser, password: string): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  const response = await page.request.post("/api/session", {
    data: { email, password, stay_logged_in: false },
  });
  expect(response.status()).toBe(204);
  return page;
}

async function savePassword(page: Page, path: string, password: string) {
  await page.goto(path);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Lag nytt passord");
  await field(page, "password").fill(password);
  await page.getByRole("button", { name: "Lagre passordet" }).click();
}

test("asking for a link gives the same «Sjekk e-posten din» answer", async ({ page }) => {
  for (const address of [email, `ingen.${email}`]) {
    await page.goto("/glemt-passord");
    await expect(page).toHaveTitle("Glemt passordet? · LifeMode");
    await waitForHydration(page);
    await field(page, "email").fill(address);
    await page.getByRole("button", { name: "Send lenke" }).click();
    const heading = page.getByRole("heading", { level: 1 });
    await expect(heading).toHaveText("Sjekk e-posten din");
    await expect(heading).toBeFocused();
    await expect(
      page.getByText("Har du bruker med denne e-posten, har vi sendt deg en lenke."),
    ).toBeVisible();
    await page.waitForLoadState("load");
    await expectNoSeriousAxeFindings(page);
  }
  await page.getByRole("link", { name: "Til innlogging" }).click();
  await expect(page).toHaveURL(/\/logg-inn$/);
});

test("a link sets a new password, lands on /hjem and logs every other browser out", async ({
  page,
  browser,
  browserName,
}) => {
  // Four browser contexts, three password hashes and an axe run: past 30 s in WebKit on a
  // slow machine, so WebKit gets the slow-test budget (3 × the timeout).
  test.slow(browserName === "webkit");
  const other = await newLoggedInPage(browser, FIRST_PASSWORD);
  await other.goto("/hjem");
  await expect(other.getByRole("heading", { level: 1, name: /^Hei, / })).toBeVisible();

  const link = cliLink(email);
  await page.goto(link);
  // The token leaves the address bar before anything else.
  await expect(page).toHaveURL(/\/nytt-passord$/);
  await expect(page).toHaveTitle("Nytt passord · LifeMode");
  await expect(field(page, "password")).toHaveAttribute("autocomplete", "new-password");
  await field(page, "password").fill(NEW_PASSWORD);
  await page.getByRole("button", { name: "Lagre passordet" }).click();
  await expect(page).toHaveURL(/\/hjem$/);
  await expect(page.getByRole("heading", { level: 1, name: /^Hei, / })).toBeVisible();

  await other.goto("/hjem");
  await expect(other).toHaveURL(LOGGED_OUT_URL);
  await other.context().close();

  // The new password logs in; the old one doesn't.
  const fresh = await (await browser.newContext()).newPage();
  for (const [password, status] of [
    [FIRST_PASSWORD, 401],
    [NEW_PASSWORD, 204],
  ] as const) {
    const response = await fresh.request.post("/api/session", {
      data: { email, password, stay_logged_in: false },
    });
    expect(response.status()).toBe(status);
  }
  await fresh.context().close();

  // The same link a second time: used.
  const again = await (await browser.newContext()).newPage();
  await savePassword(again, link, "et tredje passord 3");
  const gone = again.getByText(GONE);
  await expect(gone).toBeVisible();
  await expect(gone).toBeFocused();
  await expect(again.getByRole("link", { name: "Få en ny lenke" })).toHaveAttribute(
    "href",
    "/glemt-passord",
  );
  await expect(field(again, "password")).toHaveCount(0);
  await expectNoSeriousAxeFindings(again);
  await again.context().close();
});

test("a link from the [email:mock] log line sets a new password and lands on /hjem", async ({
  page,
  request,
}) => {
  const address = `e2e.mock.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
  const signUp = await request.post("/api/account", {
    data: { email: address, password: FIRST_PASSWORD, nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);

  await page.goto("/glemt-passord");
  await waitForHydration(page);
  await field(page, "email").fill(address);
  await page.getByRole("button", { name: "Send lenke" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Sjekk e-posten din");

  // The email is sent after the response, so wait for its log line.
  await expect.poll(() => mockLink(address)).not.toBeNull();
  await page.goto(mockLink(address)!);
  await expect(page).toHaveURL(/\/nytt-passord$/);
  await field(page, "password").fill(NEW_PASSWORD);
  await page.getByRole("button", { name: "Lagre passordet" }).click();
  await expect(page).toHaveURL(/\/hjem$/);
  await expect(page.getByRole("heading", { level: 1, name: /^Hei, / })).toBeVisible();
});

test("a link without a token says it is incomplete, with no field", async ({ page }) => {
  await page.goto("/nytt-passord");
  await expect(page.getByText(INCOMPLETE)).toBeVisible();
  await expect(field(page, "password")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Lagre passordet" })).toHaveCount(0);
  await expectNoSeriousAxeFindings(page);
});

test("/glemt-passord and /nytt-passord fit, pass axe and stay on this origin at every width", async ({
  page,
  baseURL,
}) => {
  const requests = watchRequests(page, baseURL!);
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    for (const path of ["/glemt-passord", "/nytt-passord#token=ikke-en-ekte-lenke"]) {
      await page.goto(path);
      await expect(page.getByRole("button")).toBeVisible();
      await page.waitForLoadState("load");
      await expectNoHorizontalScroll(page);
      await expectOneLiveRegion(page);
      await expectNoSeriousAxeFindings(page);
    }
  }
  expect(requests.offOrigin).toEqual([]);
});
