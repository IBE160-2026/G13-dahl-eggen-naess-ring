import { describe, expect, it } from "vitest";
import { PRIVACY_ITEMS } from "./privacy";

describe("the player information", () => {
  it("has NFR-3's nine items, in order, each with a heading and a short sentence", () => {
    expect(PRIVACY_ITEMS.map((item) => item.title)).toEqual([
      "Hvem spillet er for",
      "Hvem du kan kontakte",
      "Hva vi lagrer",
      "Hva vi bruker det til",
      "Hvor lenge vi lagrer det",
      "Slik sletter du det",
      "Hvem som behandler dataene",
      "Hva vi ikke gjør",
      "Forbli innlogget",
    ]);
    for (const item of PRIVACY_ITEMS) expect(item.short.trim()).not.toBe("");
  });

  it("does not promise the 12-month deletion before its job is built", () => {
    const text = PRIVACY_ITEMS.map((item) => `${item.short} ${item.more ?? ""}`).join(" ");
    expect(text).not.toMatch(/12 måneder/);
  });
});
