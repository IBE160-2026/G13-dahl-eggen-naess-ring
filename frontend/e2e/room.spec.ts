// The room's layers as a browser draws them (Story 8.1, FR-34), in all three browsers
// against the compose stack. Vitest sees only the scene root's `--lag-*` variables, and
// jsdom resolves no `var()`, so this is where a layer group is seen to show and the used
// phone to turn grey. No seed user owns a belonging yet (Stories 8.2-8.6 add them), so
// the server's own view is fetched and only its room's layers are swapped on the way to
// the page. The server's room and its texts are tested in the backend and gift.spec.ts.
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

/** Reload with the server's view, its room's layers replaced by `layers`. */
async function showRoom(page: Page, layers: Layer[]) {
  await page.unroute("**/api/game");
  await page.route("**/api/game", async (route) => {
    if (route.request().method() !== "GET") return route.continue();
    const response = await route.fetch();
    const body = await response.json();
    body.state.room = { ...body.state.room, layers };
    await route.fulfill({ response, json: body });
  });
  await page.reload();
  await expect(page.getByRole("heading", { level: 1, name: LOOK_HEADING })).toBeVisible();
}

const group = (page: Page, name: string) => page.locator(`[data-group$="-lag-${name}"]`);
const phone = (page: Page) => page.locator('[data-group$="-figur"] rect[fill="var(--sc-phone)"]');
const phoneShade = (page: Page) =>
  page.locator('[data-group$="-figur"] rect[fill="var(--sc-phone-shade)"]');

test("owned belongings and a cracked phone are drawn, and a used phone is grey with no crack", async ({
  page,
}) => {
  await toLookStep(page);

  // The server's room for a new life draws no belonging, and the phone is the whole one.
  for (const name of GROUPS) {
    await expect(group(page, name)).toHaveCount(1);
    await expect(group(page, name)).toBeHidden();
  }
  await expect(phone(page)).toHaveCSS("fill", "rgb(255, 111, 89)");

  // A moped (with the helmet), the car licence on the card, and a cracked phone.
  await showRoom(page, [
    { layer: "moped", state: "owned", picture: "moped" },
    { layer: "licence", state: "car", picture: "card" },
    { layer: "phone", state: "cracked", picture: "phone_cracked" },
  ]);
  for (const name of GROUPS) await expect(group(page, name)).toBeVisible();

  // A used phone wins over the crack (the engine picks `used` when both flags are set):
  // grey, with its own shade, and no crack.
  await showRoom(page, [
    { layer: "moped", state: "none", picture: "none" },
    { layer: "licence", state: "none", picture: "none" },
    { layer: "phone", state: "used", picture: "phone_used" },
  ]);
  for (const name of GROUPS) await expect(group(page, name)).toBeHidden();
  await expect(phone(page)).toHaveCSS("fill", "rgb(92, 98, 112)");
  await expect(phoneShade(page)).toHaveCSS("fill", "rgb(62, 67, 78)");
});
