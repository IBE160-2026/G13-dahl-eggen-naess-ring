// The hub's CTA under Story 2.8's rules (#254): it reads the pending action and `offline`
// from the game store as the other screens do. The flows through the whole game root are
// in HjemStatus.test.tsx.
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PendingAction } from "@/shared/api/store";
import { HUB_VIEW } from "@/shared/test/fixtures/envelopes";
import { pendingAction } from "@/shared/test/fixtures/pending";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Hub } from "./Hub";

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

const CONTINUE = { type: "continue", plan_version: 0 } as const;

function show(props: { pendingAction?: PendingAction | null; offline?: boolean } = {}) {
  return render(
    <>
      <p id={OFFLINE_BAR_ID}>Ingen nett.</p>
      <Hub
        view={HUB_VIEW}
        hub={HUB_VIEW.hub!}
        pendingAction={props.pendingAction ?? null}
        offline={props.offline ?? false}
        chrome={null}
      />
    </>,
  );
}

describe("Hub, the CTA (Story 2.8 rules)", () => {
  it("a remount mid-save reads «Lagrer …», locked, and sends nothing more", async () => {
    show({ pendingAction: pendingAction(CONTINUE) });
    const cta = screen.getByRole("button", { name: "Lagrer …" });
    expect(cta).toHaveAttribute("aria-disabled", "true");
    await userEvent.setup().click(cta);
    expect(sendAction).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Prøv igjen" })).toBeNull();
  });

  it("still trying: «Prøver fortsatt …» with «Prøv igjen» in the chrome line", async () => {
    show({ pendingAction: pendingAction(CONTINUE, true) });
    expect(screen.getByRole("button", { name: "Prøver fortsatt …" })).toHaveAttribute(
      "aria-disabled",
      "true",
    );
    await userEvent.setup().click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(retryNow).toHaveBeenCalledOnce();
  });

  it("offline: the CTA is locked, described by the bar, and sends nothing", async () => {
    show({ offline: true });
    const cta = screen.getByRole("button", { name: /Fortsett til februar/ });
    expect(cta).toHaveAttribute("aria-disabled", "true");
    expect(cta).toHaveAccessibleDescription("Ingen nett.");
    await userEvent.setup().click(cta);
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("online with nothing pending, a tap sends one continue", async () => {
    sendAction.mockResolvedValue("sent");
    show();
    const cta = screen.getByRole("button", { name: /Fortsett til februar/ });
    expect(cta).not.toHaveAttribute("aria-disabled");
    expect(cta).not.toHaveAccessibleDescription();
    await userEvent.setup().click(cta);
    expect(sendAction).toHaveBeenCalledOnce();
    expect(sendAction.mock.calls[0][0]).toEqual(CONTINUE);
  });
});
