// The card warning (Story 7.6, FR-31, UX-DR27): what it shows from the view's
// `credit.card.warning`, the (i) sheet on «minstebeløpet», and what a tap sends. The send is
// mocked; the gate's wiring is HjemStatus's.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import type { PendingAction } from "@/shared/api/store";
import { QUIET_VIEW } from "@/shared/test/fixtures/envelopes";
import { pendingAction } from "@/shared/test/fixtures/pending";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { CardWarning, type CardWarningPart } from "./CardWarning";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));
const sendAction = vi.fn();
const retryNow = vi.fn();
vi.mock("@/shared/api/game", () => ({
  sendAction: (...args: unknown[]) => sendAction(...args),
  retryNow: () => retryNow(),
}));

let snapshot: { envelope: unknown } = { envelope: null };
vi.mock("@/shared/api/store", () => ({ getSnapshot: () => snapshot }));
const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

afterEach(() => {
  replace.mockReset();
  sendAction.mockReset();
  retryNow.mockReset();
  announce.mockReset();
  snapshot = { envelope: null };
});

const NBSP = " ";
const kr = (amount: string) => `${amount.replace(" ", NBSP)}${NBSP}kr`;

/** Worked example 7b as v1's texts word it: the minimum on 3 000 kr, money enough. */
const WARNING: CardWarningPart = {
  reason: "chose",
  heading: "Du valgte å betale en del av kortregningen",
  teaching:
    "Det som står igjen på kortet, får renter hver måned til det er betalt. Når hele regningen blir betalt, kommer det ingen renter.",
  rows: [
    { key: "bill", label: "Kortregningen", value: kr("3 000"), info: false },
    { key: "interest", label: "Rente denne måneden", value: kr("57"), info: false },
    { key: "left", label: "Du skylder nå", value: kr("2 757"), info: false },
    { key: "rate", label: "Rente per år", value: `22,6${NBSP}%`, info: false },
    {
      key: "minimum",
      label: "Betaler du bare minstebeløpet",
      value: `12 måneder, ${kr("3 357")} i alt, ${kr("357")} i renter`,
      info: true,
    },
  ],
  info: {
    label: "Hva er minstebeløpet?",
    title: "Minstebeløpet",
    text: "Minstebeløpet er det laveste banken krever at du betaler på kortet hver måned.",
  },
  options: [
    {
      option: "pay_full",
      text: "Betal hele regningen fremover",
      sub: "Gjelder fra neste regning.",
    },
    { option: "use_off", text: "Skru av kortet", sub: "Kjøp betales fra kontoene dine." },
    { option: "nothing", text: "Ikke gjør noe nå", sub: null },
  ],
  scene_alt: "Speilet: Mak tenker seg om.",
  marker: "Mak",
};

const VIEW: PlayerView = QUIET_VIEW;

function show(
  props: {
    warning?: CardWarningPart;
    pendingAction?: PendingAction | null;
    offline?: boolean;
    chrome?: string | null;
  } = {},
) {
  return render(
    <>
      <p id={OFFLINE_BAR_ID}>Ingen nett.</p>
      <CardWarning
        view={VIEW}
        room={null}
        warning={props.warning ?? WARNING}
        pendingAction={props.pendingAction ?? null}
        offline={props.offline ?? false}
        chrome={props.chrome ?? null}
      />
    </>,
  );
}

