import { describe, expect, it } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import {
  EVENT_ID,
  EVENT_VIEW,
  HUB_VIEW,
  NONE_VIEW,
  RESULT_ID,
} from "@/shared/test/fixtures/envelopes";
import {
  earlierForEntry,
  earlierForEvent,
  earlierForResult,
  whyForEntry,
  whyForResult,
} from "./why";

const NOTE = { label: "Tidligere valg", text: "Du valgte «Låne Jonas pengene» i mai." };

/** `view` with the note on its first result, its first bank row and its event gate. */
function withNotes(view: PlayerView, eventId: string): PlayerView {
  const explain = view.explain!;
  return {
    ...view,
    explain: {
      ...explain,
      results: explain.results.map((entry, index) =>
        index === 0 ? { ...entry, earlier: NOTE } : entry,
      ),
      entries: explain.entries.map((entry, index) =>
        index === 0 ? { ...entry, earlier: NOTE } : entry,
      ),
      event: { event_id: eventId, earlier: NOTE },
    },
  };
}

describe("«Hvorfor?» lookups", () => {
  it("find the engine's lines for a result and for a bank row by their ids", () => {
    const explain = HUB_VIEW.explain!;
    expect(whyForResult(HUB_VIEW, RESULT_ID)).toBe(explain.results[0].lines);
    for (const row of HUB_VIEW.bank!.entries) {
      const lines = whyForEntry(HUB_VIEW, row.id);
      expect(lines).toBe(explain.entries.find((entry) => entry.entry_id === row.id)!.lines);
      expect(lines.length).toBeGreaterThan(0);
    }
  });

  it("give no lines for an unknown id or a view without the part", () => {
    expect(whyForResult(HUB_VIEW, "99-1")).toEqual([]);
    expect(whyForEntry(HUB_VIEW, "99-1")).toEqual([]);
    expect(whyForResult(NONE_VIEW, RESULT_ID)).toEqual([]);
  });

  it("find the «Tidligere valg» note of a result, a bank row and the event gate", () => {
    const view = withNotes(HUB_VIEW, "E-007");
    const first = view.explain!.entries[0].entry_id;
    expect(earlierForResult(view, RESULT_ID)).toBe(NOTE);
    expect(earlierForEntry(view, first)).toBe(NOTE);
    expect(earlierForEvent(view, "E-007")).toBe(NOTE);
  });

  it("give no note where the engine sent none, for an unknown id or with no part", () => {
    for (const row of HUB_VIEW.bank!.entries) expect(earlierForEntry(HUB_VIEW, row.id)).toBeNull();
    expect(earlierForResult(HUB_VIEW, RESULT_ID)).toBeNull();
    expect(earlierForEvent(EVENT_VIEW, EVENT_ID)).toBeNull();
    const view = withNotes(HUB_VIEW, "E-007");
    expect(earlierForResult(view, "99-1")).toBeNull();
    expect(earlierForEntry(view, "99-1")).toBeNull();
    expect(earlierForEvent(view, "E-004")).toBeNull();
    expect(earlierForEvent(HUB_VIEW, "E-007")).toBeNull();
    expect(earlierForResult(NONE_VIEW, RESULT_ID)).toBeNull();
    expect(earlierForEvent(NONE_VIEW, "E-007")).toBeNull();
  });
});
