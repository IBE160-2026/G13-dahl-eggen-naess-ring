import { describe, expect, it } from "vitest";
import { HUB_VIEW, NONE_VIEW, SETUP_VIEW, envelope } from "@/shared/test/fixtures/envelopes";
import { gateFor } from "./gateFor";

describe("gateFor", () => {
  it.each([
    ["start", "no playthrough", envelope(NONE_VIEW)],
    ["start", "an ended life", envelope({ ...SETUP_VIEW, status: "ended", pending: "none" })],
    ["setup", "the gift step", envelope(SETUP_VIEW)],
    ["setup", "the avatar step", envelope({ ...SETUP_VIEW, pending: "setup_avatar" })],
    ["hub", "an active life with nothing pending", envelope(HUB_VIEW)],
    ["hub", "an event pending (its gate comes later)", envelope({ ...HUB_VIEW, pending: "event" })],
  ] as const)("is %s for %s", (gate, _, env) => {
    expect(gateFor(env)).toBe(gate);
  });

  it("puts the start ahead of any pending step", () => {
    expect(gateFor(envelope({ ...SETUP_VIEW, status: "ended" }))).toBe("start");
  });
});
