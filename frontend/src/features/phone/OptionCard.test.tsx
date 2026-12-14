// An open option (Story 5.4): each status as the bank's row and the offer's card show it,
// and «Kjøp» sending `take_option`. #382: a paid option asks once in its confirm sheet, and
// only the sheet's button sends. The client's calls are mocked as in
// BankStatus.test.tsx; the store holds the view the option is sent from.
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import { optionTakenMessage } from "@/shared/api/messages";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { acceptEnvelope, nextSeq } from "@/shared/api/store";
import {
  EXPERIENCE,
  EXPERIENCE_CONFIRM,
  HUB_VIEW,
  envelope,
  plain,
  withOption,
  type OpenOption,
} from "@/shared/test/fixtures/envelopes";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", async () => {
  const store = await import("@/shared/api/store");
  const sequenced = async (answer: Promise<GameApiResult>) => {
    const seq = store.nextSeq();
    return { ...(await answer), seq };
  };
  return {
    getGame: async () => sequenced(Promise.reject(new Error("not in this test"))),
    fetchGame: () => sequenced(Promise.reject(new Error("not in this test"))),
    postAction: (body: GameRequest) => sequenced(postAction(body)),
  };
});

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { OptionCard } = await import("./OptionCard");
const { reset } = await import("@/shared/api/reset");

const VIEW: PlayerView = withOption(HUB_VIEW, EXPERIENCE.available);

beforeEach(() => {
  acceptEnvelope(envelope(VIEW), nextSeq());
});

afterEach(() => {
  reset();
  replace.mockReset();
  postAction.mockReset();
  announce.mockReset();
});

function show(option: OpenOption, variant: "row" | "card" = "card", offline = false) {
  const onTaken = vi.fn();
  const wrap =
    variant === "row" ? (node: React.ReactNode) => <ul>{node}</ul> : (n: React.ReactNode) => n;
  render(
    wrap(
      <OptionCard
        view={VIEW}
        option={option}
        variant={variant}
        saving={false}
        offline={offline}
        onTaken={onTaken}
      />,
    ),
  );
  return onTaken;
}

const buy = (name = "Kjøp opplevelsen Den store opplevelsen") =>
  screen.getByRole("button", { name });
const sheet = () => screen.getByRole("dialog", { name: EXPERIENCE_CONFIRM.heading });
const confirmButton = () =>
  within(sheet()).getByRole("button", { name: EXPERIENCE_CONFIRM.confirm_label });
/** The view after the experience is bought. */
function bought(): void {
  const after: PlayerView = {
    ...withOption(HUB_VIEW, EXPERIENCE.taken, []),
    state_version: VIEW.state_version + 1,
  };
  postAction.mockResolvedValue({
    kind: "ok",
    data: envelope(after, { result: { result_id: null, replayed: false } }),
  });
}

