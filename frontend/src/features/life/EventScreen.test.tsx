import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import type { PendingAction } from "@/shared/api/store";
import { EVENT_VIEW } from "@/shared/test/fixtures/envelopes";
import { pendingAction } from "@/shared/test/fixtures/pending";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { EventScreen, FACTS_LABEL } from "./EventScreen";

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

const NBSP = " ";
const EVENT = EVENT_VIEW.event!;
// ci-hendelse pays the repair from savings (Story 3.4), so its options are all pickable. A
// locked option is the engine's when the current account and savings can't cover it; this
// view locks the repair with the engine's «Mangler» as it would.
const LOCKED_VIEW: PlayerView = {
  ...EVENT_VIEW,
  event: {
    ...EVENT,
    options: EVENT.options.map((option) =>
      option.option === 0
        ? { ...option, locked: true, missing_text: `Mangler 2${NBSP}500${NBSP}kr` }
        : option,
    ),
  },
};

function show(
  props: {
    view?: PlayerView;
    pendingAction?: PendingAction | null;
    offline?: boolean;
    chrome?: string | null;
    earlier?: { label: string; text: string } | null;
  } = {},
) {
  const view = props.view ?? EVENT_VIEW;
  return render(
    <>
      <p id={OFFLINE_BAR_ID}>Ingen nett.</p>
      <EventScreen
        view={view}
        room={null}
        event={view.event!}
        pendingAction={props.pendingAction ?? null}
        offline={props.offline ?? false}
        chrome={props.chrome ?? null}
        earlier={props.earlier ?? null}
      />
    </>,
  );
}

