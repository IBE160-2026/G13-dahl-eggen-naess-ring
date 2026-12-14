// The crisis step (Story 7.7, FR-32b, FR-31, FR-27, UX-DR27): what it shows from the view's
// `crisis.step`, what a tap sends, and family's answer read out. The send is mocked; the
// gate's wiring is HjemStatus's.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import type { PendingAction } from "@/shared/api/store";
import { QUIET_VIEW } from "@/shared/test/fixtures/envelopes";
import { pendingAction } from "@/shared/test/fixtures/pending";
import type { Disclosure, ScreenDisclosures } from "@/shared/ui/Disclosure/Disclosure";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { CrisisStep, type CrisisStepPart } from "./CrisisStep";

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

const action = (option: CrisisStepPart["options"][number]["id"]) => ({
  type: "crisis_choice" as const,
  option,
});

const STEP: CrisisStepPart = {
  event_id: "E-130",
  title: "Brukskontoen er i minus",
  text: "Det har gått mer penger ut enn inn.",
  step_text: `Det som må dekkes for å komme ut av krisen, er ${kr("1 234")}. Hva vil du gjøre først?`,
  step: 1,
  steps_max: 3,
  counter: "Valg 1 av maks 3",
  owed_label: "Dette må dekkes for at krisen skal være over",
  owed: 1234,
  owed_text: kr("1 234"),
  triggers_label: "Dette gjelder nå",
  triggers: ["Brukskontoen er i minus."],
  warning: null,
  options_label: "Hva vil du gjøre?",
  options: [
    {
      id: "sell",
      label: "Selg mopeden",
      lands: "Skjer nå",
      amount: 8152,
      amount_text: kr("8 152"),
      note: null,
      action: action("sell"),
    },
    {
      id: "lower_spending",
      label: "Bruk mindre penger fra neste måned",
      lands: "Gjelder fra mai",
      amount: null,
      amount_text: null,
      note: null,
      action: action("lower_spending"),
    },
    {
      id: "ask_family",
      label: "Spør mamma om hjelp",
      lands: "Skjer nå",
      amount: null,
      amount_text: null,
      note: null,
      action: action("ask_family"),
    },
    {
      id: "ignore",
      label: "Ikke gjør noe nå",
      lands: "Skjer nå",
      amount: null,
      amount_text: null,
      note: null,
      action: action("ignore"),
    },
  ],
  scene_alt: "Speilet: Mak tenker seg om.",
  marker: "Mak",
};

const VIEW: PlayerView = QUIET_VIEW;

function show(
  props: {
    step?: CrisisStepPart;
    pendingAction?: PendingAction | null;
    offline?: boolean;
    chrome?: string | null;
    disclosures?: ScreenDisclosures;
  } = {},
) {
  return render(
    <>
      <p id={OFFLINE_BAR_ID}>Ingen nett.</p>
      <CrisisStep
        view={VIEW}
        room={null}
        step={props.step ?? STEP}
        pendingAction={props.pendingAction ?? null}
        offline={props.offline ?? false}
        chrome={props.chrome ?? null}
        disclosures={props.disclosures}
      />
    </>,
  );
}

