import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import { NONE_VIEW } from "@/shared/test/fixtures/envelopes";
import { LifeGoalScreen } from "./LifeGoalScreen";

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

function show(props: { pending?: boolean; chrome?: string | null } = {}) {
  const view: PlayerView = NONE_VIEW;
  return render(
    <LifeGoalScreen
      view={view}
      start={view.start!}
      pending={props.pending ?? false}
      chrome={props.chrome ?? null}
    />,
  );
}

describe("the life-goal screen", () => {
  it("shows the engine's texts and three goals in one radio group with the legend «Livsmål»", () => {
    show();
    expect(screen.getByRole("heading", { level: 1, name: "Hei, Mak" })).toBeInTheDocument();
    expect(screen.getByText("Hva vil du ha klart når du fyller 20?")).toBeInTheDocument();
    const group = screen.getByRole("group", { name: "Livsmål" });
    const radios = within(group).getAllByRole("radio");
    expect(radios).toHaveLength(3);
    expect(new Set(radios.map((r) => r.getAttribute("name")))).toEqual(new Set(["life_goal"]));
    // The engine's text as it is, no-break spaces included.
    const exact = { normalizer: (text: string) => text };
    expect(within(group).getByText("100\u00a0000\u00a0kr", exact)).toBeInTheDocument();
    expect(within(group).getByText("Spart når du er 20")).toBeInTheDocument();
  });

  it("can be tabbed through: Meny, the goal group, then the locked confirm with its reason", async () => {
    const user = userEvent.setup();
    show();
    await user.tab();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveFocus();
    await user.tab();
    expect(screen.getByRole("radio", { name: /Spare til noe stort/ })).toHaveFocus();
    await user.tab();
    const locked = screen.getByRole("button", { name: "Start som 15-åring" });
    expect(locked).toHaveFocus();
    expect(locked).toHaveAttribute("aria-disabled", "true");
    expect(locked).toHaveAccessibleDescription("Velg et livsmål først.");

    // Back into the group (with none picked, Shift+Tab lands on the last goal), pick it
    // with the keyboard, and the confirm unlocks.
    await user.tab({ shift: true });
    const last = screen.getByRole("radio", { name: /En stor opplevelse/ });
    expect(last).toHaveFocus();
    await user.keyboard(" ");
    expect(last).toBeChecked();
    await user.tab();
    const confirm = screen.getByRole("button", { name: /Start som 15-åring/ });
    expect(confirm).toHaveFocus();
    expect(confirm).not.toHaveAttribute("aria-disabled");
  });

  it("locks confirm with «Velg et livsmål først.» until a goal is picked", async () => {
    const user = userEvent.setup();
    show();
    const locked = screen.getByRole("button", { name: "Start som 15-åring" });
    expect(locked).toHaveAttribute("aria-disabled", "true");
    expect(locked).toHaveAccessibleDescription("Velg et livsmål først.");
    await user.click(locked);
    expect(sendAction).not.toHaveBeenCalled();

    await user.click(screen.getByRole("radio", { name: /En stor opplevelse/ }));
    const confirm = screen.getByRole("button", { name: /Start som 15-åring/ });
    expect(confirm).not.toHaveAttribute("aria-disabled");
    sendAction.mockResolvedValue("sent");
    await user.click(confirm);
    expect(sendAction).toHaveBeenCalledExactlyOnceWith(
      { type: "start", life_goal: "experience", library_version: "v1" },
      NONE_VIEW,
    );
  });

  it("while saving: «Lagrer …» on the confirm, every control locked, radio changes ignored", async () => {
    const user = userEvent.setup();
    const { rerender } = show();
    await user.click(screen.getByRole("radio", { name: /Ingen gjeld/ }));
    rerender(
      <LifeGoalScreen view={NONE_VIEW} start={NONE_VIEW.start!} pending={true} chrome={null} />,
    );
    const saving = screen.getByRole("button", { name: "Lagrer …" });
    expect(saving).toHaveAttribute("aria-disabled", "true");
    for (const radio of screen.getAllByRole("radio")) {
      expect(radio).toHaveAttribute("aria-disabled", "true");
    }
    await user.click(screen.getByRole("radio", { name: /Spare til noe stort/ }));
    expect(screen.getByRole("radio", { name: /Ingen gjeld/ })).toBeChecked();
    await user.click(saving);
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("keeps focus on the radio when a goal is picked", async () => {
    const user = userEvent.setup();
    show();
    const radio = screen.getByRole("radio", { name: /Ingen gjeld/ });
    await user.click(radio);
    expect(radio).toHaveFocus();
    await user.keyboard("{ArrowDown}");
    expect(screen.getByRole("radio", { name: /En stor opplevelse/ })).toHaveFocus();
  });

  it("shows the chrome line", () => {
    show({ chrome: "Tallene i spillet er oppdatert. Se over og velg på nytt." });
    expect(
      screen.getByText("Tallene i spillet er oppdatert. Se over og velg på nytt."),
    ).toBeInTheDocument();
  });

  it("goes to the login page when the start finds the player logged out", async () => {
    const user = userEvent.setup();
    sendAction.mockResolvedValue("logged-out");
    show();
    await user.click(screen.getByRole("radio", { name: /Ingen gjeld/ }));
    await user.click(screen.getByRole("button", { name: /Start som 15-åring/ }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
  });
});
