import { act, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import {
  FIGURES_CHANGED_MESSAGE,
  OFFLINE_MESSAGE,
  OTHER_DEVICE_MESSAGE,
  SAVED_LINE,
  STILL_TRYING_MESSAGE,
  TRANSPORT_MESSAGE,
} from "@/shared/api/messages";
import {
  APRIL_DONE_VIEW,
  APRIL_EVENT_VIEW,
  AVATAR_ENVELOPE,
  AVATAR_VIEW,
  COMPLETED_VIEW,
  EVENT_DONE_VIEW,
  EVENT_ENVELOPE,
  EVENT_RESULT_ENVELOPE,
  EVENT_RESULT_ID,
  EVENT_TITLE,
  EVENT_VIEW,
  FIRST_SUMMARY,
  HUB,
  HUB_VIEW,
  INTEREST_CHIP,
  LAST_MONTH_VIEW,
  LAST_SUMMARY,
  NONE_ENVELOPE,
  NONE_VIEW,
  QUIET_ENVELOPE,
  QUIET_VIEW,
  RESULT_ENVELOPE,
  NEW_COPY,
  NEW_COPY_2,
  ROOM_ALT,
  SETUP_ENVELOPE,
  SETUP_VIEW,
  YEAR_END,
  YEAR_END_VIEW,
  envelope,
  withNewRows,
  withSeenDisclosures,
} from "@/shared/test/fixtures/envelopes";

/** «Denne måneden» in a month with no wage or spending chip (Story 6.3, #276). */
const NO_WAGE_SUMMARY = "Ingen lønn denne måneden.";
const GIFT_HEADING = SETUP_VIEW.gift!.heading;
// «Sett alt på sparekontoen», with the drawn gift's amount from the view.
const SAVE_ALL = SETUP_VIEW.gift!.options[0];
const AVATAR_HEADING = "Hvordan ser du ut?";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

// The client's game calls, numbered as the real ones are; getGame waits for an action and
// feeds the real store as the real one does.
const getGameAnswer = vi.fn<() => Promise<GameApiResult>>();
const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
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

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { HjemStatus } = await import("./HjemStatus");
const { reset } = await import("@/shared/api/reset");
const { acceptEnvelope, getSnapshot, nextSeq } = await import("@/shared/api/store");

function gameChanged(state: PlayerView): GameApiResult {
  return {
    kind: "refused",
    status: 409,
    error: { code: "game_changed", message: "", state },
  };
}

async function confirmGoal(): Promise<void> {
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

async function expectHub(heading = HUB.heading): Promise<void> {
  const h1 = await screen.findByRole("heading", { level: 1, name: heading });
  expect(h1).toHaveFocus();
  expect(document.title).toBe("Hjem · LifeMode");
  expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
}

const CTA = { name: /Fortsett til februar/ };

/** The wellbeing tile's (i) (Story 2.7). */
const INFO = () => screen.getByRole("button", { name: "Hva er trivselsmålet?" });
/** Month 60's «Hva gikk pengene til?» (Story 3.3): ci-ferdig pays the bills from 18. Its
 *  savings paid them until they ran out (Story 3.4), so month 60 has no interest chip. */
const SUMMARY = () => screen.getByRole("button", { name: "Hva gikk pengene til?" });
/** «Skjønner» on the screen's «Forenklet» note (Story 9.3): the CI lives have seen none. */
const UNDERSTOOD = () => screen.getByRole("button", { name: "Skjønner" });
// A completed life whose view has no `year.ending`: the hub and its completed text show.
const WITHOUT_ENDING: PlayerView = {
  ...COMPLETED_VIEW,
  year: { ...COMPLETED_VIEW.year!, ending: null },
};

/** The tabs (Hjem and Penger, in the rail and the tab bar) and «Meny» as the only other
 *  link, or `others`: the hub's timeline adds «Året» (Story 4.2). */
function expectTabsAndMeny(others: string[] = ["Meny"]) {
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

describe("/hjem, the game root", () => {
  it("shows the hub: hidden h1, the timeline, the mirror, «Denne måneden» and one CTA", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    render(<HjemStatus />);
    await expectHub();
    expect(announce).not.toHaveBeenCalled();
    expect(screen.getByTestId("timeline")).not.toHaveAttribute("inert");
    expect(screen.getByText("Januar · 15 år · 2026")).toBeInTheDocument();
    const images = screen.getAllByRole("img");
    expect(images).toHaveLength(1);
    // The hub's mirror is the room too (FR-34, Story 8.1): the room's alt follows.
    expect(images[0]).toHaveAccessibleName(`${HUB.scene.alt} ${ROOM_ALT}`);
    expect(screen.getByTestId("scene-marker")).toHaveTextContent("Mak");
    // The hub's mirror wears the stored look.
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-4-hoodie)",
    );
    const month = screen.getByRole("region", { name: "Denne måneden" });
    // #257: January's sentence names the pengegave, the month's only choice.
    expect(month).toHaveTextContent(FIRST_SUMMARY);
    // One CTA; the wellbeing tile's (i) (Story 2.7) and the first «Forenklet» note's
    // «Skjønner» after «Denne måneden» (Story 9.3) are the only other buttons.
    expect(screen.getAllByRole("button")).toEqual([
      UNDERSTOOD(),
      INFO(),
      screen.getByRole("button", CTA),
    ]);
    // The scene's one sticker is the phone's (Story 5.1): «Mobil», with nothing new in
    // January. «Meny» and the timeline's «Året» (Story 4.2) are the only other links
    // outside the tabs.
    const sticker = within(screen.getByTestId("scene-stickers")).getByRole("link");
    expect(sticker).toHaveAccessibleName("Mobil");
    expect(sticker).toHaveAttribute("href", "/mobil");
    expectTabsAndMeny(["Meny", "Året"]);
    expect(screen.getByRole("link", { name: /^Året, / })).toHaveAttribute("href", "/aaret");
    // Free evenings are left (Story 6.1, UX-DR40): the Plan tab carries its dot.
    expect(screen.getAllByRole("link", { name: "Plan, noe nytt" })).toHaveLength(2);
  });

  it("«Denne måneden» says no wage was paid beside an interest chip (Story 6.3, issue 276)", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(QUIET_VIEW) });
    render(<HjemStatus />);
    await expectHub("Hjem, februar");
    const month = screen.getByRole("region", { name: "Denne måneden" });
    expect(QUIET_VIEW.hub!.summary).toBe(NO_WAGE_SUMMARY);
    expect(within(month).queryByText(FIRST_SUMMARY)).toBeNull();
    expect(within(month).getByText(NO_WAGE_SUMMARY)).toBeInTheDocument();
    expect(within(month).getByRole("button", { name: INTEREST_CHIP.text })).toBeInTheDocument();
  });

  it("«Denne måneden» has one sentence once April's event is chosen, not the old event one", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(APRIL_DONE_VIEW) });
    render(<HjemStatus />);
    await expectHub("Hjem, april");
    const month = screen.getByRole("region", { name: "Denne måneden" });
    expect(APRIL_DONE_VIEW.hub!.summary).toBe(NO_WAGE_SUMMARY);
    expect(within(month).getAllByText(NO_WAGE_SUMMARY)).toHaveLength(1);
    expect(month.querySelectorAll(":scope > p")).toHaveLength(1);
  });

  it("falls back to a plain «Hjem» when a start view comes without the start texts", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope({ ...NONE_VIEW, start: null }) });
    render(<HjemStatus />);
    await expectHub("Hjem");
    expect(screen.queryByRole("group", { name: "Livsmål" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("shows «Laster …», then the life-goal gate with title and focus, unannounced", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    render(<HjemStatus />);
    expect(screen.getByText("Laster …")).toBeInTheDocument();
    const heading = await screen.findByRole("heading", { level: 1, name: "Hei, Mak" });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Livsmål · LifeMode");
    expect(announce).not.toHaveBeenCalled();
    expect(getGameAnswer).toHaveBeenCalledOnce();
    // A full-screen gate: no tabs (Story 3.1).
    expect(screen.queryByRole("navigation")).toBeNull();
  });

  it("after a confirmed goal: focus on the look heading, the title, an announcement", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hei, Mak" });

    await user.click(screen.getByRole("radio", { name: /Spare til noe stort/ }));
    await user.click(screen.getByRole("button", { name: /Velg utseende/ }));
    expect(screen.getByRole("button", { name: "Lagrer …" })).toHaveFocus();

    await act(async () => answer({ kind: "ok", data: AVATAR_ENVELOPE }));
    const heading = await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Utseende · LifeMode");
    expect(announce).toHaveBeenLastCalledWith(AVATAR_HEADING);
    expect(screen.getByRole("group", { name: "Utseende" })).toBeInTheDocument();
    // A setup step is full screen: no tabs (AD-17).
    expect(screen.queryByRole("navigation")).toBeNull();
  });

  it("resumes on the look step with no recap, the goal not asked, «Blå genser» checked", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(AVATAR_VIEW) });
    render(<HjemStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING })).toHaveFocus();
    expect(document.title).toBe("Utseende · LifeMode");
    expect(announce).not.toHaveBeenCalled();
    expect(screen.queryByRole("group", { name: "Livsmål" })).toBeNull();
    expect(screen.getByRole("radio", { name: "Blå genser" })).toBeChecked();
    expect(screen.queryByTestId("timeline")).toBeNull();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    // The look's mirror shows the room too (Story 8.1).
    expect(screen.getByRole("img")).toHaveAccessibleName(
      `${AVATAR_VIEW.avatar!.scene.alt} ${ROOM_ALT}`,
    );
  });

  it("after a confirmed look: focus on the gift heading, the title, one announcement", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: AVATAR_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });

    await user.click(screen.getByRole("radio", { name: "Lilla genser" }));
    await user.click(screen.getByRole("button", { name: /Start som 15-åring/ }));
    expect(postAction.mock.calls[0][0]).toMatchObject({
      month: 1,
      action: { type: "avatar_choice", look: "look-4" },
    });
    expect(screen.getByRole("button", { name: "Lagrer …" })).toHaveFocus();

    await act(async () => answer({ kind: "ok", data: SETUP_ENVELOPE }));
    const heading = await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Pengegave · LifeMode");
    expect(announce).toHaveBeenLastCalledWith(GIFT_HEADING);
    expect(announce.mock.calls.filter(([m]) => m === GIFT_HEADING)).toHaveLength(1);
    expect(screen.getByText("Hva gjør du med pengegaven?")).toBeInTheDocument();
    expect(screen.queryByRole("navigation")).toBeNull();
    // The gift's mirror wears the stored look.
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-4-hoodie)",
    );
  });

  it.each([
    ["the look step without the looks", { ...AVATAR_VIEW, avatar: null }],
    ["the gift step without the gift", { ...SETUP_VIEW, gift: null }],
  ])("falls back to the hub for %s", async (_, view) => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(view) });
    render(<HjemStatus />);
    await expectHub();
    expect(screen.queryByRole("group", { name: "Utseende" })).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: GIFT_HEADING })).not.toBeInTheDocument();
  });

  it("goes straight to the gift for a started life: one image, options as buttons", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<HjemStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: GIFT_HEADING })).toHaveFocus();
    expect(announce).not.toHaveBeenCalled();
    const images = screen.getAllByRole("img");
    expect(images).toHaveLength(1);
    // The scene's own alt, then the room's (Story 8.1).
    expect(images[0]).toHaveAccessibleName(`Speilet: Mak har fått en pengegave. ${ROOM_ALT}`);
    expect(screen.getAllByRole("button")).toHaveLength(4);
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(
      screen.getByRole("button", {
        name: (name) => name.includes(SAVE_ALL.text) && name.includes(SAVE_ALL.amount_text),
      }),
    ).toBeInTheDocument();
    // The timeline is inert: nothing in it is focusable, and «Meny» is the only link.
    expect(screen.getByTestId("timeline")).toHaveAttribute("inert");
    expect(screen.getAllByRole("link")).toHaveLength(1);
  });

  it("a choice: one request on a double tap, «Lagrer …», then the result with focus", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });

    const half = screen.getByRole("button", { name: /Spar halvparten/ });
    await user.click(half);
    await user.click(half);
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      month: 1,
      action: { type: "gift_choice", option: 1 },
    });
    expect(half).toHaveTextContent("Lagrer …");
    expect(half).toHaveFocus();
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    // Only the chosen option reads «Lagrer …»; the others keep their amount.
    expect(screen.getByRole("button", { name: /Sett alt på sparekontoen/ }).textContent).toContain(
      SAVE_ALL.amount_text,
    );
    expect(screen.getAllByText("Lagrer …")).toHaveLength(1);

    // No render shows the hub between the choice and the result: no node holding the
    // hub's line is ever added, also not one that the next render removes again.
    const hubSeen = vi.fn();
    const look = (records: MutationRecord[]) => {
      for (const record of records) {
        for (const node of record.addedNodes) {
          if (node.textContent?.includes(FIRST_SUMMARY)) hubSeen();
        }
      }
    };
    const observer = new MutationObserver(look);
    observer.observe(document.body, { childList: true, subtree: true });
    await act(async () => answer({ kind: "ok", data: RESULT_ENVELOPE }));
    look(observer.takeRecords());
    observer.disconnect();
    const heading = await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Du sparte halvparten. · LifeMode");
    expect(announce).toHaveBeenLastCalledWith("Du sparte halvparten.");
    expect(announce.mock.calls.filter(([m]) => m === "Du sparte halvparten.")).toHaveLength(1);
    expect(hubSeen).not.toHaveBeenCalled();
    expect(screen.queryByText(FIRST_SUMMARY)).toBeNull();
    const changes = screen.getByRole("list", { name: "Hva endret seg" });
    expect(changes.querySelectorAll("li")).toHaveLength(3);
    // The result's mirror wears the view's look.
    expect(screen.getByTestId("scene").style.getPropertyValue("--sc-hoodie")).toBe(
      "var(--sc-look-4-hoodie)",
    );
    // «Hvorfor?» opens the view's explanation of this result in place (Story 9.1).
    const why = screen.getByRole("button", { name: "Hvorfor?" });
    await user.click(why);
    expect(why).toHaveAttribute("aria-expanded", "true");
    expect(why).toHaveFocus();
    const panel = document.getElementById(why.getAttribute("aria-controls")!)!;
    expect(panel).toHaveTextContent(HUB_VIEW.explain!.results[0].lines[0].text);

    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    await expectHub();
    expect(announce).toHaveBeenLastCalledWith(HUB.heading);
  });

  it("a refusal on the gift shows the server's message under the options", async () => {
    const message = "Det valget finnes ikke her. Velg et av alternativene du ser.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "invalid_option", message, state: SETUP_VIEW },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: GIFT_HEADING })).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(message);
  });

  it("a choice already made elsewhere lands on the hub with the other-device line", async () => {
    const message = "Du har allerede valgt her.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "already_chosen", message, state: HUB_VIEW },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    expect(await screen.findByRole("heading", { level: 1, name: HUB.heading })).toHaveFocus();
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(screen.queryByText(message)).toBeNull();
  });

  it("a 401 on the gift choice resets the client and goes to the login page", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "" },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
    expect(getSnapshot().envelope).toBeNull();
  });

  it("opens the month's event: focus on «Hva gjør du?», the event's title, unannounced", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: EVENT_ENVELOPE });
    render(<HjemStatus />);
    expect(await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" })).toHaveFocus();
    expect(document.title).toBe(`${EVENT_TITLE} · LifeMode`);
    expect(announce).not.toHaveBeenCalled();
    expect(screen.getByTestId("scene")).toHaveAttribute("data-dim", "true");
    // Since Story 3.4 savings pay for the repair (ci-hendelse holds 9 569 kr there), so it
    // is pickable with no «Mangler».
    expect(
      screen.getByRole("button", { name: /Reparere skjermen nå/ }),
    ).not.toHaveAccessibleDescription();
    // The bank stays reachable under the event gate (Story 3.1).
    expectTabsAndMeny();
  });

  it("an option the current account and savings can't cover says what it lacks", async () => {
    // The engine locks it and writes «Mangler …» (FR-45); the client only shows it.
    const missing = "Mangler 1 500 kr";
    const event = EVENT_VIEW.event!;
    const locked = {
      ...EVENT_VIEW,
      event: {
        ...event,
        options: event.options.map((option) =>
          option.option === 0 ? { ...option, locked: true, missing_text: missing } : option,
        ),
      },
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(locked) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    const repair = screen.getByRole("button", { name: /Reparere skjermen nå/ });
    expect(repair).toHaveAccessibleDescription(missing);
    expect(repair).toHaveAttribute("aria-disabled", "true");
  });

  it("closes the gift's result first, then shows the event with focus and one announcement", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    // The gift's answer names its result, and an event is already stored with it. Month 1
    // never draws one, so the seeded April event view gets the gift's result here.
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(
        { ...EVENT_VIEW, results: HUB_VIEW.results },
        { result: { result_id: HUB_VIEW.results[0].id, replayed: false } },
      ),
    });
    render(<HjemStatus />);
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." }),
    ).toHaveFocus();
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" })).toHaveFocus();
    expect(document.title).toBe(`${EVENT_TITLE} · LifeMode`);
    expect(announce).toHaveBeenLastCalledWith("Hva gjør du?");
    expect(announce.mock.calls.filter(([m]) => m === "Hva gjør du?")).toHaveLength(1);
  });

  it("an event choice: one request on a double tap, «Lagrer …», then its result, then the hub", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: EVENT_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });

    const live = screen.getByRole("button", { name: /Leve med sprekkene/ });
    await user.click(live);
    await user.click(live);
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      month: EVENT_VIEW.calendar!.month,
      action: { type: "event_choice", option: 1 },
    });
    expect(live).toHaveTextContent("Lagrer …");
    expect(live).toHaveFocus();
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    expect(screen.getAllByText("Lagrer …")).toHaveLength(1);

    await act(async () => answer({ kind: "ok", data: EVENT_RESULT_ENVELOPE }));
    const heading = await screen.findByRole("heading", {
      level: 1,
      name: "Du lever med sprekkene.",
    });
    expect(heading).toHaveFocus();
    expect(document.title).toBe("Du lever med sprekkene. · LifeMode");
    expect(announce).toHaveBeenLastCalledWith("Du lever med sprekkene.");
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    await expectHub(EVENT_DONE_VIEW.hub!.heading);
  });

  it("a follow-up's gate and its result show the engine's «Tidligere valg» note (Story 9.2)", async () => {
    const user = userEvent.setup();
    const note = { label: "Tidligere valg", text: "Du valgte «Låne Jonas pengene» i mai." };
    const read = "Tidligere valg: Du valgte «Låne Jonas pengene» i mai.";
    const event = EVENT_VIEW.event!;
    const gate: PlayerView = {
      ...EVENT_VIEW,
      explain: { ...EVENT_VIEW.explain!, event: { event_id: event.event_id, earlier: note } },
    };
    const done: PlayerView = {
      ...EVENT_DONE_VIEW,
      explain: {
        ...EVENT_DONE_VIEW.explain!,
        results: EVENT_DONE_VIEW.explain!.results.map((entry) =>
          entry.result_id === EVENT_RESULT_ID ? { ...entry, earlier: note } : entry,
        ),
      },
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(gate) });
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(done, { result: { result_id: EVENT_RESULT_ID, replayed: false } }),
    });
    const { container } = render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    const notes = () => [...container.querySelectorAll("[data-note='past-choice']")];
    expect(notes().map((item) => item.textContent)).toEqual([read]);
    // Shown with the screen, never announced.
    expect(announce).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: /Leve med sprekkene/ }));
    await screen.findByRole("heading", { level: 1, name: "Du lever med sprekkene." });
    expect(notes().map((item) => item.textContent)).toEqual([read]);
    expect(announce.mock.calls.flat()).not.toContain(read);
  });

  it("a drawn event and its result show no «Tidligere valg» note", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: EVENT_ENVELOPE });
    const { container } = render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    expect(container.querySelector("[data-note='past-choice']")).toBeNull();
  });

  it("fills the event's and the result's scenes with the view's room (Story 8.1)", async () => {
    const user = userEvent.setup();
    const owned = { layer: "moped", state: "owned", picture: "moped" };
    const room = EVENT_VIEW.room!;
    // The dumped room in its default states, with only the moped swapped to «owned».
    const noMoped = "Det står ingen moped utenfor vinduet.";
    expect(room.alt).toContain(noMoped);
    const ownedAlt = room.alt.replace(
      noMoped,
      "Mopeden står utenfor vinduet, og hjelmen ligger på esken.",
    );
    const eventView: PlayerView = {
      ...EVENT_VIEW,
      room: {
        ...room,
        layers: room.layers.map((l) => (l.layer === "moped" ? owned : l)),
        alt: ownedAlt,
      },
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(eventView) });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    expect(screen.getByTestId("scene").style.getPropertyValue("--lag-moped")).toBe("inline");
    expect(screen.getByRole("img")).toHaveAccessibleName(`Speilet: Mak tenker seg om. ${ownedAlt}`);

    // The choice cracked the phone: the room's line ends the outcome list, and the
    // result's alt names the change first.
    const cracked = "Mobilen er sprukket nå.";
    // The dumped room after the choice, with only the phone swapped to «cracked».
    const doneRoom = EVENT_DONE_VIEW.room!;
    expect(doneRoom.alt).toContain("Mobilen er hel.");
    const crackedRoomAlt = doneRoom.alt.replace("Mobilen er hel.", "Mobilen er sprukket.");
    const crackedAlt = `${cracked} ${crackedRoomAlt}`;
    const done: PlayerView = {
      ...EVENT_DONE_VIEW,
      room: {
        layers: doneRoom.layers.map((l) =>
          l.layer === "phone" ? { layer: "phone", state: "cracked", picture: "phone_cracked" } : l,
        ),
        alt: crackedRoomAlt,
        results: [
          {
            result_id: EVENT_RESULT_ID,
            outcomes: [{ direction: "same", text: cracked }],
            alt: crackedAlt,
          },
        ],
      },
    };
    await user.click(screen.getByRole("button", { name: /Leve med sprekkene/ }));
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(done, { result: { result_id: EVENT_RESULT_ID, replayed: false } }),
      }),
    );
    await screen.findByRole("heading", { level: 1, name: "Du lever med sprekkene." });
    expect(screen.getByRole("img")).toHaveAccessibleName(
      `Speilbildet smiler: Sprukket. ${crackedAlt}`,
    );
    expect(screen.getByTestId("scene").style.getPropertyValue("--lag-sprekk")).toBe("inline");
    const items = within(screen.getByRole("list", { name: "Hva endret seg" })).getAllByRole(
      "listitem",
    );
    expect(items.at(-1)).toHaveTextContent(cracked);
  });

  it("a purchase on the card ends the result's outcome list with the card's line (Story 7.2)", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(EVENT_VIEW) });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    const onCard = "Betalt med kortet.";
    // Only the card's results matter here; the rest of the card part is the bank's.
    const card = {
      results: [{ result_id: EVENT_RESULT_ID, outcomes: [{ direction: "same", text: onCard }] }],
    } as unknown as NonNullable<NonNullable<PlayerView["credit"]>["card"]>;
    const done: PlayerView = {
      ...EVENT_DONE_VIEW,
      credit: { ...EVENT_DONE_VIEW.credit!, card },
    };
    await user.click(screen.getByRole("button", { name: /Leve med sprekkene/ }));
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(done, { result: { result_id: EVENT_RESULT_ID, replayed: false } }),
      }),
    );
    await screen.findByRole("heading", { level: 1, name: "Du lever med sprekkene." });
    const items = within(screen.getByRole("list", { name: "Hva endret seg" })).getAllByRole(
      "listitem",
    );
    expect(items.at(-1)).toHaveTextContent(onCard);
  });

  it("the card warning is the month's event: its heading is the title, and the answer leads to the hub (Story 7.6)", async () => {
    const user = userEvent.setup();
    // Only the warning matters here; the rest of the card part is the bank's.
    const warning = {
      reason: "couldnt",
      heading: "Du kunne ikke betale hele kortregningen",
      teaching: "Det som står igjen på kortet, får renter hver måned til det er betalt.",
      rows: [{ key: "interest", label: "Rente denne måneden", value: "113 kr", info: false }],
      info: { label: "Hva er det minste?", title: "Det minste", text: "Det laveste beløpet." },
      options: [{ option: "nothing", text: "Ikke gjør noe nå", sub: null }],
      scene_alt: "Speilet: Mak tenker seg om.",
      marker: "Mak",
    };
    const card = { warning } as unknown as NonNullable<NonNullable<PlayerView["credit"]>["card"]>;
    const warned: PlayerView = {
      ...QUIET_VIEW,
      pending: "event",
      event: null,
      credit: { offer: null, card },
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(warned) });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    const h1 = await screen.findByRole("heading", { level: 1, name: warning.heading });
    expect(h1).toHaveFocus();
    expect(document.title).toBe(`${warning.heading} · LifeMode`);
    // Hjem's tabs stay (the bank is reachable), as on the event gate.
    expect(screen.getAllByRole("link", { name: /Penger/ }).length).toBeGreaterThan(0);
    await user.click(screen.getByRole("button", { name: /Ikke gjør noe nå/ }));
    expect(postAction.mock.calls[0][0].action).toEqual({
      type: "answer_card_warning",
      option: "nothing",
    });
    await act(async () => answer({ kind: "ok", data: envelope(QUIET_VIEW) }));
    await expectHub(QUIET_VIEW.hub!.heading);
  });

  it("a refusal on the event shows the server's message under the options", async () => {
    const message = "Det valget finnes ikke her. Velg et av alternativene du ser.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: EVENT_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "invalid_option", message, state: EVENT_VIEW },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Leve med sprekkene/ }));
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Hva gjør du?" })).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(message);
  });

  it("a reload after the event choice shows the hub, no result gate", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(EVENT_DONE_VIEW) });
    render(<HjemStatus />);
    await expectHub(EVENT_DONE_VIEW.hub!.heading);
  });

  it("a reload after the choice shows no result gate", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    render(<HjemStatus />);
    await expectHub();
  });

  it("a 409 for newer figures keeps the start gate and shows the figures line", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    const newer = { ...NONE_VIEW, start: { ...NONE_VIEW.start!, library_version: "v2" } };
    postAction.mockResolvedValue(gameChanged(newer));
    render(<HjemStatus />);
    await confirmGoal();

    expect(await screen.findByText(FIGURES_CHANGED_MESSAGE)).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "Hei, Mak" })).toBeInTheDocument();
    expect(getSnapshot().envelope?.state.start?.library_version).toBe("v2");
    expect(announce).toHaveBeenLastCalledWith(FIGURES_CHANGED_MESSAGE);
  });

  it("a 409 naming a life started elsewhere shows the look step with the device line", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: NONE_ENVELOPE });
    postAction.mockResolvedValue(gameChanged(AVATAR_VIEW));
    render(<HjemStatus />);
    await confirmGoal();

    const heading = await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING });
    expect(heading).toHaveFocus();
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(`${AVATAR_HEADING}. ${OTHER_DEVICE_MESSAGE}`);
  });

  it("a gift sent before the look shows the look step with the other-device line", async () => {
    // Another tab still showed the gift while this game is on the look step. The server's
    // view is the current one, so its state_version is the newer.
    const message = "Det steget er ikke åpent ennå.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "wrong_step", message, state: { ...AVATAR_VIEW, state_version: 4 } },
    });
    render(<HjemStatus />);
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    expect(await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING })).toHaveFocus();
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(screen.queryByText(message)).toBeNull();
  });

  it("resets the client and goes to the login page with ?utlogget=1 on a 401", async () => {
    // A store left over from earlier in the page session; it must be gone before routing.
    acceptEnvelope(SETUP_ENVELOPE, nextSeq());
    let envelopeAtRoute: unknown = "not routed";
    replace.mockImplementation(() => (envelopeAtRoute = getSnapshot().envelope));
    getGameAnswer.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "", state: null },
    });
    render(<HjemStatus />);
    await vi.waitFor(() => expect(replace).toHaveBeenCalledExactlyOnceWith("/logg-inn?utlogget=1"));
    expect(envelopeAtRoute).toBeNull();
    expect(getSnapshot().envelope).toBeNull();
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
  });

  it("shows the server's message on a refusal other than 401, and stays", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "refused",
      status: 404,
      error: { code: "not_found", message: "Fant ikke siden.", state: null },
    });
    render(<HjemStatus />);
    expect(await screen.findByText("Fant ikke siden.")).toBeInTheDocument();
    expect(replace).not.toHaveBeenCalled();
  });

  // --- the hub's CTA (Story 2.6) ---------------------------------------------------------

  it("the CTA sends one continue with the plan version; «Lagrer …» keeps focus", async () => {
    const user = userEvent.setup();
    // A plan version other than 0, so a hardcoded value would fail (Story 6.1 raises it).
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope({ ...HUB_VIEW, plan_version: 3 }),
    });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    render(<HjemStatus />);
    await expectHub();

    const cta = screen.getByRole("button", CTA);
    await user.click(cta);
    await user.click(cta);
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      playthrough_id: HUB_VIEW.playthrough_id,
      month: 1,
      action: { type: "continue", plan_version: 3 },
    });
    expect(cta).toHaveTextContent("Lagrer …");
    expect(cta).toHaveAttribute("aria-disabled", "true");
    expect(cta).toHaveFocus();
    await act(async () => answer({ kind: "ok", data: QUIET_ENVELOPE }));
  });

  it("a quiet continue opens the next month's hub: focus on its h1, one announcement", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    // February with no new message (the seeded one has a drawn message since Story 5.2,
    // which adds its sentence: the next test).
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(withNewRows(QUIET_VIEW, []), { result: { result_id: null, replayed: false } }),
    });
    render(<HjemStatus />);
    await expectHub();

    await user.click(screen.getByRole("button", CTA));
    await expectHub("Hjem, februar");
    expect(announce).toHaveBeenLastCalledWith("Hjem, februar");
    expect(announce.mock.calls.filter(([m]) => m === "Hjem, februar")).toHaveLength(1);
    expect(screen.getByText("Februar · 15 år · 2026")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Fortsett til mars/ })).toBeInTheDocument();
    // Continue names no result: no result gate.
    expect(screen.queryByRole("list", { name: "Hva endret seg" })).toBeNull();
  });

  it("a continue to a month with new messages announces the sentence with the hub, once", async () => {
    // Story 5.1 (UX-DR18): one write to the live region, the hub's heading and then
    // «Ny melding fra X, og N til.»; the toast never announces on its own.
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    const february = withNewRows(QUIET_VIEW, [NEW_COPY, NEW_COPY_2]);
    postAction.mockResolvedValue({ kind: "ok", data: envelope(february) });
    render(<HjemStatus />);
    await expectHub();
    expect(announce).not.toHaveBeenCalled();

    await user.click(screen.getByRole("button", CTA));
    await expectHub("Hjem, februar");
    const sentence = `Ny melding fra ${NEW_COPY.sender_name}, og 1 til.`;
    // «Lagrer …» while the continue saves, then the hub's one announcement.
    expect(announce.mock.calls.filter(([m]) => String(m).includes("Ny melding"))).toHaveLength(1);
    expect(announce).toHaveBeenLastCalledWith(`Hjem, februar. ${sentence}`);
    expect(screen.getByTestId("message-toast")).toHaveTextContent("og 1 til");
    for (const nav of screen.getAllByRole("navigation", { name: "Hovedmeny" })) {
      expect(within(nav).getByRole("link", { name: "Mobil, 2 nye" })).toBeInTheDocument();
    }
    // From 1100px the pane holds the inbox (hidden below by CSS).
    expect(
      within(screen.getByRole("complementary", { name: "Mobilen" })).getAllByRole("link"),
    ).toHaveLength(2);
  });

  it("a first load with new messages announces nothing", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(withNewRows(QUIET_VIEW, [NEW_COPY])),
    });
    render(<HjemStatus />);
    await expectHub("Hjem, februar");
    expect(screen.getByTestId("message-toast")).toBeInTheDocument();
    expect(announce).not.toHaveBeenCalled();
  });

  it("an active continue opens the drawn event with focus and the event's title", async () => {
    const user = userEvent.setup();
    const march = {
      ...QUIET_VIEW,
      calendar: { ...QUIET_VIEW.calendar!, month: 3, calendar_month: 3, month_name: "Mars" },
      hub: { ...HUB, heading: "Hjem, mars", continue_label: "Fortsett til april" },
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(march) });
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(APRIL_EVENT_VIEW, { result: { result_id: null, replayed: false } }),
    });
    render(<HjemStatus />);
    await expectHub("Hjem, mars");

    await user.click(screen.getByRole("button", { name: /Fortsett til april/ }));
    expect(postAction.mock.calls[0][0]).toMatchObject({ month: 3 });
    expect(await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" })).toHaveFocus();
    expect(document.title).toBe(`${EVENT_TITLE} · LifeMode`);
    expect(announce).toHaveBeenLastCalledWith("Hva gjør du?");
  });

  it("month 60 reads «Se hvordan det gikk», and the completed life shows its ending (Story 4.4)", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(LAST_MONTH_VIEW) });
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(COMPLETED_VIEW, { result: { result_id: null, replayed: false } }),
    });
    render(<HjemStatus />);
    // Month 60 is a December: its year end comes first, with the ending teaser (Story 4.1).
    await screen.findByRole("heading", { level: 1, name: LAST_MONTH_VIEW.year!.end!.heading });
    expect(screen.getByText(LAST_MONTH_VIEW.year!.end!.teaser!.sentence)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    await expectHub("Hjem, desember");
    // FR-49: month 60's «Denne måneden» says continuing ends this life.
    expect(screen.getByRole("region", { name: "Denne måneden" })).toHaveTextContent(LAST_SUMMARY);

    // ci-siste's life is below 0 at the end of months 59 and 60 (Story 7.5): the hub
    // repeats the crisis check, and the CTA asks first with month 60's text.
    expect(document.getElementById("crisis-check")).toHaveTextContent(
      LAST_MONTH_VIEW.crisis!.check!.heading,
    );
    await user.click(screen.getByRole("button", { name: /Se hvordan det gikk/ }));
    expect(
      await screen.findByRole("dialog", { name: LAST_MONTH_VIEW.continue_warning_text! }),
    ).toBeInTheDocument();
    expect(postAction).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Fortsett likevel" }));
    expect(postAction.mock.calls[0][0]).toMatchObject({ month: 60 });
    // The ending is a full-screen gate: focus on its h1, its title, its heading announced.
    const ending = COMPLETED_VIEW.year!.ending!;
    const h1 = await screen.findByRole("heading", { level: 1, name: ending.heading });
    expect(h1).toHaveFocus();
    expect(document.title).toBe(`${ending.heading} · LifeMode`);
    expect(announce).toHaveBeenLastCalledWith(ending.heading);
    expect(screen.getByText(ending.lead)).toBeInTheDocument();
    expect(screen.queryByText("Livet ditt er ferdig. Slutten kommer snart.")).toBeNull();
    // No tabs, «Meny», the «Forenklet» note on «if you had chosen differently» (D15, Story
    // 9.3), and the one live «Spill på nytt» (Story 4.6).
    expect(screen.queryByRole("navigation", { name: "Hovedmeny" })).toBeNull();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(screen.getAllByRole("button")).toEqual([
      UNDERSTOOD(),
      screen.getByRole("button", { name: "Spill på nytt" }),
    ]);
    expect(screen.getByRole("button", { name: "Spill på nytt" })).not.toHaveAttribute(
      "aria-disabled",
    );
  });

  it("«Spill på nytt» shows the life-goal screen with focus and sends nothing; its start names the completed life (Story 4.6)", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(COMPLETED_VIEW) });
    render(<HjemStatus />);
    const ending = COMPLETED_VIEW.year!.ending!;
    await screen.findByRole("heading", { level: 1, name: ending.heading });

    await user.click(screen.getByRole("button", { name: "Spill på nytt" }));
    const h1 = await screen.findByRole("heading", { level: 1, name: "Hei, Mak" });
    expect(h1).toHaveFocus();
    expect(document.title).toBe("Livsmål · LifeMode");
    expect(screen.queryByRole("navigation", { name: "Hovedmeny" })).toBeNull();
    expect(postAction).not.toHaveBeenCalled();

    // The new life has its own id (the fixtures share one).
    const newLife = { ...AVATAR_VIEW, playthrough_id: crypto.randomUUID() };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(newLife, { result: { result_id: null, replayed: false } }),
    });
    await confirmGoal();
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      playthrough_id: COMPLETED_VIEW.playthrough_id,
      month: 1,
      action: { type: "start", life_goal: "save_big" },
    });
    expect(await screen.findByRole("heading", { level: 1, name: AVATAR_HEADING })).toHaveFocus();
  });

  it("month 60's completing continue doesn't announce its new messages a second time", async () => {
    // Month 60 opens in this page on its year end; the hub after it (Story 4.1) says the
    // messages once. The key then turns `ending` with no month opening, and a completed
    // life's rows aren't new: the ending's heading only.
    const user = userEvent.setup();
    const month59 = { ...QUIET_VIEW, calendar: { ...QUIET_VIEW.calendar!, month: 59 } };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(month59) });
    postAction
      .mockResolvedValueOnce({
        kind: "ok",
        data: envelope(withNewRows(LAST_MONTH_VIEW, [NEW_COPY])),
      })
      .mockResolvedValueOnce({
        kind: "ok",
        data: envelope(withNewRows(COMPLETED_VIEW, [{ ...NEW_COPY, new: false }]), {
          result: { result_id: null, replayed: false },
        }),
      });
    render(<HjemStatus />);
    await expectHub(QUIET_VIEW.hub!.heading);
    await user.click(screen.getByRole("button", { name: /^Fortsett til / }));
    await screen.findByRole("heading", { level: 1, name: LAST_MONTH_VIEW.year!.end!.heading });
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    await expectHub("Hjem, desember");
    const arrivals = () => announce.mock.calls.filter(([m]) => String(m).includes("Ny melding"));
    expect(arrivals()).toEqual([[`Hjem, desember. Ny melding fra ${NEW_COPY.sender_name}.`]]);
    await user.click(screen.getByRole("button", { name: /Se hvordan det gikk/ }));
    await user.click(await screen.findByRole("button", { name: "Fortsett likevel" }));
    const heading = COMPLETED_VIEW.year!.ending!.heading;
    await screen.findByRole("heading", { level: 1, name: heading });
    expect(announce).toHaveBeenLastCalledWith(heading);
    expect(arrivals()).toHaveLength(1);
  });

  it("December opens on the year end: focus on its h1, its title, then «Fortsett» to the hub", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(YEAR_END_VIEW) });
    render(<HjemStatus />);
    const h1 = await screen.findByRole("heading", { level: 1, name: "2026 er over" });
    expect(h1).toHaveFocus();
    expect(document.title).toBe("2026 er over · LifeMode");
    expect(screen.getByText(YEAR_END.teaser!.sentence, { exact: false })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    await expectHub("Hjem, desember");
    expect(announce).toHaveBeenLastCalledWith("Hjem, desember");
    expect(screen.queryByText(SAVED_LINE)).toBeNull();
    // Nothing locks the player out: December goes on from the hub.
    expect(screen.getByRole("button", { name: /Fortsett til januar/ })).toBeInTheDocument();
  });

  it("«Ferdig for nå» lands on the hub with the saved line announced, and continue works", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(YEAR_END_VIEW) });
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(
        { ...YEAR_END_VIEW, year_end: false, year: { ...YEAR_END_VIEW.year!, end: null } },
        { result: { result_id: null, replayed: false } },
      ),
    });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "2026 er over" });
    await user.click(screen.getByRole("button", { name: "Ferdig for nå" }));
    await expectHub("Hjem, desember");
    expect(screen.getByText(SAVED_LINE)).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(`Hjem, desember. ${SAVED_LINE}`);
    await user.click(screen.getByRole("button", { name: /Fortsett til januar/ }));
    expect(postAction.mock.calls[0][0]).toMatchObject({ month: 12, action: { type: "continue" } });
  });

  it("no saved line on the ending after «Ferdig for nå» in month 60", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(LAST_MONTH_VIEW) });
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(COMPLETED_VIEW, { result: { result_id: null, replayed: false } }),
    });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: LAST_MONTH_VIEW.year!.end!.heading });
    await user.click(screen.getByRole("button", { name: "Ferdig for nå" }));
    await expectHub("Hjem, desember");
    expect(screen.getByText(SAVED_LINE)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /Se hvordan det gikk/ }));
    await user.click(await screen.findByRole("button", { name: "Fortsett likevel" }));
    await screen.findByRole("heading", { level: 1, name: COMPLETED_VIEW.year!.ending!.heading });
    expect(screen.queryByText(SAVED_LINE)).toBeNull();
  });

  it("a December event's choice shows its result, then the year end, then the hub", async () => {
    const user = userEvent.setup();
    const december = YEAR_END_VIEW.calendar!;
    const waiting: PlayerView = {
      ...EVENT_VIEW,
      calendar: december,
      year_end: false,
      year: { ...YEAR_END_VIEW.year!, end: null },
    };
    const chosen: PlayerView = {
      ...YEAR_END_VIEW,
      results: [EVENT_DONE_VIEW.results[EVENT_DONE_VIEW.results.length - 1]],
    };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(waiting) });
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(chosen, { result: { result_id: chosen.results[0].id, replayed: false } }),
    });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    await user.click(screen.getByRole("button", { name: /Leve med sprekkene/ }));
    await screen.findByRole("heading", { level: 1, name: chosen.results[0].heading });
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    const h1 = await screen.findByRole("heading", { level: 1, name: "2026 er over" });
    expect(h1).toHaveFocus();
    expect(announce).toHaveBeenLastCalledWith("2026 er over");
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    await expectHub("Hjem, desember");
  });

  it("a reload shows the year end once more", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(YEAR_END_VIEW) });
    const { unmount } = render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "2026 er over" });
    await user.click(screen.getByRole("button", { name: "Fortsett" }));
    await expectHub("Hjem, desember");
    // A reload starts a new page session.
    unmount();
    reset();
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "2026 er over" });
  });

  it("a login after the ending lands on it (FR-43, Story 4.4)", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(COMPLETED_VIEW) });
    render(<HjemStatus />);
    const ending = COMPLETED_VIEW.year!.ending!;
    expect(await screen.findByRole("heading", { level: 1, name: ending.heading })).toHaveFocus();
    expect(document.title).toBe(`${ending.heading} · LifeMode`);
    expect(screen.queryByRole("navigation", { name: "Hovedmeny" })).toBeNull();
  });

  it("a completed life without the ending in its view falls back to the hub with its text and no CTA", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(WITHOUT_ENDING) });
    render(<HjemStatus />);
    await expectHub("Hjem, desember");
    expect(screen.getByText("Livet ditt er ferdig. Slutten kommer snart.")).toBeInTheDocument();
    // No CTA: month 60's month summary, the «Forenklet» note's «Skjønner» after the month's
    // section (Story 9.3) and the wellbeing tile's (i) are the only buttons (savings ran out
    // before month 60, so there is no interest chip, Story 3.4).
    expect(screen.getAllByRole("button")).toEqual([SUMMARY(), UNDERSTOOD(), INFO()]);
    // Month 60's footer leads with the average (ci-ferdig).
    const footer = COMPLETED_VIEW.wellbeing!.footer;
    expect(footer).toMatch(/^Snittet ditt er \d+\. Trivselsmålet er 50\.$/);
    expect(screen.getByRole("region", { name: "Trivsel" })).toHaveTextContent(footer);
    // A life that is over plans nothing, so the Plan tab has no dot (Story 6.1).
    expect(screen.getAllByRole("link", { name: "Plan" })).toHaveLength(2);
  });

  it("a completed life with an interest chip shows it as a button before the summary and the (i)", async () => {
    // ci-ferdig's savings are 0 at month 60 (Story 3.4), so the chip is put in by hand; the
    // ending is left out so the hub shows.
    const view = { ...WITHOUT_ENDING, hub: { ...WITHOUT_ENDING.hub!, chips: [INTEREST_CHIP] } };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(view) });
    render(<HjemStatus />);
    await expectHub("Hjem, desember");
    const chip = screen.getByRole("button", { name: INTEREST_CHIP.text });
    expect(screen.getAllByRole("button")).toEqual([chip, SUMMARY(), UNDERSTOOD(), INFO()]);
  });

  it("a 401 on the CTA resets the client and goes to the login page", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "" },
    });
    render(<HjemStatus />);
    await expectHub();
    await userEvent.setup().click(screen.getByRole("button", CTA));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
    expect(getSnapshot().envelope).toBeNull();
  });

  it("a hub reached with a step still pending offers no CTA", async () => {
    // pending "event" without the event part falls back to the hub; continue would only
    // be refused (cannot_continue), so there is no button.
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope({ ...HUB_VIEW, pending: "event" }),
    });
    render(<HjemStatus />);
    await expectHub();
    expect(screen.queryByRole("button", CTA)).toBeNull();
  });

  it("a refused continue shows the server's message on the hub", async () => {
    const user = userEvent.setup();
    const message = "Gjør ferdig valget ditt før du fortsetter.";
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "cannot_continue", message, state: HUB_VIEW },
    });
    render(<HjemStatus />);
    await expectHub();
    await user.click(screen.getByRole("button", CTA));
    expect(await screen.findByText(message)).toBeInTheDocument();
    expect(announce).toHaveBeenLastCalledWith(message);
    expect(screen.getByRole("button", CTA)).not.toHaveAttribute("aria-disabled");
  });
});

