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

  it("promises the 12-month deletion that the daily job carries out (NFR-3 item 5)", () => {
    const howLong = PRIVACY_ITEMS.find((item) => item.title === "Hvor lenge vi lagrer det");
    expect(howLong?.short).toBe(
      "Vi lagrer det til du sletter brukeren, eller til du ikke har spilt på 12 måneder.",
    );
    expect(howLong?.short).toMatch(/12 måneder/);
  });

  it("says the tester list keeps the email after «Slett bruker» in the playtest (NFR-3 item 6, FR-50)", () => {
    const howToDelete = PRIVACY_ITEMS.find((item) => item.title === "Slik sletter du det");
    expect(howToDelete?.more).toContain(
      "I testperioden står e-posten og testerkoden din på testerlista til analysen er ferdig.",
    );
  });
});
