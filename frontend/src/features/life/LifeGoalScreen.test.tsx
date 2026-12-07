import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import type { PendingAction } from "@/shared/api/store";
import { NONE_VIEW } from "@/shared/test/fixtures/envelopes";
import { pendingAction } from "@/shared/test/fixtures/pending";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { LifeGoalScreen } from "./LifeGoalScreen";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));
const sendAction = vi.fn();
const retryNow = vi.fn();
vi.mock("@/shared/api/game", () => ({
  sendAction: (...args: unknown[]) => sendAction(...args),
  retryNow: () => retryNow(),
}));

afterEach(() => {
  replace.mockReset();
  sendAction.mockReset();
  retryNow.mockReset();
});

const SAVING_DEBT_FREE = pendingAction({
  type: "start",
  life_goal: "debt_free",
  library_version: "v1",
});

type Props = { pendingAction?: PendingAction | null; offline?: boolean; chrome?: string | null };

function screenWith(props: Props = {}) {
  const view: PlayerView = NONE_VIEW;
  return (
    <>
      <p id={OFFLINE_BAR_ID}>Ingen nett.</p>
      <LifeGoalScreen
        view={view}
        start={view.start!}
        pendingAction={props.pendingAction ?? null}
        offline={props.offline ?? false}
        chrome={props.chrome ?? null}
      />
    </>
  );
}

function show(props: Props = {}) {
  return render(screenWith(props));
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
    const locked = screen.getByRole("button", { name: "Velg utseende" });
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
    const confirm = screen.getByRole("button", { name: /Velg utseende/ });
    expect(confirm).toHaveFocus();
    expect(confirm).not.toHaveAttribute("aria-disabled");
  });

  it("locks confirm with «Velg et livsmål først.» until a goal is picked", async () => {
    const user = userEvent.setup();
    show();
    const locked = screen.getByRole("button", { name: "Velg utseende" });
    expect(locked).toHaveAttribute("aria-disabled", "true");
    expect(locked).toHaveAccessibleDescription("Velg et livsmål først.");
    await user.click(locked);
    expect(sendAction).not.toHaveBeenCalled();

    await user.click(screen.getByRole("radio", { name: /En stor opplevelse/ }));
    const confirm = screen.getByRole("button", { name: /Velg utseende/ });
    expect(confirm).not.toHaveAttribute("aria-disabled");
    sendAction.mockResolvedValue("sent");
    await user.click(confirm);
    expect(sendAction).toHaveBeenCalledExactlyOnceWith(
      {
        type: "start",
        life_goal: "experience",
        library_version: NONE_VIEW.start!.library_version,
      },
      NONE_VIEW,
    );
  });

  it("while saving: «Lagrer …» on the confirm, every control locked, radio changes ignored", async () => {
    const user = userEvent.setup();
    const { rerender } = show();
    await user.click(screen.getByRole("radio", { name: /Ingen gjeld/ }));
    rerender(screenWith({ pendingAction: SAVING_DEBT_FREE }));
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
    await user.click(screen.getByRole("button", { name: /Velg utseende/ }));
    await vi.waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
  });

  it("a remount mid-save shows the goal being saved, checked, and «Lagrer …»", () => {
    show({ pendingAction: SAVING_DEBT_FREE });
    expect(screen.getByRole("radio", { name: /Ingen gjeld/ })).toBeChecked();
    expect(screen.getByRole("button", { name: "Lagrer …" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
  });

  it("still trying: «Prøver fortsatt …» on the confirm and «Prøv igjen» in the chrome line", async () => {
    const user = userEvent.setup();
    show({ pendingAction: pendingAction(SAVING_DEBT_FREE.action, true) });
    expect(screen.getByRole("button", { name: "Prøver fortsatt …" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(retryNow).toHaveBeenCalledOnce();
  });

  it("offline: the goals and the confirm are locked, described by the bar, and send nothing", async () => {
    const user = userEvent.setup();
    const { rerender } = show();
    await user.click(screen.getByRole("radio", { name: /Ingen gjeld/ }));
    rerender(screenWith({ offline: true }));
    for (const radio of screen.getAllByRole("radio")) {
      expect(radio).toHaveAttribute("aria-disabled", "true");
      expect(radio).toHaveAccessibleDescription("Ingen nett.");
    }
    const confirm = screen.getByRole("button", { name: /Velg utseende/ });
    expect(confirm).toHaveAttribute("aria-disabled", "true");
    expect(confirm).toHaveAccessibleDescription("Ingen nett.");
    await user.click(confirm);
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("offline with no goal picked: the confirm reads its reason and the offline bar", () => {
    show({ offline: true });
    const locked = screen.getByRole("button", { name: "Velg utseende" });
    expect(locked).toHaveAttribute("aria-disabled", "true");
    expect(locked).toHaveAccessibleDescription("Velg et livsmål først. Ingen nett.");
  });
});
