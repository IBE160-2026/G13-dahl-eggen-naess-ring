import { describe, expect, it } from "vitest";
import { HUB_VIEW, NONE_VIEW, RESULT_ID } from "@/shared/test/fixtures/envelopes";
import { whyForEntry, whyForResult } from "./why";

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
});
