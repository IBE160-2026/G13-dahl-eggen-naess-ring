import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import { EVENT_VIEW } from "@/shared/test/fixtures/envelopes";
import { EventScreen, FACTS_LABEL } from "./EventScreen";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));
const sendAction = vi.fn();
vi.mock("@/shared/api/game", () => ({
  sendAction: (...args: unknown[]) => sendAction(...args),
}));

afterEach(() => {
  replace.mockReset();
  sendAction.mockReset();
});

const NBSP = " ";
const EVENT = EVENT_VIEW.event!;

function show(props: { view?: PlayerView; pending?: boolean; chrome?: string | null } = {}) {
  const view = props.view ?? EVENT_VIEW;
  return render(
    <EventScreen
      view={view}
      event={view.event!}
      pending={props.pending ?? false}
      chrome={props.chrome ?? null}
    />,
  );
}

describe("the event screen", () => {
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
    expect(values).toEqual([
      `0${NBSP}kr`,
      `9${NBSP}000${NBSP}kr`,
      `0${NBSP}kr`,
      `−139${NBSP}kr i mnd.`,
    ]);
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

  it("a locked option is aria-disabled with a lock and reads what it lacks, and sends nothing", async () => {
    show();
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
    show({ pending: true });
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
});
