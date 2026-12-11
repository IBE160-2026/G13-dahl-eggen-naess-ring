import { describe, expect, it } from "vitest";
import {
  APRIL_DONE_VIEW,
  APRIL_EVENT_VIEW,
  AVATAR_VIEW,
  COMPLETED_VIEW,
  EVENT_DONE_VIEW,
  EVENT_RESULT_ID,
  EVENT_VIEW,
  HUB_VIEW,
  LAST_MONTH_CRISIS_VIEW,
  LAST_MONTH_VIEW,
  NONE_VIEW,
  QUIET_VIEW,
  PLAYTHROUGH_ID,
  RESULT_ID,
  SETUP_VIEW,
  YEAR_END_VIEW,
  envelope,
} from "@/shared/test/fixtures/envelopes";
import { newPageSession } from "@/shared/api/store";
import { FULL_SCREEN_GATES, gateFor, savedLineShown, shownResultOf } from "./gateFor";

const SHOWN = { ...newPageSession(PLAYTHROUGH_ID), shownResult: RESULT_ID };

describe("gateFor", () => {
  it.each([
    ["start", "no playthrough", envelope(NONE_VIEW)],
    ["start", "an ended life", envelope({ ...SETUP_VIEW, status: "ended", pending: "none" })],
    ["setup", "the gift step", envelope(SETUP_VIEW)],
    ["setup", "the look step", envelope(AVATAR_VIEW)],
    ["hub", "an active life with nothing pending", envelope(HUB_VIEW)],
    ["event", "the month's event waiting", envelope(EVENT_VIEW)],
    ["hub", "the event chosen", envelope(EVENT_DONE_VIEW)],
    ["hub", "a quiet month after continue", envelope(QUIET_VIEW)],
    ["event", "an active month's drawn event after continue", envelope(APRIL_EVENT_VIEW)],
    ["hub", "an active month once its event is chosen", envelope(APRIL_DONE_VIEW)],
    ["ending", "a completed life (Story 4.4)", envelope(COMPLETED_VIEW)],
    ["yearEnd", "December with nothing pending", envelope(YEAR_END_VIEW)],
    ["yearEnd", "month 60, the last December", envelope(LAST_MONTH_VIEW)],
  ] as const)("is %s for %s", (gate, _, env) => {
    expect(gateFor(env)).toBe(gate);
  });

  describe("the ending (Story 4.4)", () => {
    const session = newPageSession(PLAYTHROUGH_ID);

    it("comes right after the start screens: before a recap, a shown result and the year end", () => {
      const completed = envelope(COMPLETED_VIEW);
      expect(gateFor(completed, { ...session, recapDue: true })).toBe("ending");
      expect(gateFor(completed, { ...session, shownResult: RESULT_ID })).toBe("ending");
      expect(gateFor(envelope({ ...COMPLETED_VIEW, year_end: true }), session)).toBe("ending");
      expect(gateFor(envelope({ ...COMPLETED_VIEW, status: "ended" }), session)).toBe("start");
    });
  });

  describe("play again (Story 4.6)", () => {
    const session = newPageSession(PLAYTHROUGH_ID);

    it("puts the start screens over a completed life once `playAgain` is set", () => {
      const completed = envelope(COMPLETED_VIEW);
      expect(gateFor(completed, { ...session, playAgain: false })).toBe("ending");
      expect(gateFor(completed, { ...session, playAgain: true })).toBe("start");
      expect(gateFor(completed, { ...session, playAgain: true, recapDue: true })).toBe("start");
    });

    it("never puts them over an active life", () => {
      expect(gateFor(envelope(HUB_VIEW), { ...session, playAgain: true })).toBe("hub");
      expect(gateFor(envelope(SETUP_VIEW), { ...session, playAgain: true })).toBe("setup");
    });
  });

  it("puts the start ahead of any pending step", () => {
    expect(gateFor(envelope({ ...SETUP_VIEW, status: "ended" }))).toBe("start");
  });

  it("is result for a shown result that is in the view, after setup and before the hub", () => {
    expect(gateFor(envelope(HUB_VIEW), SHOWN)).toBe("result");
    expect(shownResultOf(envelope(HUB_VIEW), SHOWN)?.id).toBe(RESULT_ID);
    expect(gateFor(envelope(SETUP_VIEW), SHOWN)).toBe("setup");
    expect(gateFor(envelope(AVATAR_VIEW), SHOWN)).toBe("setup");
  });

  it("puts a shown result before the month's event, and the event before the hub", () => {
    // A result still open when the month's event waits: «Fortsett» leads to the event.
    // Month 1 never draws an event, so the seeded April event view gets January's
    // result here.
    const open = envelope({ ...EVENT_VIEW, results: HUB_VIEW.results });
    expect(gateFor(open, SHOWN)).toBe("result");
    expect(gateFor(open, { ...SHOWN, shownResult: null })).toBe("event");
    // A new month's event has no result open yet.
    expect(gateFor(envelope(EVENT_VIEW), SHOWN)).toBe("event");
    // After the choice, its own result, then the hub.
    const chosen = { ...SHOWN, shownResult: EVENT_RESULT_ID };
    expect(gateFor(envelope(EVENT_DONE_VIEW), chosen)).toBe("result");
    expect(shownResultOf(envelope(EVENT_DONE_VIEW), chosen)?.id).toBe(EVENT_RESULT_ID);
    expect(gateFor(envelope(EVENT_DONE_VIEW), { ...SHOWN, shownResult: null })).toBe("hub");
    // A setup step still wins over an event the view somehow names.
    expect(gateFor(envelope({ ...SETUP_VIEW, pending: "setup_gift" }))).toBe("setup");
  });

  it("is hub when the shown result isn't in the view, or nothing is shown", () => {
    expect(gateFor(envelope({ ...HUB_VIEW, results: [] }), SHOWN)).toBe("hub");
    expect(gateFor(envelope(HUB_VIEW), { ...SHOWN, shownResult: "2-1" })).toBe("hub");
    expect(gateFor(envelope(HUB_VIEW), { ...SHOWN, shownResult: null })).toBe("hub");
  });

  describe("the recap (Story 4.3)", () => {
    const due = { ...newPageSession(PLAYTHROUGH_ID), recapDue: true };

    it("comes right after setup: before a shown result, the event, the year end and the hub", () => {
      expect(gateFor(envelope(SETUP_VIEW), due)).toBe("setup");
      expect(gateFor(envelope(AVATAR_VIEW), due)).toBe("setup");
      expect(gateFor(envelope(HUB_VIEW), { ...due, shownResult: RESULT_ID })).toBe("recap");
      expect(gateFor(envelope(EVENT_VIEW), due)).toBe("recap");
      expect(gateFor(envelope(YEAR_END_VIEW), due)).toBe("recap");
      expect(gateFor(envelope(QUIET_VIEW), due)).toBe("recap");
      expect(gateFor(envelope(NONE_VIEW), due)).toBe("start");
    });

    it("is gone once it isn't due: the gate behind it shows", () => {
      expect(gateFor(envelope(EVENT_VIEW), { ...due, recapDue: false })).toBe("event");
      expect(gateFor(envelope(YEAR_END_VIEW), { ...due, recapDue: false })).toBe("yearEnd");
    });
  });

  describe("the year end (Story 4.1)", () => {
    const december = YEAR_END_VIEW.calendar!.month;
    const session = newPageSession(PLAYTHROUGH_ID);

    it("comes after a shown result and the month's event, and before the hub", () => {
      const withResult = envelope({ ...YEAR_END_VIEW, results: HUB_VIEW.results });
      expect(gateFor(withResult, { ...session, shownResult: RESULT_ID })).toBe("result");
      // The view says `year_end` only once nothing is pending; an event still comes first.
      const waiting = envelope({ ...YEAR_END_VIEW, pending: "event", year_end: false });
      expect(gateFor(waiting, session)).toBe("event");
      expect(gateFor(envelope({ ...YEAR_END_VIEW, pending: "event" }), session)).toBe("event");
      expect(gateFor(envelope({ ...YEAR_END_VIEW, pending: "setup_gift" }), session)).toBe("setup");
      expect(gateFor(envelope(YEAR_END_VIEW), session)).toBe("yearEnd");
    });

    it("is closed for the month the page session closed it in, and only that month", () => {
      const closed = { ...session, closedYearEnd: december };
      expect(gateFor(envelope(YEAR_END_VIEW), closed)).toBe("hub");
      expect(gateFor(envelope(YEAR_END_VIEW), { ...session, closedYearEnd: december - 12 })).toBe(
        "yearEnd",
      );
      // A reload starts with no session: the year end shows once more.
      expect(gateFor(envelope(YEAR_END_VIEW), null)).toBe("yearEnd");
    });

    it("never reads the month: no `year_end`, no gate", () => {
      expect(gateFor(envelope({ ...YEAR_END_VIEW, year_end: false }), session)).toBe("hub");
    });

    it("shows the saved line only in the month «Ferdig for nå» closed it in", () => {
      expect(savedLineShown(envelope(YEAR_END_VIEW), { ...session, savedMonth: december })).toBe(
        true,
      );
      expect(savedLineShown(envelope(QUIET_VIEW), { ...session, savedMonth: december })).toBe(
        false,
      );
      expect(savedLineShown(envelope(YEAR_END_VIEW), session)).toBe(false);
      // A completed life is still month 60, but can't continue: no saved line.
      expect(savedLineShown(envelope(COMPLETED_VIEW), { ...session, savedMonth: 60 })).toBe(false);
    });
  });
});

