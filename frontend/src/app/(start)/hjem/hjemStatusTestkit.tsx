// The shared set-up of the HjemStatus tests (D6 in the Epic 4 retro, 2026-12-11): the
// client, router and live-region mocks, the reset after each test, and the helpers the
// four HjemStatus*.test.tsx files use. Importing it registers the mocks and the hooks in
// the importing test file, since Vitest evaluates it again for each file.
import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import { COMPLETED_VIEW, HUB, SETUP_VIEW } from "@/shared/test/fixtures/envelopes";

/** «Denne måneden» in a month with no wage or spending chip (Story 6.3, #276). */
export const NO_WAGE_SUMMARY = "Ingen lønn denne måneden.";
export const GIFT_HEADING = SETUP_VIEW.gift!.heading;
// «Sett alt på sparekontoen», with the drawn gift's amount from the view.
export const SAVE_ALL = SETUP_VIEW.gift!.options[0];
export const AVATAR_HEADING = "Hvordan ser du ut?";

export const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

// The client's game calls, numbered as the real ones are; getGame waits for an action and
// feeds the real store as the real one does.
export const getGameAnswer = vi.fn<() => Promise<GameApiResult>>();
export const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", async () => {
  const store = await import("@/shared/api/store");
  const sequenced = async (answer: Promise<GameApiResult>) => {
    const seq = store.nextSeq();
    return { ...(await answer), seq };
  };
  return {
    getGame: async (_signal?: AbortSignal, options: { raise?: boolean } = {}) => {
      // As the real one: a GET waits while an action is out.
      await store.actionSettled();
      const result = await sequenced(getGameAnswer());
      const raise = options.raise;
      if (result.kind === "ok" && store.acceptEnvelope(result.data, result.seq, undefined, raise)) {
        store.setChrome(null);
      }
      return result;
    },
    fetchGame: () => sequenced(getGameAnswer()),
    postAction: (body: GameRequest) => sequenced(postAction(body)),
  };
});

export const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

export const { HjemStatus } = await import("./HjemStatus");
export const { reset } = await import("@/shared/api/reset");
export const { acceptEnvelope, getSnapshot, nextSeq } = await import("@/shared/api/store");

export function gameChanged(state: PlayerView): GameApiResult {
  return {
    kind: "refused",
    status: 409,
    error: { code: "game_changed", message: "", state },
  };
}

export async function confirmGoal(): Promise<void> {
  const user = userEvent.setup();
  await screen.findByRole("heading", { level: 1, name: "Hei, Mak" });
  await user.click(screen.getByRole("radio", { name: /Spare til noe stort/ }));
  await user.click(screen.getByRole("button", { name: /Velg utseende/ }));
}

beforeEach(() => {
  document.title = "";
});

afterEach(() => {
  reset();
  replace.mockReset();
  getGameAnswer.mockReset();
  postAction.mockReset();
  announce.mockReset();
});

export async function expectHub(heading = HUB.heading): Promise<void> {
  const h1 = await screen.findByRole("heading", { level: 1, name: heading });
  expect(h1).toHaveFocus();
  expect(document.title).toBe("Hjem · LifeMode");
  expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
}

export const CTA = { name: /Fortsett til februar/ };

/** The wellbeing tile's (i) (Story 2.7). */
export const INFO = () => screen.getByRole("button", { name: "Hva er trivselsmålet?" });
/** Month 60's «Hva gikk pengene til?» (Story 3.3): ci-ferdig pays the bills from 18. Its
 *  savings paid them until they ran out (Story 3.4), so month 60 has no interest chip. */
export const SUMMARY = () => screen.getByRole("button", { name: "Hva gikk pengene til?" });
/** «Skjønner» on the screen's «Forenklet» note (Story 9.3): the CI lives have seen none. */
export const UNDERSTOOD = () => screen.getByRole("button", { name: "Skjønner" });
// A completed life whose view has no `year.ending`: the hub and its completed text show.
export const WITHOUT_ENDING: PlayerView = {
  ...COMPLETED_VIEW,
  year: { ...COMPLETED_VIEW.year!, ending: null },
};

/** The tabs (Hjem and Penger, in the rail and the tab bar) and «Meny» as the only other
 *  link, or `others`: the hub's timeline adds «Året» (Story 4.2). */
export function expectTabsAndMeny(others: string[] = ["Meny"]) {
  const navs = screen.getAllByRole("navigation", { name: "Hovedmeny" });
  expect(navs).toHaveLength(2);
  for (const nav of navs) {
    const labels = within(nav)
      .getAllByRole("link")
      .map((link) => link.textContent);
    expect(labels).toEqual(["Hjem", "Plan", "Mobil", "Jobb", "Penger"]);
  }
  // The scene's phone sticker (Story 5.1) and the pane's inbox rows (the month's messages
  // since Story 5.2) are checked on their own.
  const pane = screen.queryByRole("complementary", { name: "Mobilen" });
  const links = screen
    .getAllByRole("link")
    .filter(
      (link) =>
        !link.closest("nav") &&
        !link.closest("[data-testid=scene-stickers]") &&
        !pane?.contains(link),
    );
  expect(links.map((link) => link.textContent)).toEqual(others);
}