describe("/hjem on a bad connection (Story 2.8)", () => {
  it("a failed load shows the offline bar with «Prøv igjen» in place of «Laster …»", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValueOnce({ kind: "transport" });
    getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: NONE_ENVELOPE });
    render(<HjemStatus />);
    expect(await screen.findByText(OFFLINE_MESSAGE)).toBeInTheDocument();
    expect(screen.queryByText("Laster …")).toBeNull();
    expect(announce).toHaveBeenCalledWith(OFFLINE_MESSAGE);
    await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(await screen.findByRole("heading", { level: 1, name: "Hei, Mak" })).toBeInTheDocument();
    expect(screen.queryByText(OFFLINE_MESSAGE)).toBeNull();
    expect(replace).not.toHaveBeenCalled();
  });

  it("a load the server keeps answering with internal_error: the h1 and the transport line", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: NONE_ENVELOPE });
      render(<HjemStatus />);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2000);
      });
      expect(await screen.findByText(TRANSPORT_MESSAGE)).toBeInTheDocument();
      expect(screen.getByRole("heading", { level: 1, name: "Hjem" })).toBeInTheDocument();
      expect(screen.queryByTestId("offline-bar")).toBeNull();
      expect(screen.queryByText("Laster …")).toBeNull();
      expect(announce).not.toHaveBeenCalledWith(OFFLINE_MESSAGE);
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      // The button went with the line: focus is on the new view's h1.
      expect(await screen.findByRole("heading", { level: 1, name: "Hei, Mak" })).toHaveFocus();
      expect(screen.queryByText(TRANSPORT_MESSAGE)).toBeNull();
      expect(getGameAnswer).toHaveBeenCalledTimes(3);
    } finally {
      vi.useRealTimers();
    }
  });

  it("offline: the bar above the gate, every option locked and described by it", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });
    let online = true;
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => online);
    try {
      online = false;
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      const bar = screen.getByTestId("offline-bar");
      // Above the gate: the bar comes before the gate's heading.
      expect(
        bar.compareDocumentPosition(screen.getByRole("heading", { level: 1 })) &
          Node.DOCUMENT_POSITION_FOLLOWING,
      ).toBeTruthy();
      const options = screen.getAllByRole("button", { name: /kr/ });
      expect(options).toHaveLength(4);
      for (const option of options) {
        expect(option).toHaveAttribute("aria-disabled", "true");
        expect(option).toHaveAccessibleDescription(OFFLINE_MESSAGE);
      }
      await user.click(options[1]);
      expect(postAction).not.toHaveBeenCalled();
      // The screen stays readable.
      expect(screen.getByText("Hva gjør du med pengegaven?")).toBeVisible();

      online = true;
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
      expect(screen.queryByTestId("offline-bar")).toBeNull();
      expect(options[1]).not.toHaveAttribute("aria-disabled");
    } finally {
      onLine.mockRestore();
    }
  });

  it("a slow save reads «Prøver fortsatt …» with «Prøv igjen» in the chrome line", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
      postAction.mockReturnValueOnce(new Promise(() => {}));
      postAction.mockResolvedValueOnce({ kind: "ok", data: RESULT_ENVELOPE });
      render(<HjemStatus />);
      const half = await screen.findByRole("button", { name: /Spar halvparten/ });
      await user.click(half);
      expect(half).toHaveTextContent("Lagrer …");
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(half).toHaveTextContent(STILL_TRYING_MESSAGE);
      expect(announce).toHaveBeenCalledWith(STILL_TRYING_MESSAGE);
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      expect(
        await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." }),
      ).toHaveFocus();
      expect(postAction).toHaveBeenCalledTimes(2);
      expect(postAction.mock.calls[1][0]).toEqual(postAction.mock.calls[0][0]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("a screen that remounts mid-save shows «Lagrer …» on the chosen option", async () => {
    const user = userEvent.setup();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    const first = render(<HjemStatus />);
    await user.click(await screen.findByRole("button", { name: /Spar halvparten/ }));
    first.unmount();

    // Back from «Meny»: a new page instance, while the choice is still out.
    render(<HjemStatus />);
    const half = await screen.findByRole("button", { name: /Spar halvparten/ });
    expect(half).toHaveTextContent("Lagrer …");
    expect(screen.getAllByText("Lagrer …")).toHaveLength(1);
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    await act(async () => answer({ kind: "ok", data: RESULT_ENVELOPE }));
    expect(
      await screen.findByRole("heading", { level: 1, name: "Du sparte halvparten." }),
    ).toBeInTheDocument();
    expect(postAction).toHaveBeenCalledOnce();
  });
});