describe("the event screen", () => {
  it("shows «Tidligere valg» under the event's text for a follow-up (Story 9.2)", () => {
    const earlier = { label: "Tidligere valg", text: "Du valgte «Låne Jonas pengene» i mai." };
    const { container } = show({ earlier });
    const note = container.querySelector("[data-note='past-choice']")!;
    expect(note.textContent).toBe("Tidligere valg: Du valgte «Låne Jonas pengene» i mai.");
    const text = screen.getByText(EVENT.text);
    expect(text.compareDocumentPosition(note) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(note.closest("[aria-live]")).toBeNull();
  });

  it("shows no note for an event that isn't a follow-up", () => {
    const { container } = show();
    expect(container.querySelector("[data-note='past-choice']")).toBeNull();
  });

  it("shows the dimmed mirror, the heading, the text and the four facts from the view", () => {
    show();
    expect(screen.getByRole("heading", { level: 1, name: "Hva gjør du?" })).toBeVisible();
    expect(screen.getByText(EVENT.text)).toBeVisible();
    const images = screen.getAllByRole("img");
    expect(images).toHaveLength(1);
    expect(images[0]).toHaveAccessibleName("Speilet: Mak tenker seg om.");
    expect(screen.getByTestId("scene")).toHaveAttribute("data-dim", "true");
    expect(screen.getByTestId("scene-marker")).toHaveTextContent("Mak");
    const facts = screen.getByLabelText(FACTS_LABEL);
    const terms = within(facts)
      .getAllByRole("term")
      .map((term) => term.textContent);
    const values = within(facts)
      .getAllByRole("definition")
      .map((value) => value.textContent);
    expect(terms).toEqual(["Brukskonto", "Sparekonto", "Gjeld", "Faste utgifter"]);
    // The texts come from the view as the engine wrote them (AD-13).
    expect(values).toEqual(EVENT.facts.map((fact) => fact.text));
    expect(values[0]).toBe(`0${NBSP}kr`);
    // The timeline is inert and «Meny» is the only link (AD-17).
    expect(screen.getByTestId("timeline")).toHaveAttribute("inert");
    expect(screen.getAllByRole("link")).toHaveLength(1);
  });

  it("shows every option with its signed kroner as a button", () => {
    show();
    const buttons = screen.getAllByRole("button");
    expect(buttons).toHaveLength(2);
    expect(buttons[0]).toHaveAccessibleName(`Reparere skjermen nå −2${NBSP}500${NBSP}kr`);
    expect(buttons[1]).toHaveAccessibleName(`Leve med sprekkene 0${NBSP}kr`);
  });

  it("an option savings can pay is pickable with no lock and nothing missing (ci-hendelse)", () => {
    show();
    const repair = screen.getByRole("button", { name: /Reparere skjermen nå/ });
    expect(repair).not.toHaveAttribute("aria-disabled");
    expect(repair).not.toHaveAttribute("aria-describedby");
    expect(repair.querySelector('[data-icon="lock"]')).toBeNull();
  });

  it("a locked option is aria-disabled with a lock and reads what it lacks, and sends nothing", async () => {
    show({ view: LOCKED_VIEW });
    const repair = screen.getByRole("button", { name: /Reparere skjermen nå/ });
    expect(repair).toHaveAttribute("aria-disabled", "true");
    expect(repair).not.toBeDisabled();
    expect(repair).toHaveAccessibleDescription(`Mangler 2${NBSP}500${NBSP}kr`);
    expect(repair.querySelector('[data-icon="lock"]')).not.toBeNull();
    await userEvent.setup().click(repair);
    expect(sendAction).not.toHaveBeenCalled();
    const live = screen.getByRole("button", { name: /Leve med sprekkene/ });
    expect(live).not.toHaveAttribute("aria-disabled");
    expect(live).not.toHaveAttribute("aria-describedby");
    expect(live.querySelector('[data-icon="lock"]')).toBeNull();
  });

  it("a tap sends the event choice with the option's index and the view", async () => {
    sendAction.mockResolvedValue("ok");
    show();
    await userEvent.setup().click(screen.getByRole("button", { name: /Leve med sprekkene/ }));
    expect(sendAction).toHaveBeenCalledOnce();
    expect(sendAction).toHaveBeenCalledWith({ type: "event_choice", option: 1 }, EVENT_VIEW);
  });

  it("while a choice is saving, every option is aria-disabled and a tap sends nothing", async () => {
    show({ pendingAction: pendingAction({ type: "event_choice", option: 1 }) });
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
    await userEvent.setup().click(screen.getByRole("button", { name: /Leve med sprekkene/ }));
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("a 401 on the choice goes to the login page", async () => {
    sendAction.mockResolvedValue("logged-out");
    show();
    await userEvent.setup().click(screen.getByRole("button", { name: /Leve med sprekkene/ }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
  });

  it("shows the chrome line under the options", () => {
    show({ chrome: "Noe gikk galt." });
    expect(screen.getByText("Noe gikk galt.")).toBeVisible();
  });

  it("a remount mid-save shows «Lagrer …» on the chosen option, then «Prøver fortsatt …»", async () => {
    const user = userEvent.setup();
    const { unmount } = show({ pendingAction: pendingAction({ type: "event_choice", option: 1 }) });
    expect(screen.getByRole("button", { name: /Leve med sprekkene/ })).toHaveTextContent(
      "Lagrer …",
    );
    expect(screen.getAllByText("Lagrer …")).toHaveLength(1);
    unmount();
    show({ pendingAction: pendingAction({ type: "event_choice", option: 1 }, true) });
    expect(screen.getByRole("button", { name: /Leve med sprekkene/ })).toHaveTextContent(
      "Prøver fortsatt …",
    );
    await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(retryNow).toHaveBeenCalledOnce();
  });

  it("offline: every option is locked, described by the bar, and a tap sends nothing", async () => {
    show({ view: LOCKED_VIEW, offline: true });
    const live = screen.getByRole("button", { name: /Leve med sprekkene/ });
    expect(live).toHaveAttribute("aria-disabled", "true");
    expect(live).toHaveAccessibleDescription("Ingen nett.");
    expect(
      screen.getByRole("button", { name: /Reparere skjermen nå/ }),
    ).toHaveAccessibleDescription(`Mangler 2${NBSP}500${NBSP}kr Ingen nett.`);
    await userEvent.setup().click(live);
    expect(sendAction).not.toHaveBeenCalled();
  });
});

// Story 7.4 (FR-27): an option whose `action` is `ask_family` sends credit's action, and
// family's answer (`notes`) is a meta line under it that the option reads.
describe("asking family in an event", () => {
  const FAMILY_VIEW: PlayerView = {
    ...EVENT_VIEW,
    event: {
      ...EVENT,
      options: [
        ...EVENT.options,
        {
          ...EVENT.options[1],
          option: EVENT.options.length,
          text: "Spør mamma om hjelp",
          action: "ask_family",
        },
      ],
    },
  };
  const ASK = EVENT.options.length;

  const NO = "Mamma kan ikke hjelpe deg denne gangen.";

  function showFamily(notes: Record<number, string> = {}, pending: PendingAction | null = null) {
    return render(
      <EventScreen
        view={FAMILY_VIEW}
        room={null}
        event={FAMILY_VIEW.event!}
        notes={notes}
        notesAfter={(now) => (now.event ? { [ASK]: NO } : {})}
        pendingAction={pending}
        offline={false}
        chrome={null}
      />,
    );
  }

  it("sends ask_family for the family option and event_choice for the others", async () => {
    sendAction.mockResolvedValue("sent");
    showFamily();
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /Spør mamma om hjelp/ }));
    expect(sendAction).toHaveBeenLastCalledWith({ type: "ask_family", option: ASK }, FAMILY_VIEW);
    await user.click(screen.getByRole("button", { name: /Reparere skjermen nå/ }));
    expect(sendAction).toHaveBeenLastCalledWith({ type: "event_choice", option: 0 }, FAMILY_VIEW);
  });

  it("shows family's answer under the option, read as its description", () => {
    showFamily({ [ASK]: "Mamma sier nei denne gangen." });
    const option = screen.getByRole("button", { name: /Spør mamma om hjelp/ });
    expect(option).toHaveAccessibleDescription("Mamma sier nei denne gangen.");
    expect(option).not.toHaveAttribute("aria-disabled");
  });

  it("announces mum's answer while the event stays open, and nothing once it closed", async () => {
    sendAction.mockImplementation(async () => {
      snapshot = { envelope: { state: FAMILY_VIEW } };
      return "sent";
    });
    showFamily();
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /Spør mamma om hjelp/ }));
    expect(announce).toHaveBeenCalledWith(NO);
    announce.mockReset();
    sendAction.mockImplementation(async () => {
      snapshot = { envelope: { state: { ...FAMILY_VIEW, event: null } } };
      return "sent";
    });
    await user.click(screen.getByRole("button", { name: /Spør mamma om hjelp/ }));
    expect(announce).not.toHaveBeenCalled();
  });

  it("reads «Lagrer …» on the family option while it saves", () => {
    showFamily({}, pendingAction({ type: "ask_family", option: ASK }));
    const option = screen.getByRole("button", { name: /Spør mamma om hjelp/ });
    expect(option).toHaveTextContent("Lagrer");
    expect(option).toHaveAttribute("aria-disabled", "true");
  });
});
