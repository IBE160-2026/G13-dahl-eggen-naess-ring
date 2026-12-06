// Story 2.8 in all three browsers against the compose stack: a choice survives a lost
// response, offline locks the game without queuing anything, and a choice made on another
// device wins with a notice on this one. A lost response is made with `page.route`: the
// request reaches the server (`route.fetch()`), and the page gets a network failure
// (`route.abort()`). Offline is the browser context's own (`context.setOffline`). Two
// devices are two browser contexts logged in as the same user.
import { expect, test, type Browser, type Page } from "@playwright/test";
import {
  expectNoHorizontalScroll,
  expectNoSeriousAxeFindings,
  expectOneLiveRegion,
  prepareEvent,
  WIDTHS,
} from "./helpers";

const PASSWORD = "riktig hest batteri";
const OFFLINE = "Ingen nett. Du kan se, men ikke velge, før du er på nett igjen.";
const OTHER_DEVICE = "Spillet ble oppdatert på en annen enhet.";
const ACTIONS = "**/api/game/actions";

function uniqueEmail(): string {
  return `e2e.connection.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

/** Signs up and plays to the gift; returns the address. */
async function toTheGift(page: Page): Promise<string> {
  const email = uniqueEmail();
  const signUp = await page.request.post("/api/account", {
    data: { email, password: PASSWORD, nickname: "Mak", stay_logged_in: false },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hvordan ser du ut?" })).toBeFocused();
  await page.getByRole("button", { name: /Start som 15-åring/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toBeFocused();
  return email;
}

/** A second device: a new browser context logged in as the same user. */
async function anotherDevice(browser: Browser, email: string): Promise<Page> {
  const page = await (await browser.newContext()).newPage();
  const response = await page.request.post("/api/session", {
    data: { email, password: PASSWORD, stay_logged_in: false },
  });
  expect(response.status()).toBe(204);
  return page;
}

test("a lost gift response is retried with the same request_id and shows the player's own result", async ({
  page,
}) => {
  await toTheGift(page);
  const bodies: { request_id: string }[] = [];
  let lost = false;
  await page.route(ACTIONS, async (route) => {
    bodies.push(route.request().postDataJSON());
    if (!lost) {
      lost = true;
      // The server applies the choice; its answer never reaches the page.
      await route.fetch();
      await route.abort("failed");
      return;
    }
    // The retry is held a while, so the checks below of the bar and «Lagrer …» don't race
    // its answer on a slow runner.
    await new Promise((resolve) => setTimeout(resolve, 3000));
    await route.continue();
  });

  const option = page.getByRole("button", { name: /Sett alt på sparekontoen/ });
  await option.click();
  // The failure locks the game and shows the bar until the retry (sent 2 s later) answers.
  await expect(page.getByTestId("offline-bar")).toBeVisible();
  await expect(option).toHaveText(/Lagrer …|Prøver fortsatt …/);
  // The retry goes out at 2 s and is held 3 s: past the default 5 s expect timeout.
  await expect(
    page.getByRole("heading", { level: 1, name: "Du sparte hele pengegaven." }),
  ).toBeFocused({ timeout: 15_000 });
  await expect(page.getByTestId("offline-bar")).toHaveCount(0);

  expect(bodies).toHaveLength(2);
  expect(bodies[1]).toEqual(bodies[0]);
  // Applied once: one result in the month.
  const game = await page.request.get("/api/game");
  const { state } = await game.json();
  expect(state.results).toHaveLength(1);
});

test("offline: the bar shows, the screen stays readable, a tap sends nothing; online unlocks", async ({
  page,
  context,
  browserName,
}) => {
  // Four widths with axe while offline: WebKit gets the slow-test budget.
  test.slow(browserName === "webkit");
  await toTheGift(page);
  const sent: string[] = [];
  page.on("request", (request) => {
    if (request.method() === "POST" && new URL(request.url()).pathname === "/api/game/actions") {
      sent.push(request.url());
    }
  });

  await context.setOffline(true);
  const bar = page.getByTestId("offline-bar");
  await expect(bar.getByText(OFFLINE)).toBeVisible();
  // No action is out, so «Prøv igjen» sits in the bar.
  await expect(bar.getByRole("button", { name: "Prøv igjen" })).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toBeVisible();
  const option = page.getByRole("button", { name: /Spar halvparten/ });
  await expect(option).toHaveAttribute("aria-disabled", "true");
  await expect(option).toHaveAccessibleDescription(OFFLINE);
  await option.click({ force: true });
  await expect(option).not.toHaveText(/Lagrer/);
  expect(sent).toEqual([]);
  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 800 });
    await expectNoHorizontalScroll(page);
    await expectNoSeriousAxeFindings(page);
    await expectOneLiveRegion(page);
  }

  // The bar's «Prøv igjen» has focus when the bar goes: focus goes to the gate's h1 (#259).
  await bar.getByRole("button", { name: "Prøv igjen" }).focus();
  await context.setOffline(false);
  await expect(bar).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 1, name: /^Du har fått / })).toBeFocused();
  await expect(option).not.toHaveAttribute("aria-disabled");
  // Nothing was queued while offline.
  expect(sent).toEqual([]);
});

test("on two devices, B's event choice wins and A's tap shows the notice", async ({
  page,
  browser,
}) => {
  // A plays to the gift, saves the whole gift and closes its result; then E-004 is the
  // month's event (spec 2.5's helper) on both devices.
  const email = await toTheGift(page);
  await page.getByRole("button", { name: /Sett alt på sparekontoen/ }).click();
  await page.getByRole("button", { name: "Fortsett" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem" })).toBeFocused();
  prepareEvent(email, "E-004");
  await page.reload();
  const deviceB = await anotherDevice(browser, email);
  await deviceB.goto("/hjem");
  for (const device of [page, deviceB]) {
    await expect(device.getByRole("heading", { level: 1, name: "Hva gjør du?" })).toBeFocused();
  }

  await deviceB.getByRole("button", { name: /Leve med sprekkene/ }).click();
  await expect(
    deviceB.getByRole("heading", { level: 1, name: "Du lever med sprekkene." }),
  ).toBeFocused();

  // A still shows the event; its tap is refused, and the game B left is shown.
  await expect(page.getByRole("heading", { level: 1, name: "Hva gjør du?" })).toBeVisible();
  await page.getByRole("button", { name: /Leve med sprekkene/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Hjem" })).toBeFocused();
  await expect(page.getByText(OTHER_DEVICE, { exact: true })).toBeVisible();
  const game = await page.request.get("/api/game");
  const { state } = await game.json();
  expect(state.pending).toBe("none");
  expect(state.results.map((r: { heading: string }) => r.heading)).toContain(
    "Du lever med sprekkene.",
  );
  await deviceB.context().close();
});
