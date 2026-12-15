// The card's lines on the result screen (Story 7.2, FR-26): `cardOutcomesFor` picks this
// result's lines from the view's `credit.card.results`, and the result screen ends its
// outcome list with them, after the room's line.
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import { CALENDAR, HUB_VIEW, ROOM, ROOM_SAME } from "@/shared/test/fixtures/envelopes";
import { ResultView } from "@/shared/ui/ResultView/ResultView";
import { cardOutcomesFor, familyNotesFor } from "./results";

const RESULT = HUB_VIEW.results[0];
const DECLINED =
  "Kortet ble avvist fordi det ikke var plass under grensen. Kontoene betalte i stedet.";

function withCard(
  results: { result_id: string; outcomes: { direction: "same"; text: string }[] }[],
) {
  return { credit: { offer: null, card: { results } } } as unknown as PlayerView;
}

describe("the card's result lines", () => {
  it("are this result's lines, and none without a card or a line", () => {
    const view = withCard([
      { result_id: "41-1", outcomes: [{ direction: "same", text: "Betalt med kortet." }] },
      { result_id: "41-2", outcomes: [{ direction: "same", text: DECLINED }] },
    ]);
    expect(cardOutcomesFor(view, "41-2")).toEqual([{ direction: "same", text: DECLINED }]);
    expect(cardOutcomesFor(view, "41-3")).toEqual([]);
    expect(cardOutcomesFor({ credit: null } as unknown as PlayerView, "41-1")).toEqual([]);
  });

  it("end the result's outcome list, after the room's line", () => {
    render(
      <ResultView
        result={RESULT}
        calendar={CALENDAR}
        room={ROOM}
        extraOutcomes={[{ direction: "same", text: DECLINED }]}
        onContinue={() => {}}
      />,
    );
    const items = within(screen.getByRole("list", { name: "Hva endret seg" })).getAllByRole(
      "listitem",
    );
    expect(items.map((item) => item.textContent)).toEqual([
      ...RESULT.outcomes.map((o) => o.text),
      ROOM_SAME,
      DECLINED,
    ]);
  });
});

// Story 7.4: family's line for a choice that took family's money comes before the card's
// (#541: the card's line can be «Resten ble betalt med kortet.»), and family's answers for the open event are by option.
describe("family's lines", () => {
  const LENT = "Mamma lånte deg 2 500 kr.";
  const view = {
    credit: {
      offer: null,
      card: { results: [{ result_id: "20-1", outcomes: [{ direction: "same", text: "Kort" }] }] },
      family: {
        loan: null,
        answers: [
          { event_id: "E-004", option: 2, text: "Mamma sier nei." },
          { event_id: "E-009", option: 1, text: "Annet." },
        ],
        results: [{ result_id: "20-1", outcomes: [{ direction: "same", text: LENT }] }],
      },
    },
  } as unknown as PlayerView;

  it("come before the card's in the result's lines", () => {
    expect(cardOutcomesFor(view, "20-1").map((o) => o.text)).toEqual([LENT, "Kort"]);
  });

  it("are the open event's answers by option", () => {
    expect(familyNotesFor(view, "E-004")).toEqual({ 2: "Mamma sier nei." });
    expect(familyNotesFor({ credit: null } as unknown as PlayerView, "E-004")).toEqual({});
  });
});
