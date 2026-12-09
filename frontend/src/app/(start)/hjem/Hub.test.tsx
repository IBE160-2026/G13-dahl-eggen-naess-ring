// The hub's CTA under Story 2.8's rules (#254): it reads the pending action and `offline`
// from the game store as the other screens do. The flows through the whole game root are
// in HjemStatus.test.tsx.
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PendingAction } from "@/shared/api/store";
import { HUB_VIEW, INTEREST_CHIP } from "@/shared/test/fixtures/envelopes";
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

describe("Hub, the wellbeing tile (Story 2.7)", () => {
  it("shows the tile after «Denne måneden» when the view has wellbeing", () => {
    show();
    const month = screen.getByRole("region", { name: "Denne måneden" });
    const tile = screen.getByRole("region", { name: "Trivsel" });
    expect(month.compareDocumentPosition(tile) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(tile).toHaveTextContent("81/100 Det går bra");
  });

  it("shows no tile when the view has none", () => {
    render(
      <Hub
        view={{ ...HUB_VIEW, wellbeing: null }}
        hub={HUB_VIEW.hub!}
        pendingAction={null}
        offline={false}
        chrome={null}
      />,
    );
    expect(screen.queryByRole("region", { name: "Trivsel" })).toBeNull();
  });
});

describe("Hub, «Denne måneden»'s chips (Story 3.1)", () => {
  const withChip = { ...HUB_VIEW.hub!, chips: [INTEREST_CHIP] };

  it("shows no chip when the engine sends none", () => {
    show();
    expect(screen.queryByRole("button", { name: /rente/ })).toBeNull();
  });

  it("shows the interest chip under the sentence; it opens the interest sheet", async () => {
    render(
      <Hub view={HUB_VIEW} hub={withChip} pendingAction={null} offline={false} chrome={null} />,
    );
    const month = screen.getByRole("region", { name: "Denne måneden" });
    const chip = within(month).getByRole("button", { name: INTEREST_CHIP.text });
    expect(chip).toHaveAttribute("aria-haspopup", "dialog");
    expect(month.textContent?.indexOf(HUB_VIEW.hub!.summary)).toBeLessThan(
      month.textContent!.indexOf(INTEREST_CHIP.text),
    );
    await userEvent.setup().click(chip);
    const sheet = screen.getByRole("dialog", { name: "Rente" });
    const sheetPart = INTEREST_CHIP.sheet!;
    const lines = within(sheet)
      .getAllByRole("listitem")
      .map((item) => item.textContent);
    expect(lines).toEqual(sheetPart.lines);
    expect(sheet.textContent).toContain(sheetPart.intro);
    expect(sheet.textContent).toContain(sheetPart.pointer);
    expect(sheet.textContent).toContain(sheetPart.bsu);
    // The whole text is read with the title when the sheet opens (#323); the button is not.
    expect(sheet).toHaveAccessibleDescription(
      [sheetPart.intro, ...sheetPart.lines, sheetPart.pointer, sheetPart.bsu].join(" "),
    );
    // The pointer and the BSU line are sentences, not links.
    expect(within(sheet).queryByRole("link")).toBeNull();
    await userEvent.setup().click(within(sheet).getByRole("button", { name: "Skjønner" }));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("the open sheet follows the view: a newer chip's lines, closed when the chip is gone", async () => {
    const hubWith = (chips: typeof withChip.chips) => (
      <Hub
        view={HUB_VIEW}
        hub={{ ...withChip, chips }}
        pendingAction={null}
        offline={false}
        chrome={null}
      />
    );
    const { rerender } = render(hubWith([INTEREST_CHIP]));
    await userEvent.setup().click(screen.getByRole("button", { name: INTEREST_CHIP.text }));
    // A newer view (another device, another month) carries another calculation.
    const newer = {
      ...INTEREST_CHIP,
      sheet: { ...INTEREST_CHIP.sheet!, lines: ["1 kr", "× 1 %", "÷ 12 måneder", "≈ 0 kr"] },
    };
    rerender(hubWith([newer]));
    const lines = within(screen.getByRole("dialog", { name: "Rente" }))
      .getAllByRole("listitem")
      .map((item) => item.textContent);
    expect(lines).toEqual(newer.sheet.lines);
    // The chip is gone: the sheet closes, and a later chip doesn't open it again.
    rerender(hubWith([]));
    expect(screen.queryByRole("dialog")).toBeNull();
    rerender(hubWith([INTEREST_CHIP]));
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