describe("the recap (surface 24, Story 4.3)", () => {
  const RECAP = HUB_VIEW.year!.recap!;
  const LEFT_AT = "2026-12-02T09:00:00Z";

  /** The view left at `LEFT_AT`, answered `minutes` later by the server's clock. */
  function away(view: PlayerView, minutes: number) {
    const now = new Date(Date.parse(LEFT_AT) + minutes * 60_000).toISOString();
    return envelope({ ...view, last_action_at: LEFT_AT }, { server_time: now });
  }

  it("after a login: focus on «Hei igjen», its title, no tabs, the facts, then the hub", async () => {
    const user = userEvent.setup();
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    render(<HjemStatus />);
    const h1 = await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    expect(RECAP.heading).toBe("Hei igjen, Mak");
    expect(h1).toHaveFocus();
    expect(document.title).toBe("Hei igjen, Mak · LifeMode");
    expect(announce).not.toHaveBeenCalled();
    // Full screen: no tabs, «Meny» still reachable.
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(screen.getByText(RECAP.lead)).toBeInTheDocument();
    for (const fact of RECAP.facts) {
      expect(screen.getByText(fact.label)).toBeInTheDocument();
      expect(screen.getByText(fact.text, { normalizer: (text) => text })).toBeInTheDocument();
    }
    await user.click(screen.getByRole("button", { name: RECAP.continue_label }));
    await expectHub();
    expect(announce).toHaveBeenLastCalledWith(HUB.heading);
    expect(getSnapshot().session?.recapDue).toBe(false);
  });

  it("its button shows the hub with new messages unannounced: a load opens no month (Story 5.1)", async () => {
    const user = userEvent.setup();
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(withNewRows(HUB_VIEW, [NEW_COPY])),
    });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    // Full screen: no pane and no tabs with a count, and nothing said about the phone.
    expect(screen.queryByRole("complementary", { name: "Mobilen" })).toBeNull();
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(announce).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: RECAP.continue_label }));
    await expectHub();
    // The month opened before this page: the hub's heading only, and the toast shows.
    expect(announce).toHaveBeenLastCalledWith(HUB.heading);
    expect(announce.mock.calls.some(([m]) => String(m).includes("Ny melding"))).toBe(false);
    expect(screen.getByTestId("message-toast")).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Mobilen" })).toBeInTheDocument();
  });

  it("its button leads to the gate behind it: the month's event", async () => {
    const user = userEvent.setup();
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: EVENT_ENVELOPE });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    await user.click(screen.getByRole("button", { name: EVENT_VIEW.year!.recap!.continue_label }));
    const h1 = await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    expect(h1).toHaveFocus();
    expect(announce).toHaveBeenLastCalledWith("Hva gjør du?");
  });

  it("a login during setup gives the setup step", async () => {
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });
    expect(screen.queryByRole("heading", { name: RECAP.heading })).toBeNull();
  });

  it("a page load after a break of an hour opens on it; 59 minutes doesn't", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: away(HUB_VIEW, 59) });
    const { unmount } = render(<HjemStatus />);
    await expectHub();
    unmount();
    reset();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: away(HUB_VIEW, 60) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
  });

  it("a view without `year.recap` shows the gate behind it, never the hub straight away", async () => {
    reset({ recap: true });
    const view = { ...EVENT_VIEW, year: { ...EVENT_VIEW.year!, recap: null } };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(view) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    expect(getSnapshot().session?.recapDue).toBe(true);
  });

  it("is still due after a visit to «Meny»", async () => {
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    const { unmount } = render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    // /meny unmounts the game root; coming back loads the game again.
    unmount();
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    expect(getGameAnswer).toHaveBeenCalledTimes(2);
  });

  it("a tab return and an option after an hour: no POST, and the live region reads the recap heading", async () => {
    const user = userEvent.setup();
    let visibility: DocumentVisibilityState = "visible";
    const spy = vi.spyOn(document, "visibilityState", "get").mockImplementation(() => visibility);
    getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: away(EVENT_VIEW, 5) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    visibility = "hidden";
    document.dispatchEvent(new Event("visibilitychange"));
    visibility = "visible";
    document.dispatchEvent(new Event("visibilitychange"));
    getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: away(EVENT_VIEW, 120) });
    await user.click(screen.getByRole("button", { name: /Leve med sprekkene/ }));
    const h1 = await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    expect(h1).toHaveFocus();
    expect(postAction).not.toHaveBeenCalled();
    // The recap's heading replaced «Lagrer …»: no chrome line, no other-device notice.
    expect(announce).toHaveBeenLastCalledWith(RECAP.heading);
    expect(screen.queryByText(OTHER_DEVICE_MESSAGE)).toBeNull();
    spy.mockRestore();
  });
});