describe("the crisis step and its end screen (Story 7.7)", () => {
  const session = newPageSession(PLAYTHROUGH_ID);
  const month = QUIET_VIEW.calendar!.month;
  const ENDED = {
    month,
    outcome: "ignored" as const,
    title: "Brukskontoen er i minus",
    heading: "Du lot det være denne gangen.",
    lines: [],
    button: "Fortsett",
    scene_alt: "Speilet.",
    marker: "Mak",
  };
  const crisis = (ended: typeof ENDED | null) => ({
    check: null,
    skipped: null,
    step: null,
    ended,
  });

  it("is `crisis` while the crisis step is pending: after setup and a shown result, before the event", () => {
    const open = envelope({ ...QUIET_VIEW, pending: "crisis_step" });
    expect(gateFor(open, session)).toBe("crisis");
    expect(gateFor(open, { ...session, shownResult: RESULT_ID })).toBe("crisis");
    expect(
      gateFor(envelope({ ...QUIET_VIEW, results: HUB_VIEW.results, pending: "crisis_step" }), {
        ...session,
        shownResult: RESULT_ID,
      }),
    ).toBe("result");
    expect(gateFor(envelope({ ...SETUP_VIEW, pending: "setup_gift" }), session)).toBe("setup");
  });

  it("is `crisisEnd` once the crisis ended, before the year end, until closed for its month", () => {
    const ended = envelope({ ...QUIET_VIEW, crisis: crisis(ENDED) });
    expect(gateFor(ended, session)).toBe("crisisEnd");
    expect(gateFor(envelope({ ...YEAR_END_VIEW, crisis: crisis(ENDED) }), session)).toBe(
      "crisisEnd",
    );
    expect(gateFor(ended, { ...session, closedCrisisEnd: month })).toBe("hub");
    expect(gateFor(ended, { ...session, closedCrisisEnd: month - 1 })).toBe("crisisEnd");
    // A reload starts with no session: the end screen shows once more.
    expect(gateFor(ended, null)).toBe("crisisEnd");
    expect(gateFor(envelope({ ...QUIET_VIEW, crisis: crisis(null) }), session)).toBe("hub");
  });

  it("comes before month 60's year end: ci-siste ignored month 60's crisis", () => {
    expect(gateFor(envelope(LAST_MONTH_CRISIS_VIEW), session)).toBe("crisisEnd");
    expect(gateFor(envelope(LAST_MONTH_CRISIS_VIEW), { ...session, closedCrisisEnd: 60 })).toBe(
      "yearEnd",
    );
  });

  it("neither fills the screen", () => {
    expect(FULL_SCREEN_GATES.has("crisis")).toBe(false);
    expect(FULL_SCREEN_GATES.has("crisisEnd")).toBe(false);
  });
});

describe("FULL_SCREEN_GATES (Story 3.1)", () => {
  it("are the start, the ending, the setup steps and the recap: the result, event and hub gates keep the tabs", () => {
    expect([...FULL_SCREEN_GATES].sort()).toEqual(["ending", "recap", "setup", "start"]);
  });
});