describe("OptionCard (Story 5.4)", () => {
  it("available: the name, the price, the description, the tip and «Kjøp»", () => {
    show(EXPERIENCE.available);
    expect(screen.getAllByText("Den store opplevelsen")[0]).toBeVisible();
    expect(screen.getByText(plain(EXPERIENCE.available.price_text!))).toBeInTheDocument();
    expect(screen.getByText(EXPERIENCE.available.description)).toBeInTheDocument();
    expect(screen.getByText(EXPERIENCE.available.tip!)).toBeInTheDocument();
    expect(buy()).not.toHaveAttribute("aria-disabled");
  });

  it("a row in the bank has no tip", () => {
    show(EXPERIENCE.available, "row");
    expect(screen.getByRole("listitem")).toHaveTextContent("Den store opplevelsen");
    expect(screen.queryByText(EXPERIENCE.available.tip!)).toBeNull();
  });

  it.each([
    ["missing_money", EXPERIENCE.missing_money],
    ["locked", EXPERIENCE.locked],
    ["blocked", EXPERIENCE.blocked],
  ])("%s: «Kjøp» is locked with the status as its reason and sends nothing", async (_, option) => {
    const user = userEvent.setup();
    show(option);
    const button = buy();
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAccessibleDescription(option.status_text!);
    expect(screen.getByText(plain(option.status_text!))).toBeVisible();
    await user.click(button);
    expect(postAction).not.toHaveBeenCalled();
  });

  it.each([
    ["taken", EXPERIENCE.taken],
    ["expired", EXPERIENCE.expired],
  ])("%s: no button, only the status line", (_, option) => {
    show(option);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText(plain(option.status_text!))).toBeInTheDocument();
  });

  it("a finished life: «Kjøp» is locked and sends nothing", async () => {
    const user = userEvent.setup();
    show({ ...EXPERIENCE.available, locked: true });
    await user.click(buy());
    expect(buy()).toHaveAttribute("aria-disabled", "true");
    expect(postAction).not.toHaveBeenCalled();
  });

  it.each([
    ["the setup", "Du kan kjøpe når oppstarten er ferdig."],
    ["a finished life", "Spillet er avsluttet, så du kan ikke kjøpe noe."],
  ])(
    "%s: «Kjøp» is locked with the engine's reason, read with it, and opens no sheet (issue 549)",
    async (_, reason) => {
      const user = userEvent.setup();
      show({ ...EXPERIENCE.available, locked: true, confirm: null, locked_reason: reason });
      const button = buy();
      expect(button).toHaveAttribute("aria-disabled", "true");
      expect(button).toHaveAccessibleDescription(reason);
      expect(screen.getByText(reason)).toBeVisible();
      await user.click(button);
      expect(screen.queryByRole("dialog")).toBeNull();
      expect(postAction).not.toHaveBeenCalled();
    },
  );

  it("while another action saves, «Kjøp» is locked and described by what says so", async () => {
    const user = userEvent.setup();
    render(
      <>
        <p id="saving-line">Lagrer …</p>
        <OptionCard
          view={VIEW}
          option={EXPERIENCE.available}
          variant="row"
          saving
          offline={false}
          savingId="saving-line"
        />
      </>,
    );
    expect(buy()).toHaveAttribute("aria-disabled", "true");
    expect(buy()).toHaveAccessibleDescription("Lagrer …");
    await user.click(buy());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(postAction).not.toHaveBeenCalled();
  });

  it("offline: «Kjøp» is locked and sends nothing", async () => {
    const user = userEvent.setup();
    show(EXPERIENCE.available, "card", true);
    await user.click(buy());
    expect(postAction).not.toHaveBeenCalled();
  });

  it("«Kjøp» opens the confirm sheet and sends nothing yet (issue 382)", async () => {
    const user = userEvent.setup();
    show(EXPERIENCE.available);
    expect(buy()).toHaveAttribute("aria-haspopup", "dialog");
    await user.click(buy());
    const dialog = sheet();
    expect(dialog).toBeVisible();
    // The body is read with the title: the price, which account pays, and no undo.
    expect(dialog).toHaveAccessibleDescription(EXPERIENCE_CONFIRM.lines.join(" "));
    const buttons = within(dialog)
      .getAllByRole("button")
      .filter((b) => b.textContent !== "");
    // Safe first: «Avbryt», then the purchase.
    expect(buttons.map((b) => b.textContent)).toEqual(["Avbryt", "Kjøp opplevelsen"]);
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
    expect(postAction).not.toHaveBeenCalled();
  });

  it("«Avbryt» closes the sheet, sends nothing and gives focus back to «Kjøp»", async () => {
    const user = userEvent.setup();
    show(EXPERIENCE.available);
    await user.click(buy());
    await user.click(within(sheet()).getByRole("button", { name: "Avbryt" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(buy()).toHaveFocus();
    expect(postAction).not.toHaveBeenCalled();
  });

  it("tells the caller when the sheet opens and closes, also when the row leaves with it open", async () => {
    const user = userEvent.setup();
    const onSheetOpenChange = vi.fn();
    const card = (option: OpenOption) => (
      <OptionCard
        view={VIEW}
        option={option}
        variant="card"
        saving={false}
        offline={false}
        onSheetOpenChange={onSheetOpenChange}
      />
    );
    const { rerender, unmount } = render(card(EXPERIENCE.available));
    await user.click(buy());
    expect(onSheetOpenChange).toHaveBeenLastCalledWith(true);
    await user.click(within(sheet()).getByRole("button", { name: "Avbryt" }));
    expect(onSheetOpenChange).toHaveBeenLastCalledWith(false);
    await user.click(buy());
    expect(onSheetOpenChange).toHaveBeenLastCalledWith(true);
    // Another device took it: the sheet goes with the confirm part.
    rerender(card(EXPERIENCE.taken));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(onSheetOpenChange).toHaveBeenLastCalledWith(false);
    unmount();
  });

  it("offline with the sheet open: its button is locked by the offline bar, and Esc still closes it", async () => {
    const user = userEvent.setup();
    const card = (offline: boolean) => (
      <OptionCard
        view={VIEW}
        option={EXPERIENCE.available}
        variant="card"
        saving={false}
        offline={offline}
      />
    );
    const { rerender } = render(card(false));
    await user.click(buy());
    rerender(card(true));
    const confirm = confirmButton();
    expect(confirm).toHaveAttribute("aria-disabled", "true");
    expect(confirm).toHaveAttribute("aria-describedby", OFFLINE_BAR_ID);
    await user.click(confirm);
    expect(postAction).not.toHaveBeenCalled();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("Esc closes the sheet and sends nothing", async () => {
    const user = userEvent.setup();
    show(EXPERIENCE.available);
    await user.click(buy());
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(postAction).not.toHaveBeenCalled();
  });

  it("the sheet's button sends take_option, announces the purchase, closes and hands focus on", async () => {
    const user = userEvent.setup();
    bought();
    const onTaken = show(EXPERIENCE.available);
    await user.click(buy());
    await user.click(confirmButton());
    expect(postAction.mock.calls[0][0]).toMatchObject({
      action: { type: "take_option", option: "experience" },
    });
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith(optionTakenMessage("Den store opplevelsen")),
    );
    await waitFor(() => expect(onTaken).toHaveBeenCalled());
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("while it saves the sheet reads «Lagrer …» and can't be closed", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    show(EXPERIENCE.available);
    await user.click(buy());
    await user.click(confirmButton());
    const saving = within(sheet()).getByRole("button", { name: "Lagrer …" });
    expect(saving).toHaveAttribute("aria-disabled", "true");
    const cancel = within(sheet()).getByRole("button", { name: "Avbryt" });
    expect(cancel).toHaveAttribute("aria-disabled", "true");
    await user.click(cancel);
    await user.keyboard("{Escape}");
    expect(sheet()).toBeVisible();
    expect(postAction).toHaveBeenCalledTimes(1);
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(
          { ...withOption(HUB_VIEW, EXPERIENCE.taken, []), state_version: VIEW.state_version + 1 },
          { result: { result_id: null, replayed: false } },
        ),
        seq: 0,
      } as GameApiResult),
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });

  it("a purchase that goes through while offline still hands focus on: the card closed the sheet, not the player (review of PR 535)", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    const onTaken = vi.fn();
    const card = (option: OpenOption, offline: boolean) => (
      <main>
        <h1>Kim</h1>
        <OptionCard
          view={VIEW}
          option={option}
          variant="card"
          saving={false}
          offline={offline}
          onTaken={onTaken}
        />
      </main>
    );
    const { rerender } = render(card(EXPERIENCE.available, false));
    await user.click(buy());
    await user.click(confirmButton());
    // The connection drops while the purchase is out, and the bought view lands before the
    // answer: the option stops asking, so the card closes its own sheet.
    rerender(card(EXPERIENCE.available, true));
    rerender(card(EXPERIENCE.taken, true));
    expect(screen.queryByRole("dialog")).toBeNull();
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(
          { ...withOption(HUB_VIEW, EXPERIENCE.taken, []), state_version: VIEW.state_version + 1 },
          { result: { result_id: null, replayed: false } },
        ),
        seq: 0,
      } as GameApiResult),
    );
    await waitFor(() => expect(onTaken).toHaveBeenCalled());
  });

  it("a refusal closes the sheet: its message is the chrome line", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "refused",
      status: 422,
      error: { code: "invalid_option", message: "Fra serveren.", state: VIEW } as never,
    });
    const onTaken = show(EXPERIENCE.available);
    await user.click(buy());
    await user.click(confirmButton());
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(announce).not.toHaveBeenCalledWith(optionTakenMessage("Den store opplevelsen"));
    expect(onTaken).not.toHaveBeenCalled();
  });

  it("an option with no confirm part sends on the tap, as before issue 382", async () => {
    const user = userEvent.setup();
    bought();
    show({ ...EXPERIENCE.available, confirm: null });
    await user.click(buy());
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(postAction).toHaveBeenCalledTimes(1);
  });

  it("a tap with no sheet says it saves on its own button until the answer (issue 549)", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockReturnValue(new Promise((resolve) => (answer = resolve)));
    const option = { ...EXPERIENCE.available, confirm: null };
    const card = (stillTrying: boolean, saving: boolean) => (
      <OptionCard
        view={VIEW}
        option={option}
        variant="card"
        saving={saving}
        offline={false}
        stillTrying={stillTrying}
      />
    );
    const { rerender } = render(card(false, false));
    await user.click(buy());
    // The caller's `saving` follows the pending action; the card's own button says so.
    rerender(card(false, true));
    const saving = screen.getByRole("button", { name: "Lagrer …" });
    expect(saving).toHaveAttribute("aria-disabled", "true");
    expect(saving).not.toHaveAttribute("aria-describedby");
    await user.click(saving);
    expect(postAction).toHaveBeenCalledTimes(1);
    rerender(card(true, true));
    expect(screen.getByRole("button", { name: "Prøver fortsatt …" })).toBeInTheDocument();
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(
          { ...withOption(HUB_VIEW, EXPERIENCE.taken, []), state_version: VIEW.state_version + 1 },
          { result: { result_id: null, replayed: false } },
        ),
        seq: 0,
      } as GameApiResult),
    );
    rerender(card(false, false));
    await waitFor(() => expect(buy()).not.toHaveAttribute("aria-disabled"));
  });

  it("a label that names what is bought isn't followed by the name again", () => {
    show({ ...EXPERIENCE.available, action_label: "Kjøp den store opplevelsen" });
    expect(screen.getByRole("button", { name: "Kjøp den store opplevelsen" })).toBeInTheDocument();
  });

  it("sends the action it is given (Story 8.3: the bank's moped rows send buy_moped)", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(
        { ...VIEW, state_version: VIEW.state_version + 1 },
        {
          result: { result_id: null, replayed: false },
        },
      ),
    });
    render(
      <OptionCard
        view={VIEW}
        option={EXPERIENCE.available}
        variant="row"
        saving={false}
        offline={false}
        action={{ type: "buy_moped", model: "used" }}
      />,
    );
    await user.click(buy());
    await user.click(confirmButton());
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "buy_moped", model: "used" });
  });
});
