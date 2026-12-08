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
  NONE_VIEW,
  QUIET_VIEW,
  PLAYTHROUGH_ID,
  RESULT_ID,
  SETUP_VIEW,
  envelope,
} from "@/shared/test/fixtures/envelopes";
import { newPageSession } from "@/shared/api/store";
import { FULL_SCREEN_GATES, gateFor, shownResultOf } from "./gateFor";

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
    ["hub", "a completed life (until the ending, Story 4.4)", envelope(COMPLETED_VIEW)],
  ] as const)("is %s for %s", (gate, _, env) => {
    expect(gateFor(env)).toBe(gate);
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
});

describe("FULL_SCREEN_GATES (Story 3.1)", () => {
  it("are the start and the setup steps: the result, event and hub gates keep the tabs", () => {
    expect([...FULL_SCREEN_GATES].sort()).toEqual(["setup", "start"]);
  });
});
