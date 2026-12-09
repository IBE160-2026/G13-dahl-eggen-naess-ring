// /penger through the real game store (Story 3.1): the bank, the transfer and its refusals,
// and the gates that send the player to /hjem. The client's calls are mocked as in
// HjemStatus.test.tsx.
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { GameApiResult, GameRequest, PlayerView } from "@/shared/api/client";
import {
  AMOUNT_TOO_LARGE_MESSAGE,
  MOVED_MESSAGE,
  NOT_MOVED_MESSAGE,
  OFFLINE_MESSAGE,
  OTHER_DEVICE_MESSAGE,
  STILL_TRYING_MESSAGE,
  TRANSPORT_MESSAGE,
} from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { WHY_LABEL } from "@/shared/ui/Why/Why";
import {
  BANK,
  COMPLETED_VIEW,
  EMPTY_SOURCE_REASON,
  EVENT_ENVELOPE,
  HUB_VIEW,
  NEW_COPY,
  NEW_COPY_2,
  NONE_ENVELOPE,
  SETUP_ENVELOPE,
  bank,
  envelope,
  withNewRows,
} from "@/shared/test/fixtures/envelopes";

const NBSP = " ";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

const getGameAnswer = vi.fn<() => Promise<GameApiResult>>();
const postAction = vi.fn<(body: GameRequest) => Promise<GameApiResult>>();
vi.mock("@/shared/api/client", async () => {
  const store = await import("@/shared/api/store");
  const sequenced = async (answer: Promise<GameApiResult>) => {
    const seq = store.nextSeq();
    return { ...(await answer), seq };
  };
  return {
    getGame: async () => {
      await store.actionSettled();
      const result = await sequenced(getGameAnswer());
      if (result.kind === "ok" && store.acceptEnvelope(result.data, result.seq)) {
        store.setChrome(null);
      }
      return result;
    },
    fetchGame: () => sequenced(getGameAnswer()),
    postAction: (body: GameRequest) => sequenced(postAction(body)),
  };
});

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { BankStatus } = await import("./BankStatus");
const { reset } = await import("@/shared/api/reset");

const HUB_ENVELOPE = envelope(HUB_VIEW);
/** The dumped bank's savings direction (ci-resultat): the half-saved gift. */
const SAVINGS = BANK.directions.find((d) => d.source === "savings")!;
/** January's explanations (ci-resultat), oldest row first. */
const EXPLAIN = HUB_VIEW.explain!;
/** The engine's hint for what savings hold. */
const RANGE = SAVINGS.range_hint;

/** After moving 1 000 kr from savings: the newest row first. */
const MOVED_VIEW: PlayerView = {
  ...HUB_VIEW,
  state_version: HUB_VIEW.state_version + 1,
  bank: bank(1000, SAVINGS.max - 1000, [
    {
      id: "1-4",
      key: "move",
      text: "Flyttet til brukskontoen",
      amount: 1000,
      amount_text: `1${NBSP}000${NBSP}kr`,
    },
    ...BANK.entries,
  ]),
};

/** The hint after moving 1 000 kr from savings. */
const MOVED_RANGE = MOVED_VIEW.bank!.directions.find((d) => d.source === "savings")!.range_hint;
/** One krone more than savings hold. */
const ABOVE = String(SAVINGS.max + 1);

function refused(code: string, state: PlayerView, message = "Fra serveren."): GameApiResult {
  return { kind: "refused", status: 422, error: { code, message, state } as never };
}

beforeEach(() => {
  document.title = "";
});

afterEach(() => {
  reset();
  replace.mockReset();
  getGameAnswer.mockReset();
  postAction.mockReset();
  announce.mockReset();
});

async function showBank(data = HUB_ENVELOPE) {
  return (await showBankRendered(data)).h1;
}

async function showBankRendered(data = HUB_ENVELOPE) {
  getGameAnswer.mockResolvedValue({ kind: "ok", data });
  const { unmount } = render(<BankStatus />);
  const h1 = await screen.findByRole("heading", { level: 1, name: "Banken" });
  return { h1, unmount };
}

const field = () => screen.getByRole("textbox", { name: "Beløp å flytte" });
const flytt = () => screen.getByRole("button", { name: "Flytt" });

