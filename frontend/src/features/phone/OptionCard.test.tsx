// An open option (Story 5.4): each status as the bank's row and the offer's card show it,
// and «Kjøp» sending `take_option`. The client's calls are mocked as in
// BankStatus.test.tsx; the store holds the view the option is sent from.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import { optionTakenMessage } from "@/shared/api/messages";
import { acceptEnvelope, nextSeq } from "@/shared/api/store";
import {
  EXPERIENCE,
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

const buy = (name = "Kjøp Den store opplevelsen") => screen.getByRole("button", { name });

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

  it("offline: «Kjøp» is locked and sends nothing", async () => {
    const user = userEvent.setup();
    show(EXPERIENCE.available, "card", true);
    await user.click(buy());
    expect(postAction).not.toHaveBeenCalled();
  });

  it("«Kjøp» sends take_option, announces the purchase and hands focus on", async () => {
    const user = userEvent.setup();
    const after: PlayerView = {
      ...withOption(HUB_VIEW, EXPERIENCE.taken, []),
      state_version: VIEW.state_version + 1,
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(after, { result: { result_id: null, replayed: false } }),
    });
    const onTaken = show(EXPERIENCE.available);
    await user.click(buy());
    expect(postAction.mock.calls[0][0]).toMatchObject({
      action: { type: "take_option", option: "experience" },
    });
    await waitFor(() =>
      expect(announce).toHaveBeenCalledWith(optionTakenMessage("Den store opplevelsen")),
    );
    await waitFor(() => expect(onTaken).toHaveBeenCalled());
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
    expect(postAction.mock.calls[0][0].action).toEqual({ type: "buy_moped", model: "used" });
  });
});
