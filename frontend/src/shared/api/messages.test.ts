// The phone's chrome words (Story 5.1, EXPERIENCE word table).
import { describe, expect, it } from "vitest";
import { arrivalSentence } from "./messages";

describe("arrivalSentence", () => {
  it("names the one sender when only one is new", () => {
    expect(arrivalSentence("Emma", 0)).toBe("Ny melding fra Emma.");
  });

  it("adds how many more are new", () => {
    expect(arrivalSentence("Emma", 2)).toBe("Ny melding fra Emma, og 2 til.");
  });
});