describe("/penger, the bank", () => {
  it("shows the accounts, the month's transactions newest first and the tabs", async () => {
    const h1 = await showBank();
    expect(h1).toHaveFocus();
    expect(document.title).toBe("Banken · LifeMode");
    const accounts = within(screen.getByRole("region", { name: "Kontoene dine" }));
    expect(accounts.getAllByRole("listitem").map((row) => row.textContent)).toEqual([
      ...BANK.accounts.map((account) => `${account.title}${account.sub}${account.amount_text}`),
    ]);
    const month = within(screen.getByRole("region", { name: "Januar" }));
    // Each row's line; its «Hvorfor?» sits under it (Story 9.1).
    expect(month.getAllByRole("listitem").map((row) => row.firstElementChild?.textContent)).toEqual(
      BANK.entries.map((entry) => `${entry.text}${entry.amount_text}`),
    );
    for (const nav of screen.getAllByRole("navigation", { name: "Hovedmeny" })) {
      const current = within(nav).getByRole("link", { current: "page" });
      expect(current).toHaveTextContent("Penger");
    }
    expect(screen.getByRole("link", { name: "Tilbake til Hjem" })).toHaveAttribute("href", "/hjem");
  });

  it("gives each transaction its «Hvorfor?», with the engine's lines for that row", async () => {
    const user = userEvent.setup();
    await showBank();
    const month = within(screen.getByRole("region", { name: "Januar" }));
    const rows = month.getAllByRole("listitem");
    expect(rows).toHaveLength(BANK.entries.length);
    // Opening one shows its lines as list items too, so the rows are read first.
    for (const [index, entry] of BANK.entries.entries()) {
      const row = within(rows[index]);
      const why = row.getByRole("button", { name: WHY_LABEL });
      expect(why).toHaveAttribute("aria-expanded", "false");
      // Every row's button has the same name; its description says which row it is.
      expect(why).toHaveAccessibleDescription(entry.text);
      await user.click(why);
      expect(why).toHaveAttribute("aria-expanded", "true");
      expect(why).toHaveFocus();
      const panel = document.getElementById(why.getAttribute("aria-controls")!)!;
      const lines = EXPLAIN.entries.find((e) => e.entry_id === entry.id)!.lines;
      expect(
        within(panel)
          .getAllByRole("listitem")
          .map((item) => item.textContent),
      ).toEqual(
        lines.map((line) => (line.amount_text ? `${line.text}, ${line.amount_text}` : line.text)),
      );
    }
    // The pengegave's row is explained by its rule, the gift's rows by the choice.
    expect(rows.at(-1)).toHaveTextContent(EXPLAIN.entries[0].lines[0].text);
  });

  it("keeps an open «Hvorfor?» open when a new row arrives", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
    });
    await showBank();
    // The month's rows, not the lines of an open explanation inside one.
    const rowsOf = () => [
      ...screen.getByRole("region", { name: "Januar" }).querySelectorAll(":scope > ul > li"),
    ];
    const oldest = rowsOf().at(-1)!;
    const why = within(oldest as HTMLElement).getByRole("button", { name: WHY_LABEL });
    await user.click(why);
    await user.type(field(), "1000");
    await user.click(flytt());
    await waitFor(() => expect(rowsOf()).toHaveLength(BANK.entries.length + 1));
    const rows = rowsOf() as HTMLElement[];
    // Keyed by the engine's id, the old row is the same element: still open.
    expect(rows.at(-1)).toBe(oldest);
    expect(why).toHaveAttribute("aria-expanded", "true");
    // The new row has no explanation in this hand-made view, so no button.
    expect(within(rows[0]).queryByRole("button", { name: WHY_LABEL })).toBeNull();
  });

  it("a row with another id is a new row, with its «Hvorfor?» closed", async () => {
    const user = userEvent.setup();
    // As many rows as before, but under other ids (as in another month): keyed by the
    // engine's id, not by place, each row is new.
    const renamed = (id: string) => id.replace(/^1-/, "2-");
    const other: PlayerView = {
      ...HUB_VIEW,
      state_version: HUB_VIEW.state_version + 1,
      bank: { ...BANK, entries: BANK.entries.map((e) => ({ ...e, id: renamed(e.id) })) },
      explain: {
        ...EXPLAIN,
        entries: EXPLAIN.entries.map((e) => ({ ...e, entry_id: renamed(e.entry_id) })),
      },
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(other, { result: { result_id: null, replayed: false } }),
    });
    await showBank();
    const rowsOf = () => [
      ...screen.getByRole("region", { name: "Januar" }).querySelectorAll(":scope > ul > li"),
    ];
    const oldest = rowsOf().at(-1)! as HTMLElement;
    await user.click(within(oldest).getByRole("button", { name: WHY_LABEL }));
    await user.type(field(), "1000");
    await user.click(flytt());
    await waitFor(() => expect(rowsOf().at(-1)).not.toBe(oldest));
    expect(rowsOf()).toHaveLength(BANK.entries.length);
    const fresh = rowsOf().at(-1)! as HTMLElement;
    expect(within(fresh).getByRole("button", { name: WHY_LABEL })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
  });

  it("shows the engine's empty line when nothing happened this month", async () => {
    await showBank(envelope({ ...HUB_VIEW, bank: bank(0, SAVINGS.max, []) }));
    const month = screen.getByRole("region", { name: "Januar" });
    expect(month).toHaveTextContent(BANK.entries_empty);
    expect(within(month).queryByRole("list")).toBeNull();
  });

  it("starts on the direction with money to move, with the engine's range as the hint", async () => {
    await showBank();
    const toCurrent = screen.getByRole("button", { name: "Til brukskontoen" });
    expect(toCurrent).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Til sparekontoen" })).toHaveAttribute(
      "aria-pressed",
      "false",
    );
    expect(field()).toHaveAttribute("inputmode", "numeric");
    expect(field()).toHaveAccessibleDescription(RANGE);
  });

  it("an empty source opens no field: a locked «Flytt» with the reason", async () => {
    const user = userEvent.setup();
    await showBank();
    await user.click(screen.getByRole("button", { name: "Til sparekontoen" }));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(flytt()).toHaveAttribute("aria-disabled", "true");
    expect(flytt()).toHaveAccessibleDescription(EMPTY_SOURCE_REASON);
    await user.click(flytt());
    expect(postAction).not.toHaveBeenCalled();
  });

  it.each([
    ["", "Skriv et beløp."],
    ["12,5", "Skriv beløpet i hele kroner, uten øre."],
    ["abc", "Skriv beløpet i hele kroner, uten øre."],
    [`1${"0".repeat(21)}`, AMOUNT_TOO_LARGE_MESSAGE],
  ])("checks %j before sending: %s, marked and focused, nothing sent", async (typed, message) => {
    const user = userEvent.setup();
    await showBank();
    if (typed) await user.type(field(), typed);
    await user.click(flytt());
    expect(postAction).not.toHaveBeenCalled();
    expect(field()).toHaveFocus();
    expect(field()).toHaveAttribute("aria-invalid", "true");
    expect(field()).toHaveAccessibleDescription(`${RANGE} ${message}`);
    expect(field()).toHaveValue(typed);
  });

  it("Enter in the field with a bad amount announces the error, since focus doesn't move", async () => {
    const user = userEvent.setup();
    await showBank();
    await user.type(field(), "12,5{Enter}");
    expect(postAction).not.toHaveBeenCalled();
    expect(field()).toHaveFocus();
    expect(field()).toHaveAttribute("aria-invalid", "true");
    expect(announce).toHaveBeenLastCalledWith("Skriv beløpet i hele kroner, uten øre.");
  });

  it("moving the whole balance closes the field and puts focus on the direction's toggle", async () => {
    const user = userEvent.setup();
    const emptied: PlayerView = {
      ...HUB_VIEW,
      state_version: HUB_VIEW.state_version + 1,
      bank: bank(SAVINGS.max, 0, [
        {
          id: "1-4",
          key: "move",
          text: "Flyttet til brukskontoen",
          amount: SAVINGS.max,
          amount_text: SAVINGS.max_text,
        },
        ...BANK.entries,
      ]),
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(emptied, { result: { result_id: null, replayed: false } }),
    });
    await showBank();
    await user.type(field(), String(SAVINGS.max));
    await user.click(flytt());
    const toggle = screen.getByRole("button", { name: "Til brukskontoen" });
    await waitFor(() => expect(toggle).toHaveFocus());
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(flytt()).toHaveAccessibleDescription(EMPTY_SOURCE_REASON);
    expect(announce).toHaveBeenLastCalledWith(`Flyttet til brukskontoen: ${SAVINGS.max_text}`);
  });

  it("a transfer: «Lagrer …», then the new balances, the field cleared and focused, the newest row announced", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank();
    await user.type(field(), "1 000");
    await user.click(flytt());
    expect(postAction).toHaveBeenCalledOnce();
    expect(postAction.mock.calls[0][0]).toMatchObject({
      playthrough_id: HUB_VIEW.playthrough_id,
      month: 1,
      action: { type: "transfer", source: "savings", amount: 1000 },
    });
    const saving = screen.getByRole("button", { name: "Lagrer …" });
    expect(saving).toHaveAttribute("aria-disabled", "true");
    await user.click(saving);
    expect(postAction).toHaveBeenCalledOnce();

    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
      }),
    );
    await waitFor(() => expect(field()).toHaveFocus());
    expect(field()).toHaveValue("");
    expect(field()).not.toHaveAttribute("aria-invalid");
    expect(field()).toHaveAccessibleDescription(MOVED_RANGE);
    expect(announce).toHaveBeenLastCalledWith(`Flyttet til brukskontoen: 1${NBSP}000${NBSP}kr`);
    const month = within(screen.getByRole("region", { name: "Januar" }));
    expect(month.getAllByRole("listitem")[0]).toHaveTextContent("Flyttet til brukskontoen");
    // A transfer is no choice: the bank stays, with no result.
    expect(screen.getByRole("heading", { level: 1, name: "Banken" })).toBeInTheDocument();
  });

  it("while a transfer saves, the field and the direction toggles take no input", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank();
    await user.type(field(), "1000");
    await user.click(flytt());
    expect(field()).toHaveAttribute("readonly");
    await user.type(field(), "5");
    expect(field()).toHaveValue("1000");
    const other = screen.getByRole("button", { name: "Til sparekontoen" });
    expect(other).toHaveAttribute("aria-disabled", "true");
    // The saving button says why the toggles are locked.
    expect(other).toHaveAccessibleDescription("Lagrer …");
    await user.click(other);
    expect(other).toHaveAttribute("aria-pressed", "false");
    expect(screen.getByRole("textbox")).toBe(field());
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
      }),
    );
    expect(field()).not.toHaveAttribute("readonly");
    expect(other).not.toHaveAttribute("aria-disabled");
    expect(other).not.toHaveAttribute("aria-describedby");
  });

  it("on success the field clears only if it still holds what was sent", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    await showBank();
    await user.type(field(), "1000");
    await user.click(flytt());
    // A change that gets past the read-only field (e.g. an assistive tool) is kept.
    fireEvent.change(field(), { target: { value: "250" } });
    await act(async () =>
      answer({
        kind: "ok",
        data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
      }),
    );
    await waitFor(() => expect(field()).toHaveFocus());
    expect(field()).toHaveValue("250");
  });

  it("announces «Pengene er flyttet.» when the newest row isn't this move", async () => {
    const user = userEvent.setup();
    // Another device's move of another amount came after this one.
    const later: PlayerView = {
      ...MOVED_VIEW,
      bank: {
        ...MOVED_VIEW.bank!,
        entries: [
          {
            id: "1-5",
            key: "move",
            text: "Flyttet til sparekontoen",
            amount: 5,
            amount_text: `5${NBSP}kr`,
          },
          ...MOVED_VIEW.bank!.entries,
        ],
      },
    };
    postAction.mockResolvedValue({
      kind: "ok",
      data: envelope(later, { result: { result_id: null, replayed: false } }),
    });
    await showBank();
    await user.type(field(), "1000");
    await user.click(flytt());
    await waitFor(() => expect(announce).toHaveBeenLastCalledWith(MOVED_MESSAGE));
  });

  it("refused with a bank another device changed: the new range at the field, and chrome says so", async () => {
    const user = userEvent.setup();
    // Meanwhile savings fell to 300 kr on another device.
    const elsewhere: PlayerView = { ...HUB_VIEW, bank: bank(0, 300) };
    const after = elsewhere.bank!.directions.find((d) => d.source === "savings")!;
    postAction.mockResolvedValue(refused("amount_out_of_range", elsewhere));
    await showBank();
    await user.type(field(), "1000");
    await user.click(flytt());
    await waitFor(() => expect(field()).toHaveAttribute("aria-invalid", "true"));
    expect(after.range_hint).toBe(`Fra 1${NBSP}kr til 300${NBSP}kr`);
    expect(field()).toHaveAccessibleDescription(`${after.range_hint} ${after.range_error}`);
    expect(after.range_error).toBe(`Velg et beløp fra 1${NBSP}kr til 300${NBSP}kr.`);
    expect(field()).toHaveValue("1000");
    expect(screen.getByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith(OTHER_DEVICE_MESSAGE);
  });

  it("out of range: the field keeps what was typed and shows the refused view's range_error", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(refused("amount_out_of_range", HUB_VIEW));
    await showBank();
    await user.type(field(), ABOVE);
    await user.click(flytt());
    await waitFor(() => expect(field()).toHaveAttribute("aria-invalid", "true"));
    expect(field()).toHaveValue(ABOVE);
    expect(field()).toHaveFocus();
    expect(field()).toHaveAccessibleDescription(`${RANGE} ${SAVINGS.range_error}`);
    // The field shows it, so no chrome line under the controls.
    expect(screen.queryByText("Fra serveren.")).toBeNull();
  });

  it.each(["amount_not_positive", "amount_not_whole"])(
    "%s shows the server's message at the field",
    async (code) => {
      const user = userEvent.setup();
      postAction.mockResolvedValue(refused(code, HUB_VIEW, "Skriv et beløp over 0 kr."));
      await showBank();
      await user.type(field(), "0");
      await user.click(flytt());
      await waitFor(() =>
        expect(field()).toHaveAccessibleDescription(`${RANGE} Skriv et beløp over 0 kr.`),
      );
      expect(field()).toHaveValue("0");
      // Another direction drops the message.
      await user.click(screen.getByRole("button", { name: "Til sparekontoen" }));
      await user.click(screen.getByRole("button", { name: "Til brukskontoen" }));
      expect(field()).not.toHaveAttribute("aria-invalid");
    },
  );

  it("leaving the bank after a refusal drops it: a later visit opens an unmarked field", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue(refused("amount_out_of_range", HUB_VIEW));
    const { unmount } = await showBankRendered();
    await user.type(field(), ABOVE);
    await user.click(flytt());
    await waitFor(() => expect(field()).toHaveAttribute("aria-invalid", "true"));
    unmount();
    render(<BankStatus />);
    await screen.findByRole("heading", { level: 1, name: "Banken" });
    expect(field()).toHaveValue("");
    expect(field()).not.toHaveAttribute("aria-invalid");
    expect(field()).toHaveAccessibleDescription(RANGE);
  });

  it("a refusal that lands after the player left the bank doesn't mark the field on the next visit", async () => {
    const user = userEvent.setup();
    let answer: (result: GameApiResult) => void = () => {};
    postAction.mockImplementation(() => new Promise((resolve) => (answer = resolve)));
    const { unmount } = await showBankRendered();
    await user.type(field(), ABOVE);
    await user.click(flytt());
    unmount();
    await act(async () => answer(refused("amount_out_of_range", HUB_VIEW)));
    // No field shows it now, so it is a chrome notice, not a stored field error.
    expect(getSnapshot().refusal).toBeNull();
    expect(getSnapshot().chrome).toBe(`${NOT_MOVED_MESSAGE} Fra serveren.`);
    expect(announce).toHaveBeenLastCalledWith(`${NOT_MOVED_MESSAGE} Fra serveren.`);
    render(<BankStatus />);
    await screen.findByRole("heading", { level: 1, name: "Banken" });
    expect(field()).not.toHaveAttribute("aria-invalid");
    expect(field()).toHaveAccessibleDescription(RANGE);
  });

  it("another refusal shows the chrome line on the bank, not at the field", async () => {
    const user = userEvent.setup();
    postAction.mockResolvedValue({
      kind: "refused",
      status: 409,
      error: { code: "wrong_month", message: "Fra serveren.", state: HUB_VIEW } as never,
    });
    await showBank();
    await user.type(field(), "100");
    await user.click(flytt());
    expect(await screen.findByText(OTHER_DEVICE_MESSAGE)).toBeInTheDocument();
    expect(announce).toHaveBeenCalledWith(OTHER_DEVICE_MESSAGE);
    expect(field()).not.toHaveAttribute("aria-invalid");
    expect(field()).toHaveValue("100");
  });

  it("a slow transfer reads «Prøver fortsatt …» with «Prøv igjen»", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      postAction.mockReturnValueOnce(new Promise(() => {}));
      postAction.mockResolvedValueOnce({
        kind: "ok",
        data: envelope(MOVED_VIEW, { result: { result_id: null, replayed: false } }),
      });
      await showBank();
      await user.type(field(), "1000");
      await user.click(flytt());
      expect(screen.getByRole("button", { name: "Lagrer …" })).toBeInTheDocument();
      await act(async () => {
        await vi.advanceTimersByTimeAsync(5000);
      });
      expect(screen.getByRole("button", { name: STILL_TRYING_MESSAGE })).toBeInTheDocument();
      expect(announce).toHaveBeenCalledWith(STILL_TRYING_MESSAGE);
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      await waitFor(() => expect(field()).toHaveAccessibleDescription(MOVED_RANGE));
      expect(postAction).toHaveBeenCalledTimes(2);
      expect(postAction.mock.calls[1][0]).toEqual(postAction.mock.calls[0][0]);
    } finally {
      vi.useRealTimers();
    }
  });

  it("offline: «Flytt» is locked, described by the bar, and sends nothing", async () => {
    const user = userEvent.setup();
    await showBank();
    const onLine = vi.spyOn(navigator, "onLine", "get").mockImplementation(() => false);
    try {
      act(() => {
        window.dispatchEvent(new Event("offline"));
      });
      await user.type(field(), "100");
      expect(flytt()).toHaveAttribute("aria-disabled", "true");
      expect(flytt()).toHaveAccessibleDescription(OFFLINE_MESSAGE);
      await user.click(flytt());
      expect(postAction).not.toHaveBeenCalled();
    } finally {
      onLine.mockRestore();
      act(() => {
        window.dispatchEvent(new Event("online"));
      });
    }
  });

  it("a finished life: the bank shows, both directions locked with the engine's reason", async () => {
    const [first, second] = COMPLETED_VIEW.bank!.directions;
    // ci-ferdig: both directions carry the same reason, also the one with money in it.
    expect(second.locked_reason).toBe(first.locked_reason);
    await showBank(envelope(COMPLETED_VIEW));
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(flytt()).toHaveAccessibleDescription(first.locked_reason!);
  });

  it("has the inbox in the pane and the new messages' count on the Mobil tab (Story 5.1)", async () => {
    await showBank(envelope(withNewRows(HUB_VIEW, [NEW_COPY, NEW_COPY_2])));
    expect(
      within(screen.getByRole("complementary", { name: "Mobilen" })).getAllByRole("link"),
    ).toHaveLength(2);
    const navs = screen.getAllByRole("navigation", { name: "Hovedmeny" });
    expect(navs).toHaveLength(2);
    for (const nav of navs) {
      expect(within(nav).getByRole("link", { name: "Mobil, 2 nye" })).toBeInTheDocument();
    }
  });

  it("stays under the event gate: the transfer works there", async () => {
    await showBank(EVENT_ENVELOPE);
    expect(replace).not.toHaveBeenCalled();
    expect(screen.getAllByRole("navigation", { name: "Hovedmeny" })).toHaveLength(2);
  });

  it.each([
    ["the start", NONE_ENVELOPE],
    ["a setup step", SETUP_ENVELOPE],
    // A page load two hours after the last action (server_time 12:00): the recap (Story 4.3).
    ["the recap", envelope({ ...HUB_VIEW, last_action_at: "2026-12-02T10:00:00Z" })],
  ])("sends the player to /hjem under %s, with no tabs", async (_name, data) => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data });
    render(<BankStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/hjem"));
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Banken" })).toBeNull();
  });

  it("a 401 on the load goes to the login page", async () => {
    getGameAnswer.mockResolvedValue({
      kind: "refused",
      status: 401,
      error: { code: "not_logged_in", message: "", state: null } as never,
    });
    render(<BankStatus />);
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/logg-inn?utlogget=1"));
  });

  it("a load the server keeps answering with internal_error: the h1 and the transport line", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "transport", internalError: true });
      getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: HUB_ENVELOPE });
      render(<BankStatus />);
      await act(async () => {
        await vi.advanceTimersByTimeAsync(2000);
      });
      expect(await screen.findByText(TRANSPORT_MESSAGE)).toBeInTheDocument();
      expect(screen.getByRole("heading", { level: 1, name: "Banken" })).toBeInTheDocument();
      expect(screen.queryByText(OFFLINE_MESSAGE)).toBeNull();
      expect(screen.queryByText("Laster …")).toBeNull();
      await user.click(screen.getByRole("button", { name: "Prøv igjen" }));
      expect(await screen.findByRole("heading", { level: 1, name: "Banken" })).toHaveFocus();
      expect(screen.queryByText(TRANSPORT_MESSAGE)).toBeNull();
    } finally {
      vi.useRealTimers();
    }
  });
});
