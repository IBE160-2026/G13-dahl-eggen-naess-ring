import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PendingAction } from "@/shared/api/store";
import { SETUP_VIEW } from "@/shared/test/fixtures/envelopes";
import { pendingAction } from "@/shared/test/fixtures/pending";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { GiftScreen } from "./GiftScreen";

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

function show(props: { pendingAction?: PendingAction | null; offline?: boolean } = {}) {
  return render(
    <>
      <p id={OFFLINE_BAR_ID}>Ingen nett.</p>
      <GiftScreen
        view={SETUP_VIEW}
        room={null}
        gift={SETUP_VIEW.gift!}
        pendingAction={props.pendingAction ?? null}
        offline={props.offline ?? false}
        chrome={null}
      />
    </>,
  );
}

describe("the gift screen (Story 2.8)", () => {
  it("a tap sends the gift choice with the option's index and the view", async () => {
    sendAction.mockResolvedValue("sent");
    show();
    await userEvent.setup().click(screen.getByRole("button", { name: /Spar halvparten/ }));
    expect(sendAction).toHaveBeenCalledExactlyOnceWith(
      { type: "gift_choice", option: 1 },
      SETUP_VIEW,
    );
  });

  it("a remount mid-save shows «Lagrer …» on the chosen option, every option locked", () => {
    show({ pendingAction: pendingAction({ type: "gift_choice", option: 1 }) });
    expect(screen.getByRole("button", { name: /Spar halvparten/ })).toHaveTextContent("Lagrer …");
    expect(screen.getAllByText("Lagrer …")).toHaveLength(1);
    for (const button of screen.getAllByRole("button")) {
      expect(button).toHaveAttribute("aria-disabled", "true");
    }
  });

  it("still trying: «Prøver fortsatt …» on the option, «Prøv igjen» in the chrome line", async () => {
    show({ pendingAction: pendingAction({ type: "gift_choice", option: 1 }, true) });
    expect(screen.getByRole("button", { name: /Spar halvparten/ })).toHaveTextContent(
      "Prøver fortsatt …",
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(retryNow).toHaveBeenCalledOnce();
  });

  it("offline: every option is locked, described by the bar, and a tap sends nothing", async () => {
    show({ offline: true });
    const options = screen.getAllByRole("button");
    expect(options).toHaveLength(4);
    for (const option of options) {
      expect(option).toHaveAttribute("aria-disabled", "true");
      expect(option).toHaveAccessibleDescription("Ingen nett.");
    }
    await userEvent.setup().click(options[0]);
    expect(sendAction).not.toHaveBeenCalled();
  });
});
