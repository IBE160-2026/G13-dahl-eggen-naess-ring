import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import {
  APRIL_DONE_VIEW,
  HUB_VIEW,
  LAST_MONTH_VIEW,
  envelope,
  withSeenDisclosures,
} from "@/shared/test/fixtures/envelopes";
import { getGameAnswer, HjemStatus, reset, expectHub } from "./hjemStatusTestkit";

// «Skjønner» stores the id in the page session, as a 204 does (`acknowledgeDisclosure`).
vi.mock("@/shared/api/disclosures", async () => {
  const store = await import("@/shared/api/store");
  return {
    acknowledgeDisclosure: async (id: string) => {
      store.seeDisclosure(id);
      return "ok";
    },
  };
});

type CrisisStepPart = NonNullable<NonNullable<PlayerView["crisis"]>["step"]>;

// A crisis step offering the payment plan, with D20 listed on the screen `crisis` (#426). The
// view's other parts come from the last-month dump; only the step and D20 are test data, since
// the CI lives never take a card, so no dump has the step.
const STEP: CrisisStepPart = {
  event_id: "E-131",
  title: "Kortregningen er ikke betalt",
  text: "Du har ikke betalt minstebeløpet på kortet.",
  step_text: "Hva vil du gjøre først?",
  step: 1,
  steps_max: 3,
  counter: "Valg 1 av maks 3",
  owed_label: "Dette må dekkes",
  owed: 4000,
  owed_text: "4 000 kr",
  triggers_label: "Dette gjelder nå",
  triggers: [],
  warning: null,
  options_label: "Hva vil du gjøre?",
  options: [
    {
      id: "payment_plan",
      label: "Del opp hele kortgjelden",
      lands: "Gjelder fra neste måned",
      amount: null,
      amount_text: null,
      note: null,
      action: { type: "crisis_choice", option: "payment_plan" },
    },
    {
      id: "ignore",
      label: "Ikke gjør noe nå",
      lands: "Skjer nå",
      amount: null,
      amount_text: null,
      note: null,
      action: { type: "crisis_choice", option: "ignore" },
    },
  ],
  scene_alt: "Speilet.",
  marker: "Mak",
};
const D20 = {
  id: "D20",
  screen: "crisis" as const,
  label: "Forenklet",
  title: "Nedbetalingsplan",
  text: "Nedbetalingsplanen er enklere i spillet.",
  seen: false,
};
const CRISIS_STEP_VIEW: PlayerView = {
  ...LAST_MONTH_VIEW,
  pending: "crisis_step",
  crisis: { ...LAST_MONTH_VIEW.crisis!, step: STEP, ended: null },
  explain: {
    ...LAST_MONTH_VIEW.explain!,
    disclosures: [...LAST_MONTH_VIEW.explain!.disclosures, D20],
  },
};

describe("/hjem, «Forenklet» (Story 9.3)", () => {
  it("shows the hub's first disclosure after «Denne måneden», and the seen ones behind its (i)", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(APRIL_DONE_VIEW) });
    const { unmount } = render(<HjemStatus />);
    await expectHub("Hjem, april");
    const month = screen.getByRole("region", { name: "Denne måneden" });
    // The note sits after the month's section: the region keeps only the month's content, so
    // its «Skjønner» isn't one of the region's buttons (e2e penger.spec.ts counts them).
    expect(within(month).queryByRole("note")).toBeNull();
    expect(within(month).queryByRole("button", { name: "Skjønner" })).toBeNull();
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D17",
    );
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
    unmount();

    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(withSeenDisclosures(APRIL_DONE_VIEW, ["D17"])),
    });
    render(<HjemStatus />);
    await expectHub("Hjem, april");
    const again = screen.getByRole("region", { name: "Denne måneden" });
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D16",
    );
    const info = within(again).getByRole("button", { name: "Forenklet: Kalenderen" });
    expect(info.parentElement).toBe(within(again).getByRole("heading", { level: 2 }).parentElement);
  });

  it("passes D14 (time stands still while away) to the recap screen", async () => {
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: HUB_VIEW.year!.recap!.heading });
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D14",
    );
  });

  it("passes D20 to the crisis step: the note under the event's text, then the (i) by the h1", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(CRISIS_STEP_VIEW) });
    render(<HjemStatus />);
    const h1 = await screen.findByRole("heading", { level: 1, name: STEP.title });
    const note = screen.getByRole("note", { name: "Forenklet" });
    expect(note).toHaveAttribute("data-disclosure", "D20");
    expect(screen.getByText(STEP.text).nextElementSibling).toBe(note);
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();

    await userEvent.setup().click(within(note).getByRole("button", { name: "Skjønner" }));
    const info = await screen.findByRole("button", { name: `Forenklet: ${D20.title}` });
    expect(info.parentElement).toBe(h1.parentElement);
    expect(info).toHaveFocus();
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
  });
});
