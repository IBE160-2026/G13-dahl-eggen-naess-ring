import { describe, expect, it } from "vitest";
import { newPageSession } from "@/shared/api/store";
import {
  APRIL_DONE_VIEW,
  HUB_VIEW,
  NONE_VIEW,
  withSeenDisclosures,
} from "@/shared/test/fixtures/envelopes";
import { disclosuresFor } from "./disclosures";

describe("disclosuresFor", () => {
  it("picks the screen's first unseen disclosure as the note, in the engine's order", () => {
    // ci-hendelse-valgt: the hub has D17 (the calendar), then D16 (wellbeing).
    const hub = disclosuresFor(APRIL_DONE_VIEW, null, "hub");
    expect(hub.screen).toBe("hub");
    expect(hub.note?.id).toBe("D17");
    expect(hub.seen).toEqual([]);
    expect(disclosuresFor(APRIL_DONE_VIEW, null, "job").note?.id).toBe("D12");
    expect(disclosuresFor(HUB_VIEW, null, "plan").note?.id).toBe("D26");
  });

  it("puts the account's seen ones behind the (i) and shows the next one", () => {
    const hub = disclosuresFor(withSeenDisclosures(APRIL_DONE_VIEW, ["D17"]), null, "hub");
    expect(hub.note?.id).toBe("D16");
    expect(hub.seen.map((d) => d.id)).toEqual(["D17"]);
  });

  it("counts the page session's «Skjønner» as seen, with no refetch", () => {
    const hub = disclosuresFor(
      APRIL_DONE_VIEW,
      { ...newPageSession(APRIL_DONE_VIEW.playthrough_id), seenDisclosures: ["D17", "D16"] },
      "hub",
    );
    expect(hub.note).toBeNull();
    expect(hub.seen.map((d) => d.id)).toEqual(["D17", "D16"]);
  });

  it("gives neither with no disclosure on the screen or no explain part", () => {
    expect(disclosuresFor(HUB_VIEW, null, "ending")).toEqual({
      screen: "ending",
      note: null,
      seen: [],
    });
    expect(disclosuresFor({ ...NONE_VIEW, explain: null }, null, "bank")).toEqual({
      screen: "bank",
      note: null,
      seen: [],
    });
  });
});
