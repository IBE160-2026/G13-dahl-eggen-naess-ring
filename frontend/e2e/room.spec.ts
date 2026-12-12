// The room's layers as a browser draws them (Story 8.1, FR-34), in all three browsers
// against the compose stack. Vitest sees only the scene root's `--lag-*` variables, and
// jsdom resolves no `var()`, so this is where a layer group is seen to show and the used
// phone to turn grey. No seed user owns a belonging yet (Stories 8.2-8.6 add them), so
// the server's own view is fetched and its room's layers and text alternative are swapped
// on the way to the page; the scene image's name must end with the swapped alt (#289). The
// expected colours are read from the tokens on the page, so a token change doesn't turn
// the test red. The server's room and its texts are tested in the backend and gift.spec.ts.
import { expect, test, type Page } from "@playwright/test";

type Layer = { layer: string; state: string; picture: string };

const LOOK_HEADING = "Hvordan ser du ut?";
const GROUPS = ["moped", "hjelm", "lapp", "sprekk"];

function uniqueEmail(): string {
  return `e2e.room.${Date.now()}.${Math.random().toString(36).slice(2, 8)}@eksempel.no`;
}

/** A new player on the look step (surface 06), whose scene has the room. */
async function toLookStep(page: Page) {
  const signUp = await page.request.post("/api/account", {
    data: {
      email: uniqueEmail(),
      password: "riktig hest batteri",
      nickname: "Mak",
      stay_logged_in: false,
    },
  });
  expect(signUp.status()).toBe(204);
  await page.goto("/hjem");
  await page.getByRole("radio", { name: /Spare til noe stort/ }).check();
  await page.getByRole("button", { name: /Velg utseende/ }).click();
  await expect(page.getByRole("heading", { level: 1, name: LOOK_HEADING })).toBeFocused();
}

/** Reload with the server's view, its room's layers and alt replaced by `layers` and `alt`. */
async function showRoom(page: Page, layers: Layer[], alt: string) {
  await page.unroute("**/api/game");
  await page.route("**/api/game", async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    const response = await route.fetch();
    const body = await response.json();
    body.state.room = { ...body.state.room, layers, alt };
    await route.fulfill({ response, json: body });
  });
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: LOOK_HEADING })).toBeVisible();
}

const group = (page: Page, name: string) => page.locator(`[data-group$="-lag-${name}"]`);
const phone = (page: Page) => page.locator('[data-group$="-figur"] rect[fill="var(--sc-phone)"]');
const phoneShade = (page: Page) =>
  page.locator('[data-group$="-figur"] rect[fill="var(--sc-phone-shade)"]');
const sceneImage = (page: Page) => page.getByTestId("scene").getByRole("img");

/** A name that ends with `alt`: the scene's own alt comes first (`sceneAlt`). */
function endsWith(alt: string): RegExp {
  const escaped = alt.replace(/[.*+?^$()[\]{}|\\]/g, "\\$&");
  return new RegExp(`${escaped}$`);
}

/** The colour token `token` (`--sc-phone`) as the browser computes it, `rgb(…)`. */
function tokenColour(page: Page, token: string): Promise<string> {
  return page.evaluate((name) => {
    const probe = document.createElement("div");
    probe.style.color = `var(${name})`;
    document.body.append(probe);
    const colour = getComputedStyle(probe).color;
    probe.remove();
    return colour;
  }, token);
}

test("owned belongings and a cracked phone are drawn, and a used phone is grey with no crack", async ({
  page,
}) => {
  await toLookStep(page);

  // The server's room for a new life draws no belonging, and the phone is the whole one;
  // the image is named by the server's room alt.
  for (const name of GROUPS) {
    await expect(group(page, name)).toHaveCount(1);
    await expect(group(page, name)).toBeHidden();
  }
  await expect(phone(page)).toHaveCSS("fill", await tokenColour(page, "--sc-phone"));
  const served = await (await page.request.get("/api/game")).json();
  const servedAlt: string = served.state.room.alt;
  expect(servedAlt).not.toBe("");
  await expect(sceneImage(page)).toHaveAccessibleName(endsWith(servedAlt));

  // A moped (with the helmet), the car licence on the card, and a cracked phone.
  const owned = "Mopeden står utenfor vinduet. Førerkortet henger på speilet. Mobilen er sprukket.";
  await showRoom(
    page,
    [
      { layer: "moped", state: "owned", picture: "moped" },
      { layer: "licence", state: "car", picture: "card" },
      { layer: "phone", state: "cracked", picture: "phone_cracked" },
    ],
    owned,
  );
  for (const name of GROUPS) await expect(group(page, name)).toBeVisible();
  await expect(sceneImage(page)).toHaveAccessibleName(endsWith(owned));

  // A used phone wins over the crack (the engine picks `used` when both flags are set):
  // grey, with its own shade, and no crack.
  const used = "Det står ingen moped utenfor vinduet. Mobilen er en brukt, grå mobil.";
  await showRoom(
    page,
    [
      { layer: "moped", state: "none", picture: "none" },
      { layer: "licence", state: "none", picture: "none" },
      { layer: "phone", state: "used", picture: "phone_used" },
    ],
    used,
  );
  for (const name of GROUPS) await expect(group(page, name)).toBeHidden();
  await expect(sceneImage(page)).toHaveAccessibleName(endsWith(used));
  // The used phone's colours differ from the whole one's, so the swap is seen.
  const usedColour = await tokenColour(page, "--sc-phone-used");
  const usedShade = await tokenColour(page, "--sc-phone-used-shade");
  expect(usedColour).not.toBe(await tokenColour(page, "--sc-phone"));
  expect(usedShade).not.toBe(await tokenColour(page, "--sc-phone-shade"));
  await expect(phone(page)).toHaveCSS("fill", usedColour);
  await expect(phoneShade(page)).toHaveCSS(
    "fill",
    await tokenColour(page, "--sc-phone-used-shade"),
  );
});
