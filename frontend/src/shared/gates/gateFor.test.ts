import { describe, expect, it } from "vitest";
import {
  AVATAR_VIEW,
  HUB_VIEW,
  NONE_VIEW,
  PLAYTHROUGH_ID,
  RESULT_ID,
  SETUP_VIEW,
  envelope,
} from "@/shared/test/fixtures/envelopes";
import { gateFor, shownResultOf } from "./gateFor";

const SHOWN = { playthroughId: PLAYTHROUGH_ID, shownResult: RESULT_ID };

describe("gateFor", () => {
  it.each([
    ["start", "no playthrough", envelope(NONE_VIEW)],
    ["start", "an ended life", envelope({ ...SETUP_VIEW, status: "ended", pending: "none" })],
    ["setup", "the gift step", envelope(SETUP_VIEW)],
    ["setup", "the look step", envelope(AVATAR_VIEW)],
    ["hub", "an active life with nothing pending", envelope(HUB_VIEW)],
    ["hub", "an event pending (its gate comes later)", envelope({ ...HUB_VIEW, pending: "event" })],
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

  it("is hub when the shown result isn't in the view, or nothing is shown", () => {
    expect(gateFor(envelope({ ...HUB_VIEW, results: [] }), SHOWN)).toBe("hub");
    expect(gateFor(envelope(HUB_VIEW), { ...SHOWN, shownResult: "2-1" })).toBe("hub");
    expect(gateFor(envelope(HUB_VIEW), { ...SHOWN, shownResult: null })).toBe("hub");
  });
});