describe("/hjem, «Forenklet» (Story 9.3)", () => {
  it("shows the hub's first disclosure after «Denne måneden», and the seen ones behind its (i)", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(APRIL_DONE_VIEW) });
    const { unmount } = render(<HjemStatus />);
    await expectHub("Hjem, april");
    const month = screen.getByRole("region", { name: "Denne måneden" });
    // The note sits after the month's section: the region keeps only the month's content, so
    // its «Skjønner» isn't one of the region's buttons (e2e penger.spec.ts counts them).
    expect(within(month).queryByRole("note")).toBeNull();
    expect(within(month).queryByRole("button", { name: "Skjønner" })).toBeNull();
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D17",
    );
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
    unmount();

    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(withSeenDisclosures(APRIL_DONE_VIEW, ["D17"])),
    });
    render(<HjemStatus />);
    await expectHub("Hjem, april");
    const again = screen.getByRole("region", { name: "Denne måneden" });
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D16",
    );
    const info = within(again).getByRole("button", { name: "Forenklet: Kalenderen" });
    expect(info.parentElement).toBe(within(again).getByRole("heading", { level: 2 }).parentElement);
  });

  it("passes D14 (time stands still while away) to the recap screen", async () => {
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: HUB_VIEW.year!.recap!.heading });
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D14",
    );
  });
});