describe("the card warning", () => {
  it("shows the reason as the heading, the teaching line and the facts in kroner", () => {
    show();
    expect(screen.getByRole("heading", { level: 1, name: WARNING.heading })).toBeVisible();
    expect(screen.getByText(WARNING.teaching)).toBeVisible();
    expect(screen.getByTestId("scene")).toHaveAttribute("data-dim", "true");
    expect(screen.getByRole("img")).toHaveAccessibleName(WARNING.scene_alt);
    const facts = screen.getByLabelText("Kortregningen");
    const terms = within(facts)
      .getAllByRole("term")
      .map((term) => term.textContent);
    const values = within(facts)
      .getAllByRole("definition")
      .map((value) => value.textContent);
    expect(terms).toEqual(WARNING.rows.map((row) => row.label));
    expect(values).toEqual(WARNING.rows.map((row) => row.value));
    expect(screen.getByTestId("timeline")).toHaveAttribute("inert");
  });

  it("the (i) on «minstebeløpet» opens a sheet with the engine's text", async () => {
    const user = userEvent.setup();
    show();
    const info = screen.getByRole("button", { name: "Hva er minstebeløpet?" });
    expect(info).toHaveAttribute("aria-haspopup", "dialog");
    // The (i) sits in the minimum-only row's label.
    expect(info.closest("dt")).toHaveTextContent("Betaler du bare minstebeløpet");
    await user.click(info);
    const sheet = await screen.findByRole("dialog", { name: "Minstebeløpet" });
    expect(sheet).toHaveAccessibleDescription(WARNING.info.text);
    await user.click(within(sheet).getByRole("button", { name: "Skjønner" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("shows each option the engine offers, with what it does read as its description", () => {
    show();
    const payFull = screen.getByRole("button", { name: /Betal hele regningen fremover/ });
    expect(payFull).toHaveAccessibleDescription("Gjelder fra neste regning.");
    expect(payFull).not.toHaveAttribute("aria-disabled");
    const off = screen.getByRole("button", { name: /Skru av kortet/ });
    expect(off).toHaveAccessibleDescription("Kjøp betales fra kontoene dine.");
    const nothing = screen.getByRole("button", { name: /Ikke gjør noe nå/ });
    expect(nothing).not.toHaveAttribute("aria-describedby");
  });

  it("shows only the options in the view: «couldn't pay» has no «Betal hele regningen»", () => {
    show({
      warning: {
        ...WARNING,
        reason: "couldnt",
        heading: "Du kunne ikke betale hele kortregningen",
        options: WARNING.options.filter((option) => option.option === "nothing"),
      },
    });
    expect(
      screen.getByRole("heading", { level: 1, name: "Du kunne ikke betale hele kortregningen" }),
    ).toBeVisible();
    expect(screen.queryByRole("button", { name: /Betal hele regningen/ })).toBeNull();
    expect(screen.getByRole("button", { name: /Ikke gjør noe nå/ })).toBeVisible();
  });

  it("a tap sends the answer with the option and the view", async () => {
    sendAction.mockResolvedValue("sent");
    show();
    await userEvent.setup().click(screen.getByRole("button", { name: /Betal hele regningen/ }));
    expect(sendAction).toHaveBeenCalledWith(
      { type: "answer_card_warning", option: "pay_full" },
      VIEW,
    );
  });

  it("while an answer saves, that option reads «Lagrer …» and every option is locked", async () => {
    show({ pendingAction: pendingAction({ type: "answer_card_warning", option: "nothing" }) });
    const nothing = screen.getByRole("button", { name: /Lagrer/ });
    expect(nothing).toHaveTextContent("Ikke gjør noe nå");
    for (const button of screen.getAllByRole("button", { name: /regningen|kortet|noe nå/ })) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    await userEvent.setup().click(screen.getByRole("button", { name: /Skru av kortet/ }));
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("offline, every option is locked and described by the offline bar", () => {
    show({ offline: true });
    const off = screen.getByRole("button", { name: /Skru av kortet/ });
    expect(off).toHaveAttribute("aria-disabled", "true");
    expect(off).toHaveAccessibleDescription("Kjøp betales fra kontoene dine. Ingen nett.");
  });

  it("a refusal shows its chrome line under the options", () => {
    show({ chrome: "Det valget finnes ikke her." });
    expect(screen.getByText("Det valget finnes ikke her.")).toBeVisible();
  });

  it("a logged-out answer goes to the login", async () => {
    sendAction.mockResolvedValue("logged-out");
    show();
    await userEvent.setup().click(screen.getByRole("button", { name: /Ikke gjør noe nå/ }));
    expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1");
  });
});

// Story 7.4: «Spør mamma om hjelp» keeps the warning open; mum's answer, the option's new
// sub line, is announced.
describe("asking mum in the card warning", () => {
  const ASKED = "Mamma låner deg 2 757 kr.";
  const withAsk: CardWarningPart = {
    ...WARNING,
    options: [
      ...WARNING.options.slice(0, 2),
      { option: "ask_family", text: "Spør mamma om hjelp", sub: null },
      WARNING.options[2],
    ],
  };

  it("sends ask_family and announces mum's answer", async () => {
    sendAction.mockImplementation(async () => {
      const options = withAsk.options.map((o) =>
        o.option === "ask_family" ? { ...o, sub: ASKED } : o,
      );
      snapshot = { envelope: { state: { credit: { card: { warning: { options } } } } } };
      return "sent";
    });
    show({ warning: withAsk });
    await userEvent.setup().click(screen.getByRole("button", { name: /Spør mamma om hjelp/ }));
    expect(sendAction).toHaveBeenCalledWith(
      { type: "answer_card_warning", option: "ask_family" },
      VIEW,
    );
    expect(announce).toHaveBeenCalledWith(ASKED);
  });

  it("announces nothing for another answer", async () => {
    sendAction.mockResolvedValue("sent");
    show({ warning: withAsk });
    await userEvent.setup().click(screen.getByRole("button", { name: /Ikke gjør noe nå/ }));
    expect(announce).not.toHaveBeenCalled();
  });
});
