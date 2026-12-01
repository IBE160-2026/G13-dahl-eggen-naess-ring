import { describe, expect, it } from "vitest";
import { metadata } from "./page";

describe("/meny", () => {
  it("is titled «Meny»", () => {
    expect(metadata.title).toBe("Meny");
  });
});