describe("the crisis step", () => {
  it("shows the event, the counter, the step's text, what is owed and the triggers", () => {
    show();
    expect(screen.getByRole("heading", { level: 1, name: STEP.title })).toBeVisible();
    expect(screen.getByText(STEP.counter)).toBeVisible();
    expect(screen.getByText(STEP.text)).toBeVisible();
    expect(screen.getByText(STEP.step_text)).toBeVisible();
    expect(screen.getByText(STEP.owed_label).nextSibling).toHaveTextContent(STEP.owed_text);
    expect(screen.getByText("Brukskontoen er i minus.")).toBeVisible();
    expect(screen.getByTestId("scene")).toHaveAttribute("data-dim", "true");
    expect(screen.getByTestId("timeline")).toHaveAttribute("inert");
  });

  it("shows three step pills, hidden from screen readers, the steps reached filled", () => {
    const { container } = show({ step: { ...STEP, step: 2 } });
    const pills = container.querySelectorAll("ol[aria-hidden='true'] li");
    expect([...pills].map((pill) => pill.getAttribute("data-reached"))).toEqual([
      "true",
      "true",
      "false",
    ]);
  });

  it("shows each option with what it brings and when it lands as its description", () => {
    show();
    const sell = screen.getByRole("button", { name: /Selg mopeden/ });
    expect(sell).toHaveTextContent(kr("8 152"));
    expect(sell).toHaveAccessibleDescription("Skjer nå");
    const lower = screen.getByRole("button", { name: /Bruk mindre penger/ });
    expect(lower).toHaveAccessibleDescription("Gjelder fra mai");
    expect(screen.getAllByRole("button", { name: /./ })).toHaveLength(STEP.options.length);
  });

  it("shows the card warning's figures first when the warning is due this month", () => {
    show({
      step: {
        ...STEP,
        warning: {
          heading: "Kortregningen denne måneden",
          rows: [{ key: "bill", label: "Kortregningen", value: kr("3 000"), info: false }],
          info: { label: "Hva er minstebeløpet?", title: "Minstebeløpet", text: "Minstebeløpet." },
        },
      },
    });
    const warning = screen.getByRole("region", { name: "Kortregningen denne måneden" });
    expect(within(warning).getByRole("term")).toHaveTextContent("Kortregningen");
    expect(within(warning).getByRole("definition")).toHaveTextContent(kr("3 000"));
  });

  it("the warning's (i) on «minstebeløpet» opens a sheet with the engine's text (FR-31)", async () => {
    const user = userEvent.setup();
    show({
      step: {
        ...STEP,
        warning: {
          heading: "Kortregningen denne måneden",
          rows: [
            { key: "bill", label: "Kortregningen", value: kr("3 000"), info: false },
            { key: "minimum", label: "Betaler du bare minstebeløpet", value: "26 mnd", info: true },
          ],
          info: {
            label: "Hva er minstebeløpet?",
            title: "Minstebeløpet",
            text: "Minstebeløpet er …",
          },
        },
      },
    });
    const info = screen.getByRole("button", { name: "Hva er minstebeløpet?" });
    expect(info).toHaveAttribute("aria-haspopup", "dialog");
    expect(info.closest("dt")).toHaveTextContent("Betaler du bare minstebeløpet");
    await user.click(info);
    const sheet = await screen.findByRole("dialog", { name: "Minstebeløpet" });
    expect(sheet).toHaveAccessibleDescription("Minstebeløpet er …");
    await user.click(within(sheet).getByRole("button", { name: "Skjønner" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("a tap sends `crisis_choice` with the option and the view", async () => {
    sendAction.mockResolvedValue("sent");
    show();
    await userEvent.setup().click(screen.getByRole("button", { name: /Ikke gjør noe nå/ }));
    expect(sendAction).toHaveBeenCalledWith({ type: "crisis_choice", option: "ignore" }, VIEW);
    expect(announce).not.toHaveBeenCalled();
  });

  it("after asking family, family's answer is read out", async () => {
    sendAction.mockResolvedValue("sent");
    const asked = STEP.options.map((option) =>
      option.id === "ask_family" ? { ...option, note: "Mamma kan låne deg alt." } : option,
    );
    snapshot = { envelope: { state: { crisis: { step: { ...STEP, options: asked } } } } };
    show();
    await userEvent.setup().click(screen.getByRole("button", { name: /Spør mamma/ }));
    expect(announce).toHaveBeenCalledWith("Mamma kan låne deg alt.");
  });

  it("family's stored answer shows under «Spør mamma om hjelp»", () => {
    const asked = STEP.options.map((option) =>
      option.id === "ask_family" ? { ...option, note: "Mamma sier nei denne gangen." } : option,
    );
    show({ step: { ...STEP, options: asked } });
    expect(screen.getByRole("button", { name: /Spør mamma/ })).toHaveAccessibleDescription(
      "Skjer nå Mamma sier nei denne gangen.",
    );
  });

  it("while a step saves, that option reads «Lagrer …» and every option is locked", async () => {
    show({ pendingAction: pendingAction({ type: "crisis_choice", option: "ignore" }) });
    expect(screen.getByRole("button", { name: /Lagrer/ })).toHaveTextContent("Ikke gjør noe nå");
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    await userEvent.setup().click(screen.getByRole("button", { name: /Selg mopeden/ }));
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("offline, every option is locked and described by the offline bar", () => {
    show({ offline: true });
    const sell = screen.getByRole("button", { name: /Selg mopeden/ });
    expect(sell).toHaveAttribute("aria-disabled", "true");
    expect(sell).toHaveAccessibleDescription("Skjer nå Ingen nett.");
  });

  it("a refusal shows its chrome line under the options", () => {
    show({ chrome: "Det valget finnes ikke her." });
    expect(screen.getByText("Det valget finnes ikke her.")).toBeVisible();
  });

  it("a logged-out step goes to the login", async () => {
    sendAction.mockResolvedValue("logged-out");
    show();
    await userEvent.setup().click(screen.getByRole("button", { name: /Ikke gjør noe nå/ }));
    expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1");
  });
});

// «Forenklet» D20 (#426): the engine lists it on the screen `crisis` while the step offers the
// payment plan; /hjem passes the screen's disclosures in.
const D20: Disclosure = {
  id: "D20",
  screen: "crisis",
  label: "Forenklet",
  title: "Nedbetalingsplan",
  text: "I spillet er nedbetalingsplanen enklere enn i virkeligheten.",
  seen: false,
};

describe("the crisis step, «Forenklet» D20 (issue 426)", () => {
  it("shows D20 as a note under the event's text, with no (i)", () => {
    show({ disclosures: { screen: "crisis", note: D20, seen: [] } });
    const note = screen.getByRole("note", { name: "Forenklet" });
    expect(note).toHaveAttribute("data-disclosure", "D20");
    expect(note).toHaveTextContent(D20.text);
    expect(screen.getByText(STEP.text).nextElementSibling).toBe(note);
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
  });

  it("once seen, D20 is behind the (i) beside the h1", () => {
    show({ disclosures: { screen: "crisis", note: null, seen: [{ ...D20, seen: true }] } });
    const h1 = screen.getByRole("heading", { level: 1, name: STEP.title });
    const info = screen.getByRole("button", { name: `Forenklet: ${D20.title}` });
    expect(info.parentElement).toBe(h1.parentElement);
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
  });

  it("shows neither when left out", () => {
    show();
    expect(screen.queryByRole("note", { name: "Forenklet" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
  });
});
