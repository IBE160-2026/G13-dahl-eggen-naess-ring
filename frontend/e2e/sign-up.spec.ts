// Surface 02 «Lag bruker», /personvern and the landing on /hjem (spec 1.3; the life-goal gate since 2.2), in all three
// browsers against the compose stack. Each run uses fresh addresses. Every request comes from
// one network, so the specs sign up as few times as they can (60 an hour, FR-1).
import { expect, test, type Locator, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  waitForHydration,
  watchRequests,
  WIDTHS,
} from "./helpers";

function uniqueEmail(): string {
  return `e2e.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

/** A form field by its name. Not getByLabel: in Firefox, axe crashes the page when it runs
 *  after Playwright has resolved a label on a page with a `section[aria-labelledby]`
 *  (Playwright 1.65.1, Windows and Linux). The labels themselves are checked in Vitest. */
function field(page: Page, name: "email" | "password" | "nickname"): Locator {
  return page.locator(`input[name="${name}"]`);
}

async function fillForm(page: Page, email: string, password: string, nickname: string) {
  await field(page, "email").fill(email);
  await field(page, "password").fill(password);
  await field(page, "nickname").fill(nickname);
}

/** «Dette lagrer vi», found by its heading for the same reason. */
const privacyBox = (page: Page) =>
  page.locator("section").filter({ has: page.getByRole("heading", { name: "Dette lagrer vi" }) });

const checkHeading = (page: Page) =>
  page.getByRole("heading", { level: 1, name: "Sjekk at e-posten er riktig" });

test("a new player signs up, checks the address, and lands on /hjem logged in", async ({
  page,
  baseURL,
}) => {
  const requests = watchRequests(page, baseURL!);
  const email = uniqueEmail();
  await page.goto("/ny-bruker");
  await expect(page).toHaveTitle("Lag bruker · LifeMode");
  await waitForHydration(page);

  await fillForm(page, email, "riktig hest batteri", "Mak");
  await expect(page.getByText("Hei Mak! Konsert lørdag?")).toBeVisible();
  await page.getByRole("button", { name: "Fortsett" }).click();

  // The check step shows the address back; going back keeps every value (WCAG 3.3.7).
  await expect(checkHeading(page)).toBeFocused();
  await expect(page.getByText(email, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Endre e-post" }).click();
  await expect(field(page, "email")).toBeFocused();
  await expect(field(page, "email")).toHaveValue(email);
  await expect(field(page, "password")).toHaveValue("riktig hest batteri");
  await expect(field(page, "nickname")).toHaveValue("Mak");

  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(checkHeading(page)).toBeFocused();
  await page.getByRole("button", { name: "Lag bruker" }).click();

  await expect(page).toHaveURL(/\/hjem$/);
  await expect(page).toHaveTitle("Livsmål · LifeMode");
  await expect(page.getByRole("heading", { level: 1, name: /^Hei, / })).toBeVisible();

  await page.reload();
  await expect(page).toHaveURL(/\/hjem$/);
  await expect(page.getByRole("heading", { level: 1, name: /^Hei, / })).toBeVisible();

  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
  }
  expect(requests.offOrigin).toEqual([]);
});

test("invalid input shows every field error at once, with focus on the first", async ({ page }) => {
  await page.goto("/ny-bruker");
  await waitForHydration(page);
  // Passes the browser's own checks (required, type=email); the server refuses all three.
  await fillForm(page, "ola@eksempel", "kort123", "a");
  await page.getByRole("button", { name: "Fortsett" }).click();
  await page.getByRole("button", { name: "Lag bruker" }).click();

  const email = field(page, "email");
  await expect(email).toBeFocused();
  await expect(email).toHaveAttribute("aria-invalid", "true");
  await expect(field(page, "password")).toHaveAttribute("aria-invalid", "true");
  await expect(field(page, "nickname")).toHaveAttribute("aria-invalid", "true");
  await expect(page.getByText("Skriv en hel e-postadresse, som navn@eksempel.no.")).toBeVisible();
  await expect(page.getByText("Passordet må ha minst 8 tegn.")).toBeVisible();
  await expect(page.getByText("Kallenavnet må ha minst 2 tegn.")).toBeVisible();
  await expectNoSeriousAxeFindings(page);
});

test("an address in use comes back on the email field with both links", async ({
  page,
  request,
}) => {
  const email = uniqueEmail();
  const first = await request.post("/api/account", {
    data: { email, password: "riktig hest batteri", nickname: "Kari", stay_logged_in: false },
  });
  expect(first.status()).toBe(204);

  await page.goto("/ny-bruker");
  await waitForHydration(page);
  await fillForm(page, email.toUpperCase(), "et annet passord", "Mak");
  await page.getByRole("button", { name: "Fortsett" }).click();
  await page.getByRole("button", { name: "Lag bruker" }).click();

  const emailField = field(page, "email");
  await expect(emailField).toBeFocused();
  await expect(emailField).toHaveAttribute("aria-invalid", "true");
  await expect(page.getByRole("link", { name: "Logg inn", exact: true })).toHaveAttribute(
    "href",
    "/logg-inn",
  );
  await expect(page.getByRole("link", { name: "lag nytt passord" })).toHaveAttribute(
    "href",
    "/glemt-passord",
  );
  await expect(page).toHaveURL(/\/ny-bruker$/);
});

test("/hjem without a session goes to the login page (Story 1.4)", async ({ page }) => {
  await page.goto("/hjem");
  await expect(page).toHaveURL(/\/logg-inn\?utlogget=1$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Logg inn");
});

for (const width of WIDTHS) {
  test.describe(`the account pages at ${width}px`, () => {
    test.use({ viewport: { width, height: 800 } });

    test("/ny-bruker fits, passes axe and stays on this origin", async ({ page, baseURL }) => {
      const requests = watchRequests(page, baseURL!);
      await page.goto("/ny-bruker");
      await expect(page.getByRole("heading", { level: 1 })).toHaveText("Lag bruker");
      await expect(privacyBox(page)).toBeVisible();
      await expectNoHorizontalScroll(page);
      await expectOneLiveRegion(page);
      await expectNoSeriousAxeFindings(page);

      await waitForHydration(page);
      await fillForm(page, uniqueEmail(), "riktig hest batteri", "Mak");
      await page.getByRole("button", { name: "Fortsett" }).click();
      await expect(checkHeading(page)).toBeFocused();
      await expectNoHorizontalScroll(page);
      await expectNoSeriousAxeFindings(page);
      expect(requests.offOrigin).toEqual([]);
    });

    test("/personvern is static: it fits, passes axe and fetches nothing", async ({
      page,
      baseURL,
    }) => {
      const requests = watchRequests(page, baseURL!);
      const api: string[] = [];
      page.on("request", (request) => {
        if (new URL(request.url()).pathname.startsWith("/api")) api.push(request.url());
      });
      await page.goto("/personvern");
      await expect(page).toHaveTitle("Personvern · LifeMode");
      await expect(page.getByRole("heading", { level: 1 })).toHaveText("Personvern");
      await expectNoHorizontalScroll(page);
      await expectNoSeriousAxeFindings(page);
      await page.waitForLoadState("networkidle");
      expect(api).toEqual([]);
      expect(requests.offOrigin).toEqual([]);
    });
  });
}

test("a click before the page has loaded sends the form by POST, never in the address", async ({
  page,
}) => {
  // Block the page's scripts, so the form stays plain HTML, as on a slow machine before React
  // has hydrated it. A delay alone is a race: React can attach in time and take the click.
  await page.route("**/_next/static/chunks/**", (route) => route.abort());
  const forms = [
    {
      path: "/ny-bruker",
      button: "Fortsett",
      fields: { email: "ola@eksempel.no", password: "riktig hest batteri", nickname: "Mak" },
    },
    {
      path: "/logg-inn",
      button: "Logg inn",
      fields: { email: "ola@eksempel.no", password: "riktig hest batteri" },
    },
    { path: "/glemt-passord", button: "Send lenke", fields: { email: "ola@eksempel.no" } },
  ];
  for (const { path, button, fields } of forms) {
    await page.goto(path, { waitUntil: "commit" });
    for (const [name, value] of Object.entries(fields)) {
      await page.locator(`input[name="${name}"]`).fill(value);
    }
    // The click must really send the plain form, or the test proves nothing.
    const sent = page.waitForRequest(
      (request) => request.isNavigationRequest() && new URL(request.url()).pathname === path,
    );
    await page.getByRole("button", { name: button, exact: true }).click();
    const request = await sent;
    expect(request.method()).toBe("POST");
    expect(new URL(request.url()).search).toBe("");
    // The page comes back: the POST is answered with the page, and the form is shown again
    // at an address without a query.
    expect((await request.response())?.status()).toBe(200);
    await page.waitForURL((url) => url.pathname === path && url.search === "");
    await expect(page.getByRole("button", { name: button, exact: true })).toBeVisible();
  }
});
